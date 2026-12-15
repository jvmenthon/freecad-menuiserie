# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages : liens de faces propres à chaque assemblage (coulisse, pièce en biais,
onglet) et dessin piloté par un tableur (U14), dans un vrai document (ADR 0074)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_casse, raison_casse
from tests.integration.aides_reparation import SPAN, Caisson, build_caisson, sketch_piece
from tests.integration.aides_reparation_cas import WIDTH, invalid
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Sketcher = pytest.importorskip("Sketcher")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")


# --- Coulisse : le tiroir garde son jeu (Q11) -------------------------------------------------


def add_drawer_side(caisson: Caisson, gap: float = 12.7) -> tuple[Any, Any]:
    """Côté de tiroir parallèle à la joue gauche, à ``gap`` de sa face intérieure, relié par une
    coulisse ; renvoie le côté et la coulisse."""
    from tests.integration.aides_reparation import STAND

    where = App.Placement(App.Vector(20.0 + gap, 10.0, 150.0), STAND)
    side = api.make_wood_part(150.0, 100.0, 16.0, "chene", mark="Tiroir", doc=caisson.doc)
    side.Placement = where
    caisson.doc.recompute()
    slide = api.make_drawer_slide(caisson.parts["G"], side, length=100.0)
    caisson.doc.recompute()
    return side, slide


def test_coulisse_le_tiroir_suit_la_face_du_cote_modifie(document: Any) -> None:
    caisson = build_caisson(document, shaped="G")
    side, slide = add_drawer_side(caisson)
    assert slide.isValid()
    caisson.parts["G"].ProfileThickness = 28.0  # la joue gagne 8 mm vers l'intérieur
    document.recompute()
    outcome = api.repair_joints(
        [caisson.parts["G"]], policy=api.LoopPolicy.KEEP_OUTSIDE, apply=True
    )
    assert outcome.applied and not outcome.conflicts
    assert side.Placement.Base.x == pytest.approx(32.7 + 8.0)  # jeu de 12,7 mm gardé
    assert side.Thickness.Value == pytest.approx(16.0)
    assert slide.isValid() and not invalid(document)


def test_coulisse_la_joue_opposee_ne_deplace_pas_le_tiroir(document: Any) -> None:
    caisson = build_caisson(document, shaped="D")
    side, _ = add_drawer_side(caisson)
    caisson.parts["D"].ProfileThickness = 28.0
    document.recompute()
    plan = repair.plan_repair([caisson.parts["D"]], api.LoopPolicy.KEEP_OUTSIDE)
    assert side.Name not in {a.part for a in plan.actions}


# --- Pièce en biais : soudée à son partenaire (ADR 0024, spécification § 4.4 et 11) ------------


def build_leaning_rail(doc: Any) -> tuple[Any, Any, Any, Any]:
    """Montant converti de 600 x 60 x 22 et traverse inclinée de 10 degrés contre sa face haute
    en Y, assemblés par un tenon-mortaise : esquisse, montant, traverse, assemblage."""
    from tests.integration.test_assemblage_biais import RAIL, placement_of
    from tests.unit.aides_biais import tilted_rail

    sketch, stile = sketch_piece(doc, "H", (600.0, 60.0, 22.0), App.Placement())
    rail = api.make_wood_part(*RAIL, "chene", mark="I", doc=doc)
    rail.Placement = placement_of(tilted_rail(10.0, "pointe"))
    doc.recompute()
    joint = api.make_mortise_tenon(stile, rail)
    doc.recompute()
    assert joint.isValid()
    return sketch, stile, rail, joint


def test_biais_le_montant_deplace_entraine_la_traverse_soudee(document: Any) -> None:
    sketch, stile, rail, joint = build_leaning_rail(document)
    start = rail.Placement.Base
    redraw(sketch, 0.0, 10.0, 600.0, 70.0)  # dessin seulement déplacé de 10 mm en Y
    outcome = api.repair_joints([stile], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert stile.Placement.Base.y == pytest.approx(10.0)
    assert rail.Placement.Base.y == pytest.approx(start.y + 10.0)
    assert rail.Placement.Base.x == pytest.approx(start.x)
    assert rail.Length.Value == pytest.approx(280.0)  # jamais allongée
    assert rail.Placement.Rotation.isSame(App.Placement(start, rail.Placement.Rotation).Rotation)
    assert joint.isValid() and not invalid(document)


def test_biais_le_montant_agrandi_est_un_conflit_sans_deformer_la_traverse(document: Any) -> None:
    sketch, stile, rail, _ = build_leaning_rail(document)
    before = (rail.Placement.Base, rail.Length.Value, rail.Width.Value)
    redraw(sketch, 0.0, 0.0, 600.0, 80.0)  # face haute en Y reculée de 20 mm, face basse fixe
    plan = repair.plan_repair([stile])
    assert [c.cause for c in plan.conflicts] == [model.Cause.JOINT]
    assert not [a for a in plan.actions if a.kind.value != "compensate"]
    outcome = repair.apply_repair(plan)
    assert (rail.Placement.Base, rail.Length.Value, rail.Width.Value) == before
    assert [c.cause for c in outcome.conflicts] == [model.Cause.JOINT]


# --- Onglet : le coin extérieur reste à fleur --------------------------------------------------


def build_miter(doc: Any) -> tuple[Any, Any, Any, Any]:
    """Cadre à onglet : traverse convertie H (500 x 60 x 20, selon +X) et traverse I (selon +Y),
    qui se chevauchent de 60 x 60 au coin ; esquisse de H, H, I, l'onglet."""
    sketch, host = sketch_piece(doc, "H", (500.0, 60.0, 20.0), App.Placement())
    guest = api.make_wood_part(500.0, 60.0, 20.0, "chene", mark="I", doc=doc)
    guest.Placement = App.Placement(
        App.Vector(60.0, 0.0, 0.0), App.Rotation(App.Vector(0, 0, 1), 90)
    )
    doc.recompute()
    joint = api.make_miter(host, guest)
    doc.recompute()
    assert not objet_casse(joint), raison_casse(joint)
    return sketch, host, guest, joint


def test_onglet_bout_exterieur_prolonge_la_piece_voisine_suit(document: Any) -> None:
    sketch, host, guest, joint = build_miter(document)
    redraw(sketch, -20.0, 0.0, 500.0, 60.0)  # le dessin grandit de 20 mm au bout du coin
    outcome = api.repair_joints([host], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert host.Length.Value == pytest.approx(520.0)
    assert host.Shape.BoundBox.XMax == pytest.approx(500.0)  # l'autre bout n'a pas bougé
    assert host.Shape.BoundBox.XMin == pytest.approx(-20.0)
    assert guest.Shape.BoundBox.XMin == pytest.approx(-20.0)  # coin extérieur à fleur
    assert guest.Shape.BoundBox.XMax == pytest.approx(40.0)
    assert guest.Length.Value == pytest.approx(500.0)
    assert not objet_casse(joint), raison_casse(joint)
    assert not invalid(document)


# --- U14 : un seul tableur pilote plusieurs corps ---------------------------------------------


def drive_by_sheet(caisson: Caisson, marks: str) -> Any:
    """Pilote la cote ``Portee`` des esquisses de ``marks`` par la cellule B1 d'un tableur."""
    sheet = caisson.doc.addObject("Spreadsheet::Sheet", "Tableur")
    sheet.set("A1", "Portee")
    sheet.set("B1", str(SPAN))
    sheet.setAlias("B1", "Portee")
    caisson.doc.recompute()
    for mark in marks:
        sketch = caisson.sketches[mark]
        for kind, *args in (
            ("Horizontal", 0),
            ("Horizontal", 2),
            ("Vertical", 1),
            ("Vertical", 3),
            ("Coincident", 0, 1, -1, 1),
            ("DistanceY", 1, 1, 1, 2, WIDTH),
        ):
            sketch.addConstraint(Sketcher.Constraint(kind, *args))
        index = sketch.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, SPAN))
        sketch.renameConstraint(index, "Portee")
        sketch.setExpression("Constraints.Portee", "Tableur.Portee")
    caisson.doc.recompute()
    return sheet


def test_u14_un_tableur_plusieurs_pieces_une_seule_proposition(document: Any) -> None:
    caisson = build_caisson(document, shaped="TF")
    sheet = drive_by_sheet(caisson, "TF")
    assert not repair.plan_repair(repair.shaped_parts_of(document)).groups
    sheet.set("B1", str(SPAN + 10.0))
    document.recompute()
    parts = repair.shaped_parts_of(document)
    plan = repair.plan_repair(parts)
    assert len(plan.groups) == 1  # une seule proposition pour les deux pièces modifiées
    assert {m.part.Name for m in plan.groups[0].modified} == {
        caisson.parts["T"].Name,
        caisson.parts["F"].Name,
    }
    outcome = api.repair_joints(apply=True)
    assert outcome.applied and not outcome.conflicts
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(document)
    assert not api.repair_joints().actions
