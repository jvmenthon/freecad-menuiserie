# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages (ADR 0074) pour les types autres que le tenon-mortaise : une pièce en
bois tirée d'une esquisse (l'hôte) grandit de 10 mm dans son dessin, la partenaire suit et les
pièces usinées gardent leurs usinages. Dans un vrai document, repère du monde."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_casse, objet_invalide, raison_casse
from tests.integration.aides_reparation import sketch_piece
from tests.integration.cadre import placement
from tests.integration.test_assemblages_suivi import HALF_LAP_CONTACT, MITER_CONTACT
from tests.integration.test_reference_encombrement import redraw
from tests.integration.types_assemblages import (
    BISCUIT,
    DOVETAIL,
    DOWELS,
    HALF_LAP,
    LOOSE_TENON,
    MITER,
    RABBET,
    TONGUE_GROOVE,
    Scenario,
    assemble,
    wood,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")

GROWTH = 10.0
# Types dont la partenaire est posée contre la face (ou le chant) de l'hôte : elle suit.
FOLLOWERS = [
    TONGUE_GROOVE,
    RABBET,
    DOWELS,
    LOOSE_TENON,
    BISCUIT,
    HALF_LAP_CONTACT,
    MITER_CONTACT,
]
# Croix à mi-bois, onglet dessiné hors tout et queue d'aronde : le contact ne bouge pas.
CROSSED = [HALF_LAP, MITER]


def pose(where: Any) -> Any:
    return where if isinstance(where, App.Placement) else placement(*where)


def build_shaped_host(document: Any, scenario: Scenario) -> tuple[Any, Any, Any, Any]:
    """Esquisse, hôte en pièce de bois tirée d'une esquisse, invitée de chêne et assemblage."""
    sketch, host = sketch_piece(document, "H", scenario.host[0], pose(scenario.host[1]))
    assert scenario.guest is not None  # montage à deux pièces (rétrécit le type pour mypy)
    guest = wood(document, "I", *scenario.guest)
    document.recompute()
    montage = assemble(scenario, host, guest)
    document.recompute()
    return sketch, host, guest, montage


def grow_width(sketch: Any, scenario: Scenario) -> None:
    length, width, _ = scenario.host[0]
    redraw(sketch, 0.0, 0.0, length, width + GROWTH)


def invalid(document: Any) -> list[str]:
    return [obj.Name for obj in document.Objects if objet_invalide(obj)]


def guest_y(scenario: Scenario) -> float:
    where = scenario.guest[1]  # type: ignore[index]
    return float(where.Base.y if isinstance(where, App.Placement) else where[1])


@pytest.mark.parametrize("scenario", FOLLOWERS, ids=lambda s: s.name)
def test_la_partenaire_suit_l_hote_qui_grandit(document: Any, scenario: Scenario) -> None:
    sketch, host, guest, montage = build_shaped_host(document, scenario)
    grow_width(sketch, scenario)
    plan = repair.plan_repair([host])
    assert [(a.kind.value, a.axis, a.amount) for a in plan.actions] == [
        ("move", 1, pytest.approx(GROWTH))
    ]
    assert not plan.conflicts and not plan.choice_required
    assert guest.Placement.Base.y == pytest.approx(guest_y(scenario))  # le plan n'écrit rien
    outcome = api.repair_joints([host], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert guest.Placement.Base.y == pytest.approx(guest_y(scenario) + GROWTH)
    assert host.Width.Value == pytest.approx(scenario.host[0][1] + GROWTH)
    assert not objet_casse(montage.joint), raison_casse(montage.joint)
    assert invalid(document) == []
    assert not api.repair_joints([host]).actions  # référence acceptée : plus rien à réparer


# Mi-bois et onglet en contact : l'invitée est prolongée de toute la largeur de l'hôte (ADR 0014),
# donc l'entaille suit l'hôte élargi : 60 x 70 au lieu de 60 x 60.
WIDER = 60.0 + GROWTH
AFTER_GROWTH = {
    HALF_LAP_CONTACT.name: (
        600 * WIDER * 22 - 60 * WIDER * 11,
        280 * 60 * 22 + 60 * WIDER * 11,
    ),
    MITER_CONTACT.name: (
        500 * WIDER * 20 - 60 * WIDER * 20 / 2,
        440 * 60 * 20 + WIDER * 60 * 20 - 60 * WIDER * 20 / 2,
    ),
}


@pytest.mark.parametrize("scenario", FOLLOWERS, ids=lambda s: s.name)
def test_volumes_apres_reparation(document: Any, scenario: Scenario) -> None:
    """L'hôte plus large garde le même usinage (son volume croît de la bande ajoutée) et
    l'invitée déplacée garde le sien ; l'entaille du mi-bois et de l'onglet suit la largeur."""
    sketch, host, _guest, montage = build_shaped_host(document, scenario)
    grow_width(sketch, scenario)
    api.repair_joints([host], apply=True)
    document.recompute()
    length, _, thickness = scenario.host[0]
    default = (scenario.host_volume + length * GROWTH * thickness, scenario.guest_volume)
    assert montage.volumes() == pytest.approx(AFTER_GROWTH.get(scenario.name, default))


@pytest.mark.parametrize("scenario", [TONGUE_GROOVE, RABBET], ids=lambda s: s.name)
def test_la_partenaire_s_allonge_avec_l_hote(document: Any, scenario: Scenario) -> None:
    """Hôte allongé de 10 mm dans son dessin : la planche qui le prolonge s'allonge aussi."""
    sketch, host, guest, montage = build_shaped_host(document, scenario)
    length, width, _ = scenario.host[0]
    redraw(sketch, 0.0, 0.0, length + GROWTH, width)
    plan = repair.plan_repair([host])
    assert [(a.kind.value, a.axis, a.amount) for a in plan.actions] == [
        ("resize", 0, pytest.approx(GROWTH))
    ]
    assert api.repair_joints([host], apply=True).applied
    assert guest.Length.Value == pytest.approx(scenario.guest[0][0] + GROWTH)  # type: ignore[index]
    assert not objet_casse(montage.joint), raison_casse(montage.joint)
    assert invalid(document) == []


def test_queue_d_aronde_la_partenaire_s_elargit(document: Any) -> None:
    """L'hôte plus large de 10 mm : l'invitée debout sur son bout s'élargit de 10 mm."""
    sketch, host, guest, montage = build_shaped_host(document, DOVETAIL)
    grow_width(sketch, DOVETAIL)
    plan = repair.plan_repair([host])
    assert [(a.kind.value, a.axis, a.amount) for a in plan.actions] == [
        ("resize", 1, pytest.approx(GROWTH))
    ]
    assert api.repair_joints([host], apply=True).applied
    assert guest.Shape.BoundBox.YLength == pytest.approx(150.0 + GROWTH)
    assert not objet_casse(montage.joint), raison_casse(montage.joint)
    assert invalid(document) == []
    assert not api.repair_joints([host]).actions


@pytest.mark.parametrize("scenario", CROSSED, ids=lambda s: s.name)
def test_pieces_qui_se_chevauchent_rien_a_reparer(document: Any, scenario: Scenario) -> None:
    """Mi-bois en croix et onglet dessiné hors tout : le contact est un recouvrement, pas une
    face à suivre ; la réparation ne propose rien et rien ne bouge."""
    sketch, host, guest, montage = build_shaped_host(document, scenario)
    before = guest.Placement.Base.y
    grow_width(sketch, scenario)
    document.recompute()
    assert not repair.plan_repair([host]).actions
    outcome = api.repair_joints([host], apply=True)
    assert not outcome.actions
    assert guest.Placement.Base.y == pytest.approx(before)
    assert not objet_casse(montage.joint), raison_casse(montage.joint)
    assert invalid(document) == []


def test_reparation_annulee_d_un_coup(document: Any) -> None:
    document.UndoMode = 1
    scenario = TONGUE_GROOVE
    sketch, host, guest, _montage = build_shaped_host(document, scenario)
    grow_width(sketch, scenario)
    api.repair_joints([host], apply=True)
    document.undo()
    document.recompute()
    assert guest.Placement.Base.y == pytest.approx(guest_y(scenario))
    document.redo()
    document.recompute()
    assert guest.Placement.Base.y == pytest.approx(guest_y(scenario) + GROWTH)
