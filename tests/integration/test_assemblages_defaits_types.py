# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblage défait par un déplacement, sur les treize types du registre (ADR 0026 et 0077).

Une pièce déplacée trop loin (ou, pour les pieds et le perçage LR32 qui n'ont qu'une pièce,
penchée) défait l'assemblage : la raison est dans ``Undone``, ni erreur FreeCAD ni trace, les
pièces rapportées sont retirées, les pièces usinées gardent leur forme. Remise en place,
l'assemblage se refait et les volumes attendus reviennent.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.etat_objets import objet_casse, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import MONTAGES, Montage, Scenario, build

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

FAR = App.Placement(App.Vector(5000, 0, 0), App.Rotation())
# Pièce seule : on ne peut pas l'éloigner d'elle-même (hôte et invitée sont la même pièce, elles
# bougent ensemble) ; on la penche de 30 degrés, ce qui défait les types qui exigent une pièce
# aux axes du monde (pieds : couchée ; perçage LR32 : debout).
TILT = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 30))
# Fragment de la raison attendue pour chaque type.
REASONS: dict[JointKind, str] = {
    JointKind.MORTISE_TENON: "ne se touchent pas",
    JointKind.TONGUE_GROOVE: "ne se touchent pas",
    JointKind.RABBET: "ne se chevauchent pas",
    JointKind.DOWELS: "ne se touchent pas",
    JointKind.HALF_LAP: "Mi-bois",
    JointKind.DOVETAIL: "ne se touchent pas",
    JointKind.MITER: "Onglet",
    JointKind.LOOSE_TENON: "ne se touchent pas",
    JointKind.BISCUIT: "ne se touchent pas",
    JointKind.FOOT: "panneau couché",
    JointKind.SHELF_PINS: "côté debout",
    JointKind.DRAWER_SLIDE: "ne se font pas face",
    JointKind.GLUE: "ne se touchent pas",
}


def test_une_raison_attendue_par_type() -> None:
    assert set(REASONS) == set(MONTAGES)


def undo_by_moving(montage: Montage) -> Any:
    """Déplace (ou penche) la pièce invitée ; renvoie son placement de départ."""
    piece = montage.guest
    start = App.Placement(piece.Placement)
    piece.Placement = (TILT if montage.scenario.single else FAR).multiply(start)
    piece.Document.recompute()
    return start


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=lambda s: s.name)
def test_assemblage_defait_puis_refait(document: Any, scenario: Scenario) -> None:
    montage = build(document, scenario)
    joint = montage.joint
    before = montage.volumes()
    start = undo_by_moving(montage)
    assert raison_casse(joint) != ""
    assert REASONS[scenario.kind] in raison_casse(joint), raison_casse(joint)
    assert joint.Undone == raison_casse(joint)
    assert joint.isValid()  # ADR 0077 : défait n'est pas une erreur FreeCAD
    assert "Invalid" not in joint.State
    assert joint.Shape.isNull() or not joint.Shape.Solids  # pièces rapportées retirées
    assert montage.volumes() == pytest.approx(before)  # les pièces usinées gardent leur forme
    assert stale_or_invalid(document) == [joint.Name]  # seul l'assemblage est signalé
    montage.guest.Placement = start
    document.recompute()
    assert not objet_casse(joint) and joint.Undone == ""
    montage.assert_expected()
    assert stale_or_invalid(document) == []
