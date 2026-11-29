# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages (ADR 0074, lot RA-c) : cas U3 (plateau et traverse), U8 (Std Parts),
pièce sans assemblage, conflits avec solutions, contrôle des assemblages, « Laisser en l'état »."""

from __future__ import annotations

from typing import Any

import pytest

from tests.integration.aides_reparation import Caisson, build_caisson, sketch_piece
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")
repair = pytest.importorskip("freecad.menuiserie.features.joint_repair")
model = pytest.importorskip("freecad.menuiserie.features.joint_repair_model")

SPAN = 320.0


def invalid(doc: Any) -> list[str]:
    return [obj.Name for obj in doc.Objects if "Invalid" in obj.State or not obj.isValid()]


def global_x(part: Any) -> float:
    return float(part.getGlobalPlacement().Base.x)


# --- U3 : pied raccourci par le haut ---------------------------------------------------------


def test_u3_plateau_et_traverse_descendent(document: Any) -> None:
    standing = App.Rotation(App.Vector(0, 1, 0), -90)  # longueur du pied selon +Z
    sketch, leg = sketch_piece(
        document, "P", (720.0, 45.0, 22.0), App.Placement(App.Vector(22, 0, 0), standing)
    )
    top = api.make_wood_part(600, 300, 20, "chene", mark="Q", doc=document)
    top.Placement = App.Placement(App.Vector(-100, -100, 720), App.Rotation())
    rail = api.make_wood_part(400, 45, 22, "chene", mark="R", doc=document)
    rail.Placement = App.Placement(App.Vector(22, 0, 698), App.Rotation())
    document.recompute()
    api.make_mortise_tenon(top, leg)
    api.make_mortise_tenon(leg, rail)
    api.make_biscuits(top, rail)
    document.recompute()
    assert not invalid(document)
    redraw(sketch, 0.0, 0.0, 700.0, 45.0)  # raccourci de 20 mm par le haut
    plan = repair.plan_repair([leg])
    assert not plan.choice_required and not plan.conflicts
    assert {a.part for a in plan.actions} == {top.Name, rail.Name}
    outcome = api.repair_joints([leg], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert top.Placement.Base.z == pytest.approx(700.0)
    assert rail.Placement.Base.z == pytest.approx(678.0)  # elle descend, elle ne se raccourcit pas
    assert rail.Length.Value == pytest.approx(400.0)
    assert top.Thickness.Value == pytest.approx(20.0)
    assert leg.Length.Value == pytest.approx(700.0)
    assert not invalid(document)


# --- U8 : assemblage entre deux Std Parts ------------------------------------------------------


def test_u8_assemblage_entre_deux_std_parts(document: Any) -> None:
    caisson = build_caisson(document, shaped="T", joints=False)
    cabinet = document.addObject("App::Part", "Caisson")
    drawer = document.addObject("App::Part", "Tiroir")
    turn = App.Rotation(App.Vector(0, 0, 1), 90)
    drawer.Placement = App.Placement(App.Vector(500, 700, 50), turn)
    shelf = caisson.parts["T"]
    where = shelf.Placement
    for mark in "GDSF":
        cabinet.addObject(caisson.parts[mark])
    drawer.addObject(caisson.sketches["T"])
    drawer.addObject(shelf)
    shelf.Placement = drawer.Placement.inverse() * where
    document.recompute()
    for host, guest in (("G", "S"), ("G", "T"), ("G", "F"), ("D", "S"), ("D", "T"), ("D", "F")):
        api.make_mortise_tenon(caisson.parts[host], caisson.parts[guest])
    document.recompute()
    assert not invalid(document)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    outcome = api.repair_joints([shelf], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert global_x(caisson.parts["D"]) == pytest.approx(350.0)
    assert global_x(caisson.parts["G"]) == pytest.approx(0.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert shelf.Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(document)


def test_u8_compensation_dans_le_repere_du_conteneur(document: Any) -> None:
    """Dessin allongé vers la gauche, pièce rangée dans un Std Part tourné : la face droite reste
    en place dans le repère global."""
    caisson = build_caisson(document, shaped="T", joints=False)
    drawer = document.addObject("App::Part", "Tiroir")
    drawer.Placement = App.Placement(
        App.Vector(500, 700, 50), App.Rotation(App.Vector(0, 0, 1), 90)
    )
    shelf = caisson.parts["T"]
    where = shelf.Placement
    drawer.addObject(caisson.sketches["T"])
    drawer.addObject(shelf)
    shelf.Placement = drawer.Placement.inverse() * where
    document.recompute()
    redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, 120.0)
    assert api.repair_joints([shelf], apply=True).applied
    right = shelf.getGlobalPlacement().multVec(App.Vector(shelf.Length.Value, 0, 0)).x
    assert right == pytest.approx(20.0 + SPAN)
    assert global_x(shelf) == pytest.approx(10.0)


# --- Pièce sans assemblage -------------------------------------------------------------------


def test_piece_sans_assemblage_compensation_seule(document: Any) -> None:
    sketch, part = sketch_piece(document, "P", (300.0, 120.0, 22.0), App.Placement())
    redraw(sketch, -100.0, 0.0, 300.0, 120.0)
    plan = repair.plan_repair([part])
    assert [(a.kind, a.axis, a.amount) for a in plan.actions] == [
        (model.ActionKind.COMPENSATE, 0, pytest.approx(-100.0))
    ]
    assert plan.notes and not plan.conflicts
    outcome = api.repair_joints([part], apply=True)
    assert outcome.applied and outcome.notes == plan.notes
    assert part.Placement.Base.x == pytest.approx(-100.0)  # grandit vers la gauche
    assert part.Length.Value == pytest.approx(400.0)
    assert part.getGlobalPlacement().multVec(App.Vector(400, 0, 0)).x == pytest.approx(300.0)


def test_laisser_en_l_etat(document: Any) -> None:
    document.UndoMode = 1
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    shelf = caisson.parts["T"]
    before = document.UndoCount
    assert repair.accept_drawing([shelf]) == 1
    assert document.UndoCount == before + 1
    assert document.UndoNames[0] == "Accepter le dessin"
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)  # rien n'a bougé
    assert repair.plan_repair([shelf]).is_empty
    assert repair.accept_drawing([shelf]) == 0


# --- Conflits, solutions, contrôle ------------------------------------------------------------


def pin_right_side(caisson: Caisson) -> None:
    """Position de la joue droite pilotée par une expression."""
    caisson.parts["D"].setExpression("Placement.Base.x", "340 mm")
    caisson.doc.recompute()


def test_conflit_position_par_expression_avec_solution(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    pin_right_side(caisson)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    (conflict,) = plan.conflicts
    assert conflict.cause is model.Cause.EXPRESSION
    assert conflict.parts == (caisson.parts["D"].Name,)
    assert conflict.text and "expression" in conflict.text
    assert conflict.solutions == (
        model.SolutionKind.LEAVE,
        model.SolutionKind.REMOVE_EXPRESSION,
    )
    outcome = repair.apply_repair(plan)  # « laisser défait » : le reste est appliqué
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert [c.cause for c in outcome.conflicts] == [model.Cause.EXPRESSION]


def test_solution_retirer_l_expression(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    pin_right_side(caisson)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    choices = {plan.conflicts[0].subject: model.SolutionKind.REMOVE_EXPRESSION}
    outcome = repair.apply_repair(plan, choices)
    assert not outcome.conflicts
    assert not caisson.parts["D"].ExpressionEngine
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)


def test_solution_pas_encore_disponible_refusee_avant_ecriture(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    pin_right_side(caisson)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    with pytest.raises(ValueError, match="pas encore disponible"):
        repair.apply_repair(plan, {plan.conflicts[0].subject: model.SolutionKind.DISSOCIATE})
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN)  # rien n'a été écrit


def test_controle_d_un_assemblage_devenu_impossible(document: Any) -> None:
    """La joue droite ne bouge pas (expression) et la tablette la traverse de part en part : le
    tenon est hors de sa mortaise ; l'assemblage est un conflit proposé à la suppression."""
    caisson = build_caisson(document, shaped="T")
    pin_right_side(caisson)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 30.0, 120.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    outcome = repair.apply_repair(plan)
    broken = [c for c in outcome.conflicts if c.cause is model.Cause.JOINT]
    assert broken
    joint = caisson.joints["D", "T"]
    assert any(joint.Name in c.joints for c in broken)
    assert all(model.SolutionKind.DELETE_JOINT in c.solutions for c in broken)
    assert outcome.applied


def test_solution_supprimer_l_assemblage(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    pin_right_side(caisson)
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 30.0, 120.0)
    first = repair.apply_repair(repair.plan_repair([caisson.parts["T"]]))
    names = {name for c in first.conflicts if c.cause is model.Cause.JOINT for name in c.joints}
    assert names
    # la référence est acceptée : on rejoue la solution sur les assemblages en conflit
    for conflict in first.conflicts:
        if conflict.cause is model.Cause.JOINT:
            repair.apply_solutions(document, (conflict,), {conflict.subject: conflict.solutions[1]})
    document.recompute()
    assert not [name for name in names if document.getObject(name) is not None]


def test_copie_de_repetition_conflit_avec_la_solution_dissocier(document: Any) -> None:
    """Les copies suivent leur source (lot RA-d pour leurs assemblages) : conflit expliqué."""
    caisson = build_caisson(document, shaped="T")
    shelf = caisson.parts["T"]
    repetition = api.make_repeat([shelf], api.RepeatParams(count=2, step=150.0, axis="Y"))
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    plan = repair.plan_repair([shelf])
    assert plan.conflicts  # une par copie
    for conflict in plan.conflicts:
        assert conflict.cause is model.Cause.COPY
        assert conflict.parts and conflict.parts[0] != shelf.Name
        assert conflict.solutions == (model.SolutionKind.LEAVE, model.SolutionKind.DISSOCIATE)
    assert repetition is not None
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)  # rien d'écrit
