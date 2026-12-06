# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages : copies de répétition, ensembles, meuble tourné dans le document,
autres axes et plusieurs pièces modifiées (ADR 0074), dans un vrai document."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.aides_reparation import SPAN, Caisson, build_caisson
from tests.integration.aides_reparation_cas import WIDTH, invalid, stretch
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")

Reopen = Callable[[Any], Any]


# --- Copies de répétition ---------------------------------------------------------------------


def test_copies_compensation_du_bas_suivie_par_chaque_copie(document: Any) -> None:
    """Le barreau est raccourci par le bas de son dessin : la source est compensée, ses copies la
    suivent (expression) ; la traverse du haut, jamais touchée, ne bouge pas."""
    from tests.integration.test_reparation_repetitions import HEIGHT, build_rail

    sketch, bar, rail, repetition = build_rail(document)
    redraw(sketch, 20.0, 0.0, HEIGHT, 20.0)  # 20 mm de moins au pied
    outcome = api.repair_joints([bar], apply=True)
    assert outcome.applied and not outcome.conflicts
    copies = repeat.copies_of(repetition)
    assert len(copies) == 6
    for piece in (bar, *copies):
        assert piece.Length.Value == pytest.approx(HEIGHT - 20.0)
        assert piece.Placement.Base.z == pytest.approx(20.0)  # face haute inchangée
    assert rail.Placement.Base.z == pytest.approx(HEIGHT)
    assert not invalid(document)


def test_copies_annuler_puis_retablir(document: Any) -> None:
    from tests.integration.test_reparation_repetitions import HEIGHT, build_rail

    document.UndoMode = 1
    sketch, bar, rail, repetition = build_rail(document)
    redraw(sketch, 0.0, 0.0, HEIGHT - 20.0, 20.0)
    api.repair_joints([bar], apply=True)
    document.undo()
    document.recompute()
    assert rail.Placement.Base.z == pytest.approx(HEIGHT)
    document.redo()
    document.recompute()
    assert rail.Placement.Base.z == pytest.approx(HEIGHT - 20.0)
    for piece in repeat.copies_of(repetition):
        assert piece.Length.Value == pytest.approx(HEIGHT - 20.0)
    assert not invalid(document)
    assert not api.repair_joints().actions


def test_copies_reparation_puis_reouverture(document: Any, rouvrir: Reopen) -> None:
    from tests.integration.test_reparation_repetitions import HEIGHT, build_rail

    sketch, bar, rail, repetition = build_rail(document)
    redraw(sketch, 0.0, 0.0, HEIGHT - 20.0, 20.0)
    api.repair_joints([bar], apply=True)
    rail_name, repeat_name = rail.Name, repetition.Name
    reopened = rouvrir(document)
    reopened.recompute()
    assert not invalid(reopened)
    assert reopened.getObject(rail_name).Placement.Base.z == pytest.approx(HEIGHT - 20.0)
    assert len(repeat.copies_of(reopened.getObject(repeat_name))) == 6
    assert not api.repair_joints().actions  # ni la source ni ses copies ne sont à réparer


def test_u12_quart_de_tour_de_la_source_copies_comprises_sans_proposition(document: Any) -> None:
    from tests.integration.test_reparation_repetitions import build_rail

    _, bar, _, repetition = build_rail(document)
    spin = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90))
    bar.SourceAxes = spin.multiply(bar.SourceAxes)
    document.recompute()
    plan = repair.plan_repair(repair.shaped_parts_of(document))
    assert not [m for g in plan.groups for m in g.modified]
    for piece in repeat.copies_of(repetition):
        assert repair.plan_repair([piece]).is_empty


# --- Ensembles : annuler / rétablir et réouverture --------------------------------------------


def global_x(part: Any) -> float:
    return float(part.getGlobalPlacement().Base.x)


def test_ensembles_annuler_puis_retablir(document: Any) -> None:
    from tests.integration.aides_reparation_ensembles import build_desk

    document.UndoMode = 1
    desk = build_desk(document)
    width_before = desk.parent.Width.Value
    redraw(desk.caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, WIDTH)
    api.repair_joints([desk.caisson.parts["T"]], apply=True)
    document.undo()
    document.recompute()
    assert global_x(desk.panel) == pytest.approx(360.0)
    assert desk.parent.Width.Value == pytest.approx(width_before)
    document.redo()
    document.recompute()
    assert global_x(desk.caisson.parts["D"]) == pytest.approx(350.0)
    assert global_x(desk.panel) == pytest.approx(370.0)
    assert not invalid(document)
    assert not api.repair_joints().actions


def test_ensembles_reparation_puis_reouverture(document: Any, rouvrir: Reopen) -> None:
    from tests.integration.aides_reparation_ensembles import build_desk

    desk = build_desk(document)
    redraw(desk.caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, WIDTH)
    api.repair_joints([desk.caisson.parts["T"]], apply=True)
    names = {
        "panel": desk.panel.Name,
        "right": desk.caisson.parts["D"].Name,
        "parent": desk.parent.Name,
    }
    width = desk.parent.Width.Value
    reopened = rouvrir(document)
    reopened.recompute()
    assert not invalid(reopened)
    assert global_x(reopened.getObject(names["panel"])) == pytest.approx(370.0)
    assert global_x(reopened.getObject(names["right"])) == pytest.approx(350.0)
    assert reopened.getObject(names["parent"]).Width.Value == pytest.approx(width)
    assert not api.repair_joints().actions


# --- Repère de résolution : le meuble entier tourné dans le document --------------------------

TURNS = {
    "quart de tour autour de Z": App.Rotation(App.Vector(0, 0, 1), 90),
    "quart de tour autour de X": App.Rotation(App.Vector(1, 0, 0), 90),
    "demi-tour autour de Y": App.Rotation(App.Vector(0, 1, 0), 180),
}


@pytest.fixture(params=sorted(TURNS))
def turned_caisson(request: pytest.FixtureRequest, document: Any) -> tuple[Caisson, Any]:
    """Caisson dont toutes les pièces sont tournées d'un même mouvement rigide."""
    caisson = build_caisson(document, shaped="T")
    motion = App.Placement(App.Vector(30.0, -40.0, 70.0), TURNS[request.param])
    for part in caisson.parts.values():
        part.Placement = motion.multiply(part.Placement)
    document.recompute()
    return caisson, motion


def test_meuble_tourne_la_tablette_allongee_deplace_la_joue_dans_son_axe(
    turned_caisson: tuple[Caisson, Any],
) -> None:
    caisson, motion = turned_caisson
    stretch(caisson, 10.0)
    outcome = api.repair_joints([caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    right = caisson.parts["D"].Placement
    expected = motion.multiply(
        App.Placement(App.Vector(350.0, 0, 200.0), App.Rotation(App.Vector(0, 1, 0), 90))
    )
    assert (right.Base - expected.Base).Length == pytest.approx(0.0, abs=1e-6)
    left = caisson.parts["G"].Placement.Base
    assert (left - motion.multVec(App.Vector(0, 0, 200.0))).Length == pytest.approx(0.0, abs=1e-6)
    for mark in "SF":
        assert caisson.parts[mark].Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(caisson.doc)


def test_meuble_tourne_dessin_allonge_vers_le_bas_compense_dans_le_repere_de_la_piece(
    turned_caisson: tuple[Caisson, Any],
) -> None:
    caisson, _motion = turned_caisson
    shelf = caisson.parts["T"]
    high = shelf.getGlobalPlacement().multVec(App.Vector(SPAN, 0, 0))
    redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, WIDTH)
    outcome = api.repair_joints([shelf], apply=True)
    assert outcome.applied and not outcome.conflicts
    end = shelf.getGlobalPlacement().multVec(App.Vector(shelf.Length.Value, 0, 0))
    assert (end - high).Length == pytest.approx(0.0, abs=1e-6)  # la face haute n'a pas bougé
    assert shelf.Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(caisson.doc)


# --- Autres axes, plusieurs pièces modifiées, amincissement, position par expression -----------


def test_u13_dessin_deplace_selon_y_toutes_les_pieces_suivent(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 0.0, 10.0, SPAN, WIDTH + 10.0)
    outcome = api.repair_joints([caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    for part in caisson.parts.values():
        assert part.Placement.Base.y == pytest.approx(10.0)
    for mark, size in (("S", SPAN), ("T", SPAN), ("F", SPAN), ("G", 200.0), ("D", 200.0)):
        assert caisson.parts[mark].Length.Value == pytest.approx(size)
    assert not invalid(document)


def test_piece_modifiee_dont_la_position_suit_une_expression_garde_son_coin_bas(
    document: Any,
) -> None:
    caisson = build_caisson(document, shaped="T")
    shelf = caisson.parts["T"]
    shelf.setExpression("Placement.Base.x", "20 mm")
    document.recompute()
    redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, WIDTH)
    plan = repair.plan_repair([shelf])
    assert plan.notes and not plan.conflicts
    assert not [a for a in plan.actions if a.kind.value == "compensate"]
    outcome = api.repair_joints([shelf], apply=True)
    assert outcome.applied and shelf.Placement.Base.x == pytest.approx(20.0)  # coin bas fixe
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(document)


@pytest.mark.parametrize("policy", [api.LoopPolicy.KEEP_OUTSIDE, api.LoopPolicy.KEEP_INSIDE])
def test_deux_joues_epaissies_ne_demandent_aucune_regle(document: Any, policy: Any) -> None:
    caisson = build_caisson(document, shaped="GD")
    for mark in "GD":
        caisson.parts[mark].ProfileThickness = 28.0
    document.recompute()
    both = [caisson.parts["G"], caisson.parts["D"]]
    plan = repair.plan_repair(both)  # chaque face intérieure est imposée : pas de boucle
    assert not plan.choice_required and not plan.conflicts
    outcome = api.repair_joints(both, policy=policy, apply=True)
    assert outcome.applied and not outcome.conflicts
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    for mark in "STF":
        assert caisson.x_range(mark) == (28.0, 340.0)
    assert not invalid(document)


@pytest.mark.parametrize(
    ("policy", "right", "length"),
    [(api.LoopPolicy.KEEP_OUTSIDE, 340.0, SPAN + 8.0), (api.LoopPolicy.KEEP_INSIDE, 332.0, SPAN)],
)
def test_u2_joue_amincie_les_deux_regles(
    document: Any, policy: Any, right: float, length: float
) -> None:
    caisson = build_caisson(document, shaped="G")
    caisson.parts["G"].ProfileThickness = 12.0
    document.recompute()
    outcome = api.repair_joints([caisson.parts["G"]], policy=policy, apply=True)
    assert outcome.applied and not outcome.conflicts
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(right)
    for mark in "STF":
        assert caisson.parts[mark].Placement.Base.x == pytest.approx(12.0)
        assert caisson.sizes(mark)[0] == pytest.approx(length)
    assert not invalid(document)


def test_dessin_qui_retrecit_des_deux_bouts(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 5.0, 0.0, SPAN - 5.0, WIDTH)
    outcome = api.repair_joints([caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert caisson.x_range("T") == (25.0, 335.0)
    assert caisson.parts["G"].Placement.Base.x == pytest.approx(5.0)
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(335.0)
    assert not invalid(document)
