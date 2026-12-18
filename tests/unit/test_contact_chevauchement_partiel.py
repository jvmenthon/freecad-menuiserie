# SPDX-License-Identifier: LGPL-2.1-or-later
"""Invitée qui chevauche l'hôte sur une partie seulement de sa section (jv 2026-12-10).

Seule la partie commune est retirée (ADR 0016 inchangé quand l'hôte couvre toute la section) ;
elle reste dans la tranche d'entrée et l'assemblage ne dépasse pas de la partie commune.
"""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Box, JointError, PlacedBlock
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._bridge import entry_of, trimmed
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from tests.unit.aides_assemblages import block, placed, rotation_y, stile

TENON = strategy_for(JointKind.MORTISE_TENON)


def _barre(width: float = 59.0, y: float = 0.0, thickness: float = 22.0) -> PlacedBlock:
    return placed((800.0, width, thickness), rotation_y(-90.0), (22.0, y, -78.18))


def _trim(host: PlacedBlock, guest: PlacedBlock) -> Box:
    trim = trimmed(host, guest).trim
    assert trim is not None
    return trim


def test_invitee_plus_large_que_l_hote_des_deux_cotes() -> None:
    """Barre étroite au milieu du bout d'une planche large : seule la bande commune est retirée."""
    planche = block((800.0, 200.0, 22.0))
    trim = _trim(_barre(y=70.0), planche)
    assert (trim.lo(1), trim.hi(1)) == pytest.approx((70.0, 129.0))
    assert trim.size(2) == pytest.approx(22.0)


def test_trim_dans_la_tranche_d_entree() -> None:
    planche = block((800.0, 200.0, 22.0))
    entry = entry_of(_barre(y=70.0), planche)
    assert entry is not None
    face, depth = entry
    trim = _trim(_barre(y=70.0), planche)
    assert trim.size(face.index) == pytest.approx(depth)
    assert trim.size(1) <= 200.0 and trim.size(2) <= 22.0


def test_chevauchement_partiel_en_epaisseur() -> None:
    """Barre de 10 mm d'épaisseur : la tranche retirée n'a que 10 mm de profondeur."""
    planche = block((800.0, 200.0, 22.0))
    barre = placed((800.0, 59.0, 10.0), rotation_y(-90.0), (22.0, 0.0, -78.18))
    trim = _trim(barre, planche)
    assert (trim.size(0), trim.size(1), trim.size(2)) == pytest.approx((10.0, 59.0, 22.0))


def test_hote_couvrant_toute_la_section_retire_toute_la_tranche() -> None:
    """ADR 0016 : barre plus large que la planche, la tranche entière est retirée."""
    planche = block((800.0, 100.0, 22.0))
    trim = _trim(_barre(width=300.0, y=-50.0), planche)
    assert (trim.size(1), trim.size(2)) == pytest.approx((100.0, 22.0))


@pytest.mark.parametrize("y", [0.0, 70.0, 141.0, -20.0])
def test_tenon_ne_depasse_pas_de_la_partie_commune(y: float) -> None:
    planche = block((800.0, 200.0, 22.0))
    barre = _barre(y=y)
    plan = TENON.plan(barre, planche, MortiseTenonParams())
    trim = plan.guest_trims[0]
    assert isinstance(trim, Box)
    for tenon in plan.guest_additions:
        assert isinstance(tenon, Box)
        assert trim.lo(1) - 1e-6 <= tenon.lo(1) and tenon.hi(1) <= trim.hi(1) + 1e-6
        assert trim.lo(2) - 1e-6 <= tenon.lo(2) and tenon.hi(2) <= trim.hi(2) + 1e-6


@pytest.mark.parametrize(
    ("kind", "params"),
    [
        (JointKind.MORTISE_TENON, MortiseTenonParams()),
        (JointKind.DOWELS, DowelParams()),
        (JointKind.TONGUE_GROOVE, TongueGrooveParams()),
    ],
)
def test_invitee_large_ne_leve_pas_d_erreur_inattendue(kind: JointKind, params: Any) -> None:
    """Le plan d'une invitée plus large que l'hôte est calculé ou refusé par un message, sans
    exception inattendue, et le trim reste dans l'invitée."""
    try:
        plan = strategy_for(kind).plan(_barre(y=70.0), block((800.0, 200.0, 22.0)), params)
    except JointError:
        return
    for trim in plan.guest_trims:
        assert isinstance(trim, Box)
        assert trim.hi(1) <= 200.0 + 1e-6 and trim.lo(1) >= -1e-6


def test_pieces_tournees_meme_partie_commune() -> None:
    """Planche tournée de 90 degrés : même bande commune que non tournée."""
    droite = _trim(_barre(y=70.0), block((800.0, 200.0, 22.0)))
    tournee = _trim(stile(), block((340.0, 60.0, 22.0), (60.0, 0.0, 0.0), 90.0))
    assert droite.size(1) == pytest.approx(59.0)
    assert tournee.size(1) == pytest.approx(60.0)
