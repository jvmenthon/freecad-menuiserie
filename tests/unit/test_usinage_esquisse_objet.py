# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe par esquisse sur l'objet « Usinage » (lot U-f, spécification § 4.2 et § 4.3) : face
déduite du plan, refus de l'esquisse, solide extrudé dans le repère de la face, esquisse perdue,
vide, ouverte, qui a tourné ou impossible à découper avertie sans erreur, cotes nommées réglées par
``setDatum``, esquisse neuve rattachée à la face. FreeCAD et ses formes sont simulés (le volume réel
est vérifié dans tests/integration)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any, ClassVar

import pytest

from freecad.menuiserie.core.machining import Face, SketchCut
from tests.unit.test_usinage_objet import FakeObject, workbench  # noqa: F401
from tests.unit.test_usinage_references_objet import DOCUMENT, PLATE, FakePart, install_refs


class FakeWire:
    def __init__(self, closed: bool = True) -> None:
        self.closed = closed

    def isClosed(self) -> bool:
        return self.closed


class FakeSolid:
    def __init__(self, vector: Any, valid: bool = True) -> None:
        self.vector, self.valid = vector, valid
        self.Solids = [self] if valid else []

    def isNull(self) -> bool:
        return False

    def isValid(self) -> bool:
        return self.valid


class FakeFace:
    """Face plane : ``translate`` (sur place) et ``extrude`` sont tracées."""

    made: ClassVar[list[Any]] = []

    def __init__(self, wires: Any, maker: str) -> None:
        self.wires, self.maker, self.moved, self.posed = wires, maker, None, None
        FakeFace.made.append(self)

    def transformShape(self, matrix: Any) -> None:  # pylint: disable=invalid-name
        self.posed = matrix

    def translate(self, vector: Any) -> None:
        self.moved = vector

    def extrude(self, vector: Any) -> FakeSolid:
        return FakeSolid(vector)


class FakeConstraint:
    def __init__(self, kind: str, name: str, value: float, driving: bool = True) -> None:
        self.Type, self.Name, self.Value, self.Driving = kind, name, value, driving


class FakeSketch:
    """Esquisse simulée : type, libellé, forme (fils), contraintes et ``setDatum``."""

    TypeId = "Sketcher::SketchObject"

    def __init__(self, wires: list[FakeWire] | None = None, label: str = "Rosace") -> None:
        self.Label = self.Name = label
        self.Document = DOCUMENT
        self.OutListRecursive: list[Any] = []
        self.shape = SimpleNamespace(Wires=[FakeWire()] if wires is None else wires)
        self.Constraints: list[FakeConstraint] = []
        self.datums: list[tuple[str, str]] = []
        self.refuse: Exception | None = None

    def setDatum(self, name: str, value: str) -> None:
        if self.refuse is not None:
            raise self.refuse
        self.datums.append((name, value))


@pytest.fixture
def refs(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    yield from install_refs(workbench, monkeypatch)


@pytest.fixture
def sketching(refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Module de la découpe par esquisse branché sur des placements et des formes simulés : plan
    de l'esquisse (``plane``), forme posée (``shape``), échec de la face (``failure``)."""
    module = importlib.import_module("freecad.menuiserie.features.part_machining_sketch")
    edit = importlib.import_module("freecad.menuiserie.features.part_machining_sketch_edit")
    state = SimpleNamespace(
        module=module,
        edit=edit,
        refs=refs,
        normal=(0.0, 0.0, 1.0),
        base=(0.0, 0.0, 18.0),
        shape=None,
        failure=None,
        loop=False,
    )

    def placement(_source: Any, _host: Any) -> Any:
        rotation = SimpleNamespace(
            multVec=lambda _axis: SimpleNamespace(
                x=state.normal[0], y=state.normal[1], z=state.normal[2]
            )
        )
        base = SimpleNamespace(x=state.base[0], y=state.base[1], z=state.base[2])
        return SimpleNamespace(Rotation=rotation, Base=base)

    def make_face(wires: Any, maker: str) -> FakeFace:
        if state.failure is not None:
            raise state.failure
        return FakeFace(wires, maker)

    FakeFace.made = []
    monkeypatch.setattr(module, "placement_in_host", placement)
    monkeypatch.setattr(module, "shape_in_host_frame", lambda sketch, _host, **_k: sketch.shape)
    monkeypatch.setattr(module, "local_shape", lambda sketch, **_k: sketch.shape)
    monkeypatch.setattr(module.App, "Matrix", lambda *values: values, raising=False)
    monkeypatch.setattr(module, "forms_loop", lambda *_args: state.loop)
    monkeypatch.setattr(module, "_KERNEL_ERRORS", (RuntimeError,))
    monkeypatch.setattr(module.Part, "makeFace", make_face)
    monkeypatch.setattr(module.App, "Vector", lambda *values: values)
    monkeypatch.setattr(edit.App.Units, "Quantity", lambda text: text)
    return state


def make(
    refs: SimpleNamespace, sketch: FakeSketch | None, depth: float = 0.0, **values: Any
) -> tuple[FakePart, Any]:
    host = FakePart("Étagère", PLATE, (0.0, 0.0, 0.0))
    obj = FakeObject(
        host,
        Family="sketch",
        Name="Esquisse",
        Label="Découpe",
        Document=DOCUMENT,
        ExpressionEngine=[],
        Sketch=sketch,
        Depth=0.0 if depth == 0.0 else depth,
        **values,
    )
    obj.__dict__["Proxy"] = object.__new__(refs.workbench.part_machining.PartMachining)
    return host, obj


def solids_of(refs: SimpleNamespace, obj: Any) -> tuple[Any, ...]:
    solids: tuple[Any, ...] = refs.workbench.part_machining.machining_solids(obj)
    return solids


def execute(refs: SimpleNamespace, obj: Any) -> None:
    refs.workbench.part_machining.PartMachining.execute(object(), obj)


# --- solide ---------------------------------------------------------------------------------------


def test_le_contour_est_extrude_dans_le_repere_de_la_face(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    sketch = FakeSketch()
    _host, obj = make(refs, sketch)
    sketching.base = (0.0, 0.0, 10.0)  # l'esquisse flotte dans la pièce : projetée sur la face
    (solid,) = solids_of(refs, obj)
    face = FakeFace.made[-1]
    assert face.maker == "Part::FaceMakerBullseye" and face.wires == sketch.shape.Wires
    assert face.moved == pytest.approx((0.0, 0.0, 18.01 - 10.0))  # plan posé à la face + 0,01
    assert solid.shape.vector == pytest.approx((0.0, 0.0, -18.02))  # de part en part


def test_profondeur_et_face_viennent_de_l_usinage(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch(), depth=5.0)
    obj.__dict__["Depth"] = SimpleNamespace(Value=5.0)
    (solid,) = solids_of(refs, obj)
    assert solid.shape.vector == pytest.approx((0.0, 0.0, -5.01))
    sketching.normal, sketching.base = (1.0, 0.0, 0.0), (600.0, 0.0, 0.0)
    obj.__dict__["Face"] = "X+"
    (solid,) = solids_of(refs, obj)
    assert solid.shape.vector == pytest.approx((-5.01, 0.0, 0.0))


# --- « Sur cette pièce » : le repère propre de l'esquisse est posé au point (u, v) de la face -----


def test_sur_cette_piece_pose_l_origine_au_centre_sans_regarder_le_plan(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    sketch = FakeSketch()
    _host, obj = make(refs, sketch, SketchPlacement="part")
    sketching.normal, sketching.base = (1.0, 0.0, 0.0), (900.0, 0.0, 0.0)  # plan X, loin : ignoré
    (solid,) = solids_of(refs, obj)
    face = FakeFace.made[-1]
    assert face.wires == sketch.shape.Wires and face.moved is None  # pas de projection
    assert face.posed == pytest.approx(
        (1.0, 0.0, 0.0, 300.0, 0.0, 1.0, 0.0, 200.0, 0.0, 0.0, 1.0, 18.01, 0.0, 0.0, 0.0, 1.0)
    )
    assert solid.shape.vector == pytest.approx((0.0, 0.0, -18.02))


def test_sur_cette_piece_suit_la_face_les_ancrages_et_la_rotation(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(
        refs,
        FakeSketch(),
        depth=5.0,
        SketchPlacement="part",
        Face="X+",
        UReference="end",
        UOffset=50.0,
        VReference="start",
        VOffset=4.0,
        ShapeRotation=90.0,
    )
    obj.__dict__["Depth"] = SimpleNamespace(Value=5.0)
    (solid,) = solids_of(refs, obj)
    # X+ : u = Y (fin - 50 = 350), v = Z (début + 4) ; X de l'esquisse sur v, Y sur -u
    assert FakeFace.made[-1].posed == pytest.approx(
        (0.0, 0.0, 1.0, 600.01, 0.0, -1.0, 0.0, 350.0, 1.0, 0.0, 0.0, 4.0, 0.0, 0.0, 0.0, 1.0)
    )
    assert solid.shape.vector == pytest.approx((-5.01, 0.0, 0.0))


def test_comme_dessinee_reste_la_pose_par_defaut_d_un_usinage_ancien(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch())
    assert refs.workbench.part_machining.description_of_machining(obj).placement.value == "drawn"
    solids_of(refs, obj)
    assert FakeFace.made[-1].posed is None and FakeFace.made[-1].moved is not None


def test_sur_cette_piece_controle_encore_l_esquisse_vide(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch(wires=[]), SketchPlacement="part")
    with pytest.raises(ValueError, match="est vide"):
        solids_of(refs, obj)


def test_description_porte_le_nom_de_l_esquisse_pour_le_plan(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch(label="Rosace"))
    description = refs.workbench.part_machining.description_of_machining(obj)
    assert description == SketchCut(Face.Z_POS, 0.0, "Rosace")
    assert refs.workbench.part_machining.is_sketch_cut(obj)
    assert not refs.workbench.part_machining.is_drilling(obj)


# --- esquisse perdue, vide, ouverte, tournée, impossible : avertie, jamais une erreur ----------


@pytest.mark.parametrize(
    ("sketch", "message"),
    [
        (None, "perdue"),
        (FakeSketch(wires=[]), "est vide"),
        (FakeSketch(wires=[FakeWire(), FakeWire(closed=False)]), "n'est pas fermée"),
    ],
)
def test_esquisse_inutilisable_est_ignoree_et_avertie(
    refs: SimpleNamespace,
    sketching: SimpleNamespace,
    sketch: FakeSketch | None,
    message: str,
) -> None:
    _host, obj = make(refs, sketch)
    with pytest.raises(ValueError, match=message):
        solids_of(refs, obj)
    execute(refs, obj)  # pas d'exception : FreeCAD ne recalculerait plus la pièce usinée
    [text] = refs.workbench.report
    assert "est ignoré" in text and message in text and "« Usinage »" in text


def test_esquisse_dont_le_plan_a_tourne_est_ignoree(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch())
    sketching.normal = (1.0, 0.0, 0.0)  # plan X : la face de l'usinage est Z+
    with pytest.raises(ValueError, match="n'est plus parallèle à la face Z\\+"):
        solids_of(refs, obj)
    execute(refs, obj)
    assert "n'est plus parallèle" in refs.workbench.report[0]


def test_contours_qui_se_croisent_ignores_avec_la_raison(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch())
    sketching.failure = RuntimeError("faces self-intersecting")
    with pytest.raises(ValueError, match="ne doivent ni se croiser"):
        solids_of(refs, obj)
    execute(refs, obj)
    assert "self-intersecting" in refs.workbench.report[0]


def test_un_usinage_valide_n_avertit_pas(refs: SimpleNamespace, sketching: SimpleNamespace) -> None:
    _host, obj = make(refs, FakeSketch())
    sketching.base = (0.0, 0.0, 18.0)
    execute(refs, obj)
    assert refs.workbench.report == []


def test_ancien_usinage_sans_propriete_esquisse_est_ignore(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    host, obj = make(refs, None)
    del obj.__dict__["Sketch"]
    with pytest.raises(ValueError, match="perdue"):
        solids_of(refs, obj)
    assert host is not None


# --- contrôles à la pose -------------------------------------------------------------------------


def test_face_deduite_de_l_esquisse_posee(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    host, _obj = make(refs, None)
    sketch = FakeSketch()
    assert sketching.module.check_sketch(host, sketch) is Face.Z_POS
    sketching.base = (0.0, 0.0, 0.0)
    assert sketching.module.check_sketch(host, sketch) is Face.Z_NEG
    sketching.normal, sketching.base = (0.0, 1.0, 0.0), (0.0, 400.0, 0.0)
    assert sketching.module.deduced_face(host, sketch) is Face.Y_POS


def test_esquisse_en_biais_refusee_clairement(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    host, _obj = make(refs, None)
    sketching.normal = (0.0, 0.5, 0.866)
    with pytest.raises(ValueError, match="parallèle à aucune face"):
        sketching.module.check_sketch(host, FakeSketch())


def test_refus_de_ce_qui_n_est_pas_une_esquisse_d_un_autre_document_ou_en_boucle(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    host, obj = make(refs, None)
    with pytest.raises(TypeError, match="n'est pas une esquisse"):
        sketching.module.check_sketch(host, host)
    other = FakeSketch()
    other.Document = SimpleNamespace(Name="Autre")
    with pytest.raises(ValueError, match="autre document"):
        sketching.module.check_sketch(host, other)
    sketching.loop = True
    with pytest.raises(ValueError, match="boucle"):
        sketching.module.check_sketch(host, FakeSketch(), obj)


def test_esquisse_supprimee_est_lue_comme_absente(
    refs: SimpleNamespace, sketching: SimpleNamespace
) -> None:
    _host, obj = make(refs, FakeSketch())
    assert sketching.module.sketch_of(obj) is not None
    obj.__dict__["Sketch"] = None  # FreeCAD vide le lien à la suppression
    assert sketching.module.sketch_of(obj) is None
    assert sketching.module.sketch_label(obj) == ""
