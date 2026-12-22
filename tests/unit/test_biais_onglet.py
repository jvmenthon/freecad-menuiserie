# SPDX-License-Identifier: LGPL-2.1-or-later
"""Onglet entre pièces en biais (ADR 0034, lot S-b, critères M1 à M3)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import JointError
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._miter_oblique import MITER_COMPOUND, MITER_TOO_OBLIQUE
from freecad.menuiserie.core.joints.miter import MiterParams
from tests.unit.aides_assemblages import placed, rotation_z
from tests.unit.aides_biais import miter_frame as _frame
from tests.unit.aides_biais import product, rotation_x

MITER = strategy_for(JointKind.MITER)


@pytest.mark.parametrize(
    ("degrees", "expected"),
    [(60.0, 60.0), (45.0, 67.5), (89.0, 45.5), (120.0, 30.0), (135.0, 22.5)],
)
def test_onglet_de_deux_largeurs_egales_coupe_a_la_bissectrice(
    degrees: float, expected: float
) -> None:
    host, guest = _frame(degrees)
    values = MITER.resolve(host, guest, MiterParams())
    assert values.host_angle == pytest.approx(expected, abs=0.01)
    assert values.guest_angle == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("degrees", [60.0, 120.0])
def test_onglet_en_biais_les_deux_pieces_perdent_le_meme_plan(degrees: float) -> None:
    host, guest = _frame(degrees)
    plan = MITER.plan(host, guest, MiterParams())
    host_cut, guest_cut = plan.host_cuts[0], plan.guest_cuts[0]
    assert host_cut.volume() > 0 and guest_cut.volume() > 0  # type: ignore[union-attr]
    # Largeurs égales : le losange commun est partagé en deux triangles égaux.
    assert host_cut.volume() == pytest.approx(guest_cut.volume(), rel=1e-3)  # type: ignore[union-attr]
    assert not plan.guest_additions and not plan.host_additions


def test_onglet_en_biais_refuse_une_rotation_hors_de_l_arete() -> None:
    host = placed((400.0, 40.0, 20.0), rotation_z(0.0), (0.0, 0.0, 0.0))
    guest = placed(
        (400.0, 40.0, 20.0), product(rotation_z(30.0), rotation_x(20.0)), (0.0, 0.0, 0.0)
    )
    with pytest.raises(JointError) as error:
        MITER.plan(host, guest, MiterParams())
    assert error.value.template == MITER_COMPOUND


def test_onglet_en_biais_refuse_un_angle_trop_ferme() -> None:
    host, guest = _frame(10.0)
    with pytest.raises(JointError) as error:
        MITER.plan(host, guest, MiterParams())
    assert error.value.template == MITER_TOO_OBLIQUE
    assert error.value.params == {"angle": "80.0", "maximum": "70"}


@pytest.mark.parametrize(
    ("guest_length", "start"),
    [(200.0, 0.0), (300.0, 0.0), (500.0, 0.0), (200.0, 50.0), (300.0, 50.0), (400.0, 100.0)],
)
def test_onglet_en_biais_longueurs_et_departs_differents(guest_length: float, start: float) -> None:
    """Le plan d'onglet reste la bissectrice quand les pièces n'ont pas la même longueur ni le même
    dépassement du coin."""
    angle = math.radians(60.0)
    along = (math.cos(angle), math.sin(angle))
    across = (-math.sin(angle), math.cos(angle))
    base = (-start * along[0] - 40.0 * across[0], -start * along[1] - 40.0 * across[1], 0.0)
    host = placed((500.0, 40.0, 20.0), rotation_z(0.0), (-100.0, 0.0, 0.0))
    guest = placed((guest_length, 40.0, 20.0), rotation_z(60.0), base)
    values = MITER.resolve(host, guest, MiterParams())
    assert values.host_angle == pytest.approx(60.0, abs=0.01)
    assert values.guest_angle == pytest.approx(60.0, abs=0.01)


def test_onglet_en_biais_une_piece_courte_est_une_piece_normale() -> None:
    """Invitée plus courte que large : sa longueur reste son axe X local (angle exact)."""
    host, guest = _frame(60.0)
    short = placed((39.0, 40.0, 20.0), rotation_z(60.0), (0.0, 0.0, 0.0))
    values = MITER.resolve(host, short, MiterParams())
    assert values.host_angle > 0 and values.guest_angle > 0
    del guest
