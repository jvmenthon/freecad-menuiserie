# SPDX-License-Identifier: LGPL-2.1-or-later
"""Choisir les corrections à appliquer (jv, 2026-12-02, maquette B : une case par action) : une
action laissée de côté n'est pas écrite, les autres le sont, et ce qu'elle devait réparer reste
défait parmi les conflits. Caisson de référence de ``aides_reparation`` (tablette T allongée de
10 mm à droite : la joue D se déplace, le dessus S et le fond F s'allongent)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.integration.aides_reparation import SPAN, build_caisson
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
skip = importlib.import_module("freecad.menuiserie.features.joint_repair_skip")


def stretched(document: Any) -> Any:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, 120.0)
    return caisson


def key_of(outcome: Any, part: Any, kind: str) -> Any:
    found = [a for a in outcome.actions if a.part == part.Name and a.kind.value == kind]
    assert len(found) == 1
    return api.action_key(found[0])


def test_sans_action_laissee_le_plan_est_le_meme(document: Any) -> None:
    caisson = stretched(document)
    plan = repair.plan_repair([caisson.parts["T"]])
    assert skip.without_actions(plan, ()) is plan


def test_allongement_laisse_de_cote(document: Any) -> None:
    caisson = stretched(document)
    proposed = api.repair_joints([caisson.parts["T"]])
    resize_top = key_of(proposed, caisson.parts["S"], "resize")
    outcome = api.repair_joints([caisson.parts["T"]], apply=True, skipped={resize_top})
    assert outcome.applied
    assert {api.action_key(a) for a in outcome.actions} == {
        api.action_key(a) for a in proposed.actions
    }  # toutes les actions proposées restent listées
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert caisson.sizes("F")[0] == pytest.approx(SPAN + 10.0)
    assert caisson.sizes("S")[0] == pytest.approx(SPAN)  # non écrit
    broken = [c for c in outcome.conflicts if caisson.parts["S"].Name in c.parts]
    assert broken  # l'assemblage dessus / joue droite reste défait


def test_deplacement_laisse_de_cote(document: Any) -> None:
    caisson = stretched(document)
    proposed = api.repair_joints([caisson.parts["T"]])
    move_side = key_of(proposed, caisson.parts["D"], "move")
    api.repair_joints([caisson.parts["T"]], apply=True, skipped={move_side})
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)  # non déplacée
    assert caisson.sizes("S")[0] == pytest.approx(SPAN + 10.0)


def test_toutes_les_actions_laissees(document: Any) -> None:
    caisson = stretched(document)
    proposed = api.repair_joints([caisson.parts["T"]])
    keys = {api.action_key(a) for a in proposed.actions}
    outcome = api.repair_joints([caisson.parts["T"]], apply=True, skipped=keys)
    assert outcome.applied
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    for mark in "SF":
        assert caisson.sizes(mark)[0] == pytest.approx(SPAN)
    # dessin accepté (comme « Laisser en l'état ») : rien n'est reproposé
    assert not api.repair_joints([caisson.parts["T"]]).actions


def test_compensation_laissee_de_cote(document: Any) -> None:
    """Dessin allongé vers la gauche (cas U4) : sans la compensation, la tablette garde sa
    place (elle dépasse à droite) ; les autres actions sont écrites."""
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, 120.0)
    proposed = api.repair_joints([caisson.parts["T"]])
    compensate = key_of(proposed, caisson.parts["T"], "compensate")
    api.repair_joints([caisson.parts["T"]], apply=True, skipped={compensate})
    assert caisson.parts["T"].Placement.Base.x == pytest.approx(20.0)  # non compensée
    assert caisson.parts["G"].Placement.Base.x == pytest.approx(-10.0)  # la joue gauche suit


MOVE = ("move", "D", 0)
RESIZE = ("resize", "S", 0)


@pytest.mark.parametrize(
    "skipped",
    ["move", [("move", "D")], [("move", "D", "0")], [("move", 1, 0)], [("move", "D", True)]],
)
def test_cles_mal_formees_refusees_avant_ecriture(document: Any, skipped: Any) -> None:
    caisson = stretched(document)
    with pytest.raises(TypeError):
        api.repair_joints([caisson.parts["T"]], apply=True, skipped=skipped)
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)  # rien d'écrit
    assert skip.checked_keys([MOVE, RESIZE]) == {MOVE, RESIZE}


def test_case_decochee_puis_recochee() -> None:
    assert skip.toggled_skips(set(), [(MOVE, False), (RESIZE, True)]) == {MOVE}
    assert skip.toggled_skips({MOVE}, [(MOVE, True), (RESIZE, True)]) == set()


def test_cle_partagee_suit_la_ligne_cliquee() -> None:
    # deux lignes de même clé : celle qui a changé d'état l'emporte, dans les deux sens
    assert skip.toggled_skips(set(), [(MOVE, True), (MOVE, False)]) == {MOVE}
    assert skip.toggled_skips(set(), [(MOVE, False), (MOVE, True)]) == {MOVE}
    assert skip.toggled_skips({MOVE}, [(MOVE, False), (MOVE, True)]) == set()
    assert skip.toggled_skips({MOVE}, [(MOVE, True), (MOVE, False)]) == set()
