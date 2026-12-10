# SPDX-License-Identifier: LGPL-2.1-or-later
"""Esquisse d'une découpe libre, cotes nommées et esquisse neuve (lot U-f, spécification § 4.3) :
cotes nommées pilotantes lues et réglées par ``setDatum``, refus, esquisse neuve rattachée à la
face de la brute (``Support`` ou ``AttachmentSupport``) et refus d'une pièce de forme libre.
FreeCAD simulé (tests/integration pour le vrai document)."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import Face
from tests.unit.test_usinage_esquisse_objet import FakeConstraint, FakeSketch
from tests.unit.test_usinage_objet import workbench  # noqa: F401


@pytest.fixture
def sketching(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> SimpleNamespace:
    """Module des cotes nommées et de l'esquisse neuve, ``Quantity`` simulée (le texte tient lieu
    de quantité)."""
    edit = importlib.import_module("freecad.menuiserie.features.part_machining_sketch_edit")
    monkeypatch.setattr(edit.App.Units, "Quantity", lambda text: text)
    assert workbench is not None
    return SimpleNamespace(edit=edit)


# --- cotes nommées -------------------------------------------------------------------------


def named() -> FakeSketch:
    sketch = FakeSketch()
    sketch.Constraints = [
        FakeConstraint("Coincident", "", 0.0),
        FakeConstraint("Distance", "largeur", 120.0),
        FakeConstraint("Distance", "", 40.0),  # sans nom : pas montrée
        FakeConstraint("Radius", "rayon", 15.0),
        FakeConstraint("Distance", "repère", 5.0, driving=False),  # de référence : pas pilotante
        FakeConstraint("Angle", "pente", 0.5235987755982988),  # 30° en radians
    ]
    return sketch


def test_les_cotes_nommees_pilotantes_sont_listees_en_mm_et_degres(
    sketching: SimpleNamespace,
) -> None:
    datums = sketching.edit.datums_of(named())
    assert [(d.name, d.kind.value) for d in datums] == [
        ("largeur", "length"),
        ("rayon", "length"),
        ("pente", "angle"),
    ]
    assert [d.value for d in datums] == pytest.approx([120.0, 15.0, 30.0])


def test_regler_une_cote_nommee(sketching: SimpleNamespace) -> None:
    sketch = named()
    sketching.edit.set_datum(sketch, "largeur", 150.5)
    sketching.edit.set_datum(sketch, "pente", 45.0)
    assert sketch.datums == [("largeur", "150.500000000 mm"), ("pente", "45.000000000 deg")]


def test_cote_inconnue_non_finie_ou_refusee_par_l_esquisse(sketching: SimpleNamespace) -> None:
    sketch = named()
    with pytest.raises(ValueError, match="pas de cote nommée « repère »"):
        sketching.edit.set_datum(sketch, "repère", 3.0)
    with pytest.raises(ValueError, match="finie"):
        sketching.edit.set_datum(sketch, "largeur", float("inf"))
    sketch.refuse = ValueError("conflit")
    with pytest.raises(ValueError, match="refuse la cote « largeur » = 10 \\(conflit\\)"):
        sketching.edit.set_datum(sketch, "largeur", 10.0)
    assert sketch.datums == []


def test_lister_les_cotes_d_un_objet_qui_n_est_pas_une_esquisse(sketching: SimpleNamespace) -> None:
    with pytest.raises(TypeError, match="n'est pas une esquisse"):
        sketching.edit.datums_of(SimpleNamespace(Label="Autre"))


# --- esquisse neuve sur une face ---------------------------------------------------------------


class FakeDocument:
    def __init__(self) -> None:
        self.added: list[Any] = []

    def addObject(self, type_id: str, name: str) -> Any:
        created = SimpleNamespace(
            TypeId=type_id, Name=name, Label=name, PropertiesList=["AttachmentSupport"]
        )
        self.added.append(created)
        return created


def blank_of(document: FakeDocument, container: Any = None) -> Any:
    return SimpleNamespace(
        Label="Étagère", Document=document, getParentGeoFeatureGroup=lambda: container
    )


@pytest.mark.parametrize(
    ("face", "number"),
    [
        (Face.X_NEG, 1),
        (Face.X_POS, 2),
        (Face.Y_NEG, 3),
        (Face.Y_POS, 4),
        (Face.Z_NEG, 5),
        (Face.Z_POS, 6),
    ],
)
def test_esquisse_neuve_rattachee_a_la_face_de_la_brute(
    sketching: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, face: Face, number: int
) -> None:
    monkeypatch.setattr(sketching.edit, "is_shaped_part", lambda _blank: False)
    document, groups = FakeDocument(), list[Any]()
    container = SimpleNamespace(addObject=groups.append)
    blank = blank_of(document, container)
    sketch = sketching.edit.new_sketch(blank, face)
    assert sketch.TypeId == "Sketcher::SketchObject" and sketch.MapMode == "FlatFace"
    assert sketch.AttachmentSupport == [(blank, f"Face{number}")]  # la brute, jamais l'usinée
    assert groups == [sketch] and sketch.Label == "Esquisse de découpe"


def test_esquisse_neuve_avant_attachment_support_utilise_support(
    sketching: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sketching.edit, "is_shaped_part", lambda _blank: False)
    document = FakeDocument()
    blank = blank_of(document)
    original = document.addObject

    def old_freecad(type_id: str, name: str) -> Any:
        created = original(type_id, name)
        created.PropertiesList = ["Support"]
        return created

    document.addObject = old_freecad  # type: ignore[method-assign]
    assert sketching.edit.new_sketch(blank, Face.Z_POS).Support == [(blank, "Face6")]


def test_pas_d_esquisse_neuve_sur_une_piece_de_forme_libre(
    sketching: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sketching.edit, "is_shaped_part", lambda _blank: True)
    document = FakeDocument()
    with pytest.raises(ValueError, match="forme libre"):
        sketching.edit.new_sketch(blank_of(document), Face.Z_POS)
    assert document.added == []  # rien n'est créé
