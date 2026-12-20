# SPDX-License-Identifier: LGPL-2.1-or-later
"""Invitée plus large ou plus longue que l'hôte : mi-bois, onglet, aronde, faux tenons, biscuits
(audit des tests, lot 3). Seule la partie commune des deux pièces est usinée."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Box, PlacedBlock, Prism, Vec3
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.dovetail import DovetailParams
from freecad.menuiserie.core.joints.half_lap import HalfLapParams
from freecad.menuiserie.core.joints.miter import MiterParams
from freecad.menuiserie.core.joints.slots import SlotParams
from tests.unit.aides_assemblages import block, miter_corner, placed, rotation_y

HALF_LAP = strategy_for(JointKind.HALF_LAP)
MITER = strategy_for(JointKind.MITER)
DOVETAIL = strategy_for(JointKind.DOVETAIL)
LOOSE_TENON = strategy_for(JointKind.LOOSE_TENON)
BISCUIT = strategy_for(JointKind.BISCUIT)
SIZE = (400.0, 150.0, 18.0)


def x_extent(solid: object) -> tuple[float, float]:
    """Étendue en x d'un prisme (sommets seulement : les mortaises sont extrudées en x)."""
    assert isinstance(solid, Prism)
    values = [point.x for point in solid.points]
    return min(values), max(values)


def test_mi_bois_invitee_plus_large_que_l_hote() -> None:
    """Croix : montant de 60 mm, traverse de 100 mm de large qui le croise en x = 200..300."""
    host = block((600.0, 60.0, 22.0))
    guest = block((280.0, 100.0, 22.0), (300.0, -20.0, 0.0), 90.0)
    plan = HALF_LAP.plan(host, guest, HalfLapParams())
    (host_cut,), (guest_cut,) = plan.host_cuts, plan.guest_cuts
    assert host_cut == Box(Vec3(200, 0, 11), Vec3(300, 60, 22))  # toute la largeur de la traverse
    assert guest_cut == Box(Vec3(20, 0, 0), Vec3(80, 100, 11))  # toute la largeur du montant
    assert not plan.host_additions and not plan.guest_additions


def test_onglet_de_largeurs_differentes_coupe_selon_la_diagonale() -> None:
    host, guest = miter_corner(host_width=40.0, guest_width=100.0)
    values = MITER.resolve(host, guest, MiterParams())
    # La diagonale du parallélogramme commun (40 x 100) donne atan(100 / 40) à l'hôte.
    assert values.host_angle == pytest.approx(math.degrees(math.atan2(100.0, 40.0)), abs=0.05)
    assert values.guest_angle == pytest.approx(math.degrees(math.atan2(40.0, 100.0)), abs=0.05)
    assert values.host_angle + values.guest_angle == pytest.approx(90.0, abs=0.1)
    plan = MITER.plan(host, guest, MiterParams())
    assert len(plan.host_cuts) == len(plan.guest_cuts) == 1
    assert not plan.host_additions and not plan.guest_additions


def test_aronde_d_une_invitee_plus_large_que_l_hote_garde_les_queues_de_la_largeur_de_l_hote() -> (
    None
):
    """Planche debout de 250 mm sur une planche à plat de 150 mm : les trois queues sont celles
    du cas de même largeur, toutes dans les 150 mm de l'hôte."""
    host = block(SIZE)
    equal = placed(SIZE, rotation_y(-90.0), (18.0, 0.0, 18.0))
    wide = placed((400.0, 250.0, 18.0), rotation_y(-90.0), (18.0, -50.0, 18.0))
    expected = DOVETAIL.resolve(host, equal, DovetailParams())
    values = DOVETAIL.resolve(host, wide, DovetailParams())
    assert values.tails == expected.tails == ((6.0, 48.0), (54.0, 96.0), (102.0, 144.0))
    assert values.tail_count == 3
    plan = DOVETAIL.plan(host, wide, DovetailParams())
    assert len(plan.host_cuts) == 3
    for cut in plan.host_cuts:
        assert isinstance(cut, Prism)
        ys = [point.y for point in cut.points]
        assert min(ys) >= 0.0 and max(ys) <= 150.0


def short_host_and_long_guest() -> tuple[PlacedBlock, PlacedBlock]:
    """Hôte de 200 mm, invitée de 300 mm posée chant contre chant et débordant de 50 mm de
    chaque côté : le contact commun fait 200 mm."""
    return block((200.0, 60.0, 22.0)), block((300.0, 60.0, 22.0), (-50.0, 60.0, 0.0))


@pytest.mark.parametrize(
    ("strategy", "size", "count"),
    [(LOOSE_TENON, "6x40", 2), (BISCUIT, "20", 2)],
    ids=["faux-tenons", "biscuits"],
)
def test_mortaises_plates_sur_la_partie_commune_seulement(
    strategy: object, size: str, count: int
) -> None:
    host, guest = short_host_and_long_guest()
    values = strategy.resolve(host, guest, SlotParams())  # type: ignore[attr-defined]
    assert (values.size, values.count, values.positions) == (size, count, (50.0, 150.0))
    plan = strategy.plan(host, guest, SlotParams())  # type: ignore[attr-defined]
    centers = [sum(x_extent(cut)) / 2 for cut in plan.host_cuts]
    assert centers == pytest.approx([50.0, 150.0])  # repère de l'hôte, depuis le bout de l'hôte
    guest_centers = [sum(x_extent(cut)) / 2 for cut in plan.guest_cuts]
    assert guest_centers == pytest.approx([100.0, 200.0])  # 50 mm de débordement en plus
