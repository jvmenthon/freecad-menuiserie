# SPDX-License-Identifier: LGPL-2.1-or-later
"""Références d'un usinage à une autre pièce ou à un ensemble sur l'objet « Usinage » (lot U-b2,
spécification § 5 bis) : position et taille suivies quand l'autre pièce bouge ou change de taille,
ensemble lu par ses cotes et son placement, référence perdue qui garde sa dernière valeur et
avertit, refus de la boucle, détachement. FreeCAD simulé (tests/integration pour le vrai document).
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import Anchor, Anchored, Drilling, Face, Slot
from tests.unit.test_usinage_objet import FakeObject, quantity, workbench  # noqa: F401

DOCUMENT = SimpleNamespace(Name="Doc")
PLATE = (600.0, 400.0, 18.0)


class FakePlacement:
    """``Placement`` translaté : ``toMatrix().A`` (matrice 4 x 4 par lignes)."""

    def __init__(self, x: float, y: float, z: float) -> None:
        self.matrix = SimpleNamespace(
            A=(1.0, 0.0, 0.0, x, 0.0, 1.0, 0.0, y, 0.0, 0.0, 1.0, z, 0.0, 0.0, 0.0, 1.0)
        )

    def toMatrix(self) -> Any:
        return self.matrix


class FakePart:
    """Pièce de bois brute simulée, déplaçable (``at``) et redimensionnable."""

    def __init__(self, name: str, size: tuple[float, float, float], at: tuple[float, ...]) -> None:
        self.Name = self.Label = name
        self.Length, self.Width, self.Thickness = (quantity(value) for value in size)
        self.at = at
        self.Document = DOCUMENT
        self.OutListRecursive: list[Any] = []

    def getGlobalPlacement(self) -> FakePlacement:
        return FakePlacement(*self.at)


class FakeFurniture:
    """Ensemble simulé : cotes, ``Origin`` et Std Part qui porte son placement."""

    def __init__(self, size: tuple[float, float, float], at: tuple[float, ...]) -> None:
        self.Name = self.Label = "Caisson"
        self.Width, self.Depth, self.Height = (quantity(value) for value in size)
        self.Origin = SimpleNamespace(x=0.0, y=0.0, z=0.0)
        self.Document = DOCUMENT
        self.OutListRecursive: list[Any] = []
        self.std_part = SimpleNamespace(
            TypeId="App::Part", getGlobalPlacement=lambda: FakePlacement(*at)
        )

    def getParentGeoFeatureGroup(self) -> Any:
        return self.std_part


def install_refs(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    """Module des références, prédicats de pièce et d'ensemble branchés sur les doublures."""
    module = importlib.import_module("freecad.menuiserie.features.part_machining_refs")
    footprint = importlib.import_module("freecad.menuiserie.features.part_machining_footprint")
    machined = SimpleNamespace(Name="Machined")
    # Les prédicats sont importés par nom dans chaque module : on les remplace là où ils sont lus.
    monkeypatch.setattr(module, "is_timber", lambda obj: isinstance(obj, FakePart))
    monkeypatch.setattr(footprint, "is_timber", lambda obj: isinstance(obj, FakePart))
    monkeypatch.setattr(module, "is_furniture", lambda obj: isinstance(obj, FakeFurniture))
    monkeypatch.setattr(module, "machined_part_of", lambda _blank: machined)
    yield SimpleNamespace(module=module, machined=machined, workbench=workbench)


@pytest.fixture
def refs(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    """Module des références et doublures de pièces (:func:`install_refs`)."""
    yield from install_refs(workbench, monkeypatch)


def usinage(refs: SimpleNamespace, host: FakePart, **values: Any) -> Any:
    obj = FakeObject(host, Name="Usinage", Document=DOCUMENT, ExpressionEngine=[], **values)
    obj.__dict__["setExpression"] = lambda name, text: obj.__dict__["expressions"].append(
        (name, text)
    )
    obj.__dict__["expressions"] = []
    obj.__dict__["Proxy"] = object.__new__(refs.workbench.part_machining.PartMachining)
    return obj


def position(refs: SimpleNamespace, obj: Any, axis: str = "u") -> float:
    description = refs.workbench.part_machining.description_of_machining(obj)
    return float(getattr(description, axis).resolve(PLATE[0] if axis == "u" else PLATE[1]))


def make(refs: SimpleNamespace) -> tuple[FakePart, FakePart, Any]:
    host = FakePart("Plateau", PLATE, (0.0, 0.0, 0.0))
    post = FakePart("Montant", (45.0, 45.0, 700.0), (100.0, 200.0, 0.0))
    return host, post, usinage(refs, host, ShapeLength=20.0, ShapeWidth=10.0)


# --- position ---------------------------------------------------------------------------------


def test_la_position_suit_l_autre_piece_qui_bouge(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    assert position(refs, obj) == pytest.approx(122.5)  # milieu du montant
    post.at = (200.0, 200.0, 0.0)
    assert position(refs, obj) == pytest.approx(222.5)


def test_la_position_suit_l_autre_piece_qui_change_de_taille(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    post.Length = quantity(100.0)
    assert position(refs, obj) == pytest.approx(150.0)


def test_la_position_ne_depend_pas_du_deplacement_commun(refs: SimpleNamespace) -> None:
    host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    host.at, post.at = (1000.0, 0.0, 0.0), (1100.0, 200.0, 0.0)
    assert position(refs, obj) == pytest.approx(122.5)


def test_position_sur_une_face_de_l_autre_piece(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    obj.__dict__.update(UReference="start", UOffset=5.0)
    refs.module.set_reference(obj, Slot.U, post, Face.X_POS)  # face de fin du montant : u = 145
    assert position(refs, obj) == pytest.approx(150.0)
    assert refs.module.reference_of(obj, Slot.U).face is Face.X_POS


def test_position_sur_v_et_u_independantes(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.V, post)
    assert position(refs, obj, "v") == pytest.approx(222.5)
    assert position(refs, obj) == pytest.approx(300.0)  # u : centre de la pièce, inchangé


# --- taille -----------------------------------------------------------------------------------


def test_taille_de_la_reference_plus_le_jeu(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.LENGTH, post, gap=1.0)
    refs.module.set_reference(obj, Slot.WIDTH, post, gap=0.5)
    values = refs.workbench.part_machining.effective_values(obj)
    assert (values["ShapeLength"], values["ShapeWidth"]) == (46.0, 45.5)
    post.Width = quantity(60.0)
    assert refs.workbench.part_machining.effective_values(obj)["ShapeWidth"] == 60.5


def test_taille_prise_sur_une_face_de_chant_est_celle_de_la_piece(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.LENGTH, post, Face.X_POS)  # vue de chant sur u
    assert refs.workbench.part_machining.effective_values(obj)["ShapeLength"] == 45.0


def test_poser_une_taille_retire_l_expression_de_la_cote(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    obj.__dict__["ExpressionEngine"] = [(".ShapeLength", "5 mm")]
    refs.module.set_reference(obj, Slot.LENGTH, post)
    assert obj.__dict__["expressions"] == [("ShapeLength", None)]


# --- ensemble ---------------------------------------------------------------------------------


def test_un_ensemble_est_lu_par_ses_cotes_et_le_placement_de_son_std_part(
    refs: SimpleNamespace,
) -> None:
    host, _post, obj = make(refs)
    cabinet = FakeFurniture((800.0, 500.0, 1800.0), (50.0, 0.0, 0.0))
    refs.module.set_reference(obj, Slot.U, cabinet)
    assert position(refs, obj) == pytest.approx(450.0)  # milieu de [50, 850]
    cabinet.std_part.getGlobalPlacement = lambda: FakePlacement(150.0, 0.0, 0.0)
    assert position(refs, obj) == pytest.approx(550.0)
    refs.module.set_reference(obj, Slot.LENGTH, cabinet, gap=2.0)
    assert refs.workbench.part_machining.effective_values(obj)["ShapeLength"] == 802.0
    assert host.OutListRecursive == []  # rien n'est lu de la forme des membres


# --- référence perdue -------------------------------------------------------------------------


def test_reference_perdue_garde_sa_derniere_valeur_et_avertit(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    refs.workbench.part_machining.PartMachining.execute(object(), obj)
    assert refs.workbench.report == []
    post.at = (200.0, 200.0, 0.0)
    refs.workbench.part_machining.PartMachining.execute(object(), obj)  # cache mis à jour
    obj.PositionLinkU = None  # l'autre pièce est supprimée : FreeCAD vide le lien
    post.at = (999.0, 0.0, 0.0)
    assert position(refs, obj) == pytest.approx(222.5)  # dernière valeur lue
    refs.workbench.part_machining.PartMachining.execute(object(), obj)
    [message] = refs.workbench.report
    assert "première cote de position" in message and "garde sa dernière valeur" in message
    assert refs.module.reference_of(obj, Slot.U) is None
    assert refs.module.active_slots(obj) == [Slot.U]  # toujours une référence, perdue
    assert refs.workbench.part_machining.machining_solids(obj)  # recalcul non bloqué


def test_reference_perdue_ne_bloque_pas_le_recalcul_et_ne_leve_rien(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.LENGTH, post)
    obj.LengthLink = None
    resolution = refs.module.resolve_references(obj)
    assert set(resolution.lost) == {Slot.LENGTH}
    assert resolution.spans[Slot.LENGTH].u.size == 45.0
    assert refs.workbench.part_machining.effective_values(obj)["ShapeLength"] == 45.0


def test_face_inconnue_ou_cotes_invalides_sont_perdues(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    obj.PositionLinkU = (post, ["Face3"])
    assert "face inconnue" in refs.module.resolve_references(obj).lost[Slot.U]
    obj.PositionLinkU = (post, [])
    post.Length = quantity(-1.0)
    assert "cotes sont invalides" in refs.module.resolve_references(obj).lost[Slot.U]


def test_la_valeur_lue_est_gardee_au_recalcul(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    assert refs.module.parse_cache(obj)[Slot.U].u.lo == 100.0
    post.at = (300.0, 200.0, 0.0)
    refs.workbench.part_machining.PartMachining.execute(object(), obj)
    assert refs.module.parse_cache(obj)[Slot.U].u.lo == 300.0


# --- refus ------------------------------------------------------------------------------------


def test_refus_de_la_piece_usinee_elle_meme(refs: SimpleNamespace) -> None:
    host, _post, obj = make(refs)
    with pytest.raises(ValueError, match="pièce qu'il usine"):
        refs.module.set_reference(obj, Slot.U, host)
    assert refs.module.active_slots(obj) == []


@pytest.mark.parametrize("depends_on", ["usinage", "pièce usinée"])
def test_refus_d_une_piece_qui_depend_de_la_piece_usinee(
    refs: SimpleNamespace, depends_on: str
) -> None:
    _host, post, obj = make(refs)
    post.OutListRecursive = [obj if depends_on == "usinage" else refs.machined]
    with pytest.raises(ValueError, match="boucle"):
        refs.module.check_reference_target(obj, post)
    with pytest.raises(ValueError, match="boucle"):
        refs.module.set_reference(obj, Slot.U, post)
    assert refs.module.active_slots(obj) == []


def test_refus_de_ce_qui_n_est_ni_piece_ni_ensemble(refs: SimpleNamespace) -> None:
    _host, _post, obj = make(refs)
    other = SimpleNamespace(Label="Vis", Document=DOCUMENT)
    with pytest.raises(TypeError, match="ni une pièce"):
        refs.module.check_reference_target(obj, other)
    elsewhere = FakePart("Loin", PLATE, (0.0, 0.0, 0.0))
    elsewhere.Document = SimpleNamespace(Name="Autre")
    with pytest.raises(ValueError, match="autre document"):
        refs.module.check_reference_target(obj, elsewhere)


def test_une_boucle_apparue_apres_coup_est_une_reference_perdue(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    post.OutListRecursive = [refs.machined]  # une expression de la pièce lit maintenant la usinée
    resolution = refs.module.resolve_references(obj)
    assert "boucle" in resolution.lost[Slot.U]
    assert position(refs, obj) == pytest.approx(122.5)


# --- détachement et anciens documents ---------------------------------------------------------


def test_detacher_rend_la_valeur_saisie(refs: SimpleNamespace) -> None:
    _host, post, obj = make(refs)
    obj.__dict__.update(UReference="start", UOffset=30.0)
    refs.module.set_reference(obj, Slot.U, post)
    assert position(refs, obj) == pytest.approx(130.0)
    refs.module.clear_reference(obj, Slot.U)
    assert position(refs, obj) == pytest.approx(30.0)
    assert refs.module.active_slots(obj) == []
    assert obj.ReferenceCache == "{}"
    refs.module.clear_reference(obj, Slot.U)  # sans effet sur un emplacement libre


def test_un_usinage_sans_reference_ni_propriete_se_calcule_comme_avant(
    refs: SimpleNamespace,
) -> None:
    """Ancien document (version 1) : aucune propriété de référence, valeurs inchangées."""
    host, _post, _obj = make(refs)
    old = FakeObject(host, UReference="start", UOffset=40.0)
    assert not refs.module.has_references(old)
    description = refs.workbench.part_machining.description_of_machining(old)
    assert description.u.resolve(600.0) == 40.0
    assert refs.workbench.part_machining.read_values(old)["LengthGap"] == 0.0
    refs.workbench.part_machining.PartMachining.execute(object(), old)
    assert refs.workbench.report == []
    assert "ReferenceCache" not in old.__dict__["written"]


def test_controle_d_un_usinage_avec_references(refs: SimpleNamespace) -> None:
    """``referenced_description`` : la description à écrire est contrôlée avec les références."""
    _host, post, obj = make(refs)
    refs.module.set_reference(obj, Slot.U, post)
    wanted = Drilling(u=Anchored(Anchor.CENTER, 10.0))  # valeur saisie, avant la référence
    checked = refs.workbench.part_machining.referenced_description(obj, wanted)
    assert checked.u.resolve(600.0) == pytest.approx(132.5)
