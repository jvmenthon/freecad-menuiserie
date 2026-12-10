# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages après la modification d'une pièce en bois (ADR 0074, lot RA-c, cas
U1, U2, U3, U4, U10 et U13 de ``docs/specs/reparer-les-assemblages.md``), dans un vrai document."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_invalide
from tests.integration.aides_reparation import Caisson, build_caisson
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")
kit = importlib.import_module("freecad.menuiserie.kit.resolve")

SPAN = 320.0


def placed_x(part: Any) -> float:
    return float(part.Placement.Base.x)


def stretch_right(caisson: Caisson, mark: str = "T", by: float = 10.0) -> None:
    """Allonge la pièce en bois ``mark`` de ``by`` mm à droite dans son esquisse."""
    redraw(caisson.sketches[mark], 0.0, 0.0, SPAN + by, 120.0)


def invalid(doc: Any) -> list[str]:
    return [obj.Name for obj in doc.Objects if objet_invalide(obj)]


# --- U1 : tablette convertie allongée à droite ------------------------------------------------


def test_u1_tablette_allongee_a_droite(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch_right(caisson)
    assert not invalid(document)  # les tenons sont encore dans les mortaises
    plan = repair.plan_repair([caisson.parts["T"]])
    assert not plan.choice_required and not plan.conflicts
    moved = {(a.part, a.kind.value, a.axis): a.amount for a in plan.actions}
    assert moved == {
        (caisson.parts["D"].Name, "move", 0): pytest.approx(10.0),
        (caisson.parts["S"].Name, "resize", 0): pytest.approx(10.0),
        (caisson.parts["F"].Name, "resize", 0): pytest.approx(10.0),
    }
    assert all(a.text for a in plan.actions)
    assert placed_x(caisson.parts["D"]) == 340.0  # sans écriture : rien n'a bougé


@pytest.mark.parametrize("policy", [None, kit.LoopPolicy.KEEP_OUTSIDE])
def test_u1_application(document: Any, policy: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch_right(caisson)
    outcome = api.repair_joints([caisson.parts["T"]], policy=policy, apply=True)
    assert outcome.applied and not outcome.conflicts
    assert placed_x(caisson.parts["D"]) == pytest.approx(350.0)
    assert placed_x(caisson.parts["G"]) == pytest.approx(0.0)
    assert placed_x(caisson.parts["S"]) == pytest.approx(20.0)
    for mark in "SF":
        assert caisson.sizes(mark)[0] == pytest.approx(SPAN + 10.0)
    assert caisson.parts["T"].Length.Value == pytest.approx(SPAN + 10.0)
    assert caisson.x_range("S") == (20.0, 350.0)
    assert not invalid(document)
    # référence acceptée : plus rien à réparer
    assert not api.repair_joints([caisson.parts["T"]]).actions


def test_une_seule_entree_d_annulation(document: Any) -> None:
    document.UndoMode = 1
    caisson = build_caisson(document, shaped="T")
    stretch_right(caisson)
    before = document.UndoCount
    api.repair_joints([caisson.parts["T"]], apply=True)
    assert document.UndoCount == before + 1
    assert document.UndoNames[0] == "Réparer les assemblages"
    document.undo()
    assert placed_x(caisson.parts["D"]) == pytest.approx(340.0)
    assert caisson.sizes("S")[0] == pytest.approx(SPAN)
    assert repair.plan_repair([caisson.parts["T"]]).actions  # le dessin est de nouveau modifié


# --- U2 : joue épaissie, deux règles ---------------------------------------------------------


def thicken(caisson: Caisson, thickness: float = 28.0) -> None:
    caisson.parts["G"].ProfileThickness = thickness
    caisson.doc.recompute()


def test_u2_choix_requis_sans_regle(document: Any) -> None:
    caisson = build_caisson(document, shaped="G")
    thicken(caisson)
    plan = repair.plan_repair([caisson.parts["G"]])
    assert plan.choice_required
    assert not [a for a in plan.actions if a.kind.value != "compensate"]
    with pytest.raises(ValueError, match="cotes extérieures"):
        repair.apply_repair(plan)
    outcome = api.repair_joints([caisson.parts["G"]], apply=True)
    assert outcome.choice_required and not outcome.applied
    assert placed_x(caisson.parts["D"]) == 340.0


def test_u2_garder_les_cotes_exterieures(document: Any) -> None:
    caisson = build_caisson(document, shaped="G")
    thicken(caisson)
    outcome = api.repair_joints(
        [caisson.parts["G"]], policy=api.LoopPolicy.KEEP_OUTSIDE, apply=True
    )
    assert outcome.applied and not outcome.conflicts
    assert placed_x(caisson.parts["D"]) == pytest.approx(340.0)
    for mark in "STF":
        assert placed_x(caisson.parts[mark]) == pytest.approx(28.0)
        assert caisson.sizes(mark)[0] == pytest.approx(SPAN - 8.0)
    assert not invalid(document)


def test_u2_garder_l_interieur(document: Any) -> None:
    caisson = build_caisson(document, shaped="G")
    thicken(caisson)
    outcome = api.repair_joints([caisson.parts["G"]], policy=api.LoopPolicy.KEEP_INSIDE, apply=True)
    assert outcome.applied and not outcome.conflicts
    assert placed_x(caisson.parts["D"]) == pytest.approx(348.0)
    for mark in "STF":
        assert placed_x(caisson.parts[mark]) == pytest.approx(28.0)
        assert caisson.sizes(mark)[0] == pytest.approx(SPAN)
    assert not invalid(document)


# --- U4 : le dessin grandit vers la gauche ----------------------------------------------------


def test_u4_dessin_allonge_vers_la_gauche(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, 120.0)
    outcome = api.repair_joints([caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    t = caisson.parts["T"]
    assert placed_x(t) == pytest.approx(10.0)  # compensation : sa face droite n'a pas bougé
    assert caisson.x_range("T")[1] == pytest.approx(340.0)
    assert t.Length.Value == pytest.approx(SPAN + 10.0)
    assert placed_x(caisson.parts["D"]) == pytest.approx(340.0)  # la joue droite est immobile
    assert placed_x(caisson.parts["G"]) == pytest.approx(-10.0)  # celle de gauche suit
    for mark in "SF":  # dessus et fond s'allongent vers la gauche, face droite immobile
        assert caisson.x_range(mark) == (10.0, 340.0)
    assert not invalid(document)


# --- U13 : dessin seulement déplacé -----------------------------------------------------------


def test_u13_dessin_deplace_la_piece_et_ses_partenaires_suivent(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 10.0, 0.0, SPAN + 10.0, 120.0)
    assert api.repair_joints([caisson.parts["T"]], apply=True).applied
    for mark in "GDSTF":
        assert placed_x(caisson.parts[mark]) == pytest.approx(
            {"G": 10.0, "D": 350.0, "S": 30.0, "T": 30.0, "F": 30.0}[mark]
        )
    for mark in "STF":
        assert caisson.sizes(mark)[0] == pytest.approx(SPAN)
    assert not invalid(document)


# --- U10 : rien à réparer ---------------------------------------------------------------------


def test_u10_perçage_sans_changement_d_encombrement(document: Any) -> None:
    import Part

    caisson = build_caisson(document, shaped="T")
    sketch = caisson.sketches["T"]
    sketch.addGeometry(Part.Circle(App.Vector(150, 60, 0), App.Vector(0, 0, 1), 15), False)
    document.recompute()
    plan = repair.plan_repair([caisson.parts["T"]])
    assert plan.is_empty
    outcome = api.repair_joints(apply=True)
    assert not outcome.actions and not outcome.conflicts and not outcome.applied
