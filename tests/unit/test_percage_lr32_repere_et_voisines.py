# SPDX-License-Identifier: LGPL-2.1-or-later
"""Perçage LR32 : repère quelconque, voisine supprimée ou déplacée (audit des tests, lot 4)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from freecad.menuiserie.core.geometry import Cylinder, JointError, PlacedBlock, RigidTransform
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._shelf_layout import NOT_UPRIGHT
from freecad.menuiserie.core.joints.shelf_pins import Neighbor, ShelfPinsParams
from tests.unit.aides_assemblages import matrix, rotation_z
from tests.unit.aides_biais import rotation_x
from tests.unit.test_percage_lr32 import cabinet, cylinders, panel, side

SHELF_PINS = strategy_for(JointKind.SHELF_PINS)


def framed(item: PlacedBlock, frame: RigidTransform) -> PlacedBlock:
    """``item`` posée dans le repère ``frame`` (comme un montage dans le document)."""
    return PlacedBlock(item.dimensions, frame.compose(item.placement))


def in_frame(frame: RigidTransform, neighbors: tuple[Neighbor, ...]) -> tuple[Neighbor, ...]:
    return tuple(Neighbor(framed(n.block, frame), n.fixed) for n in neighbors)


def holes_of(wall: PlacedBlock, params: ShelfPinsParams) -> list[tuple[float, ...]]:
    plan = SHELF_PINS.plan(wall, wall, params)
    return sorted(
        (h.base.x, h.base.y, h.base.z, h.radius, h.height) for h in cylinders(plan.host_cuts)
    )


def pins_of(wall: PlacedBlock, params: ShelfPinsParams) -> list[Cylinder]:
    return cylinders(SHELF_PINS.plan(wall, wall, params).inserts)


def flat(rows: Sequence[tuple[float, ...]]) -> list[float]:
    """Valeurs de ``rows`` à plat : ``pytest.approx`` ne compare pas des listes de n-uplets."""
    return [value for row in rows for value in row]


FRAME = RigidTransform.from_matrix(matrix(rotation_z(37.0), (120.0, -75.0, 40.0)))


def test_repere_quelconque_donne_le_meme_percage_et_les_memes_taquets() -> None:
    """Côté et voisines déplacés et tournés de 37° autour de la verticale : mêmes trous et mêmes
    taquets dans le repère du côté (rien ne dépend de l'identité du repère)."""
    shelves = cabinet(360.0, 500.0)
    reference = ShelfPinsParams(neighbors=shelves)
    moved = ShelfPinsParams(neighbors=in_frame(FRAME, shelves))
    wall = framed(side(), FRAME)
    assert flat(holes_of(wall, moved)) == pytest.approx(flat(holes_of(side(), reference)))
    assert len(holes_of(wall, moved)) == 36
    values = SHELF_PINS.resolve(wall, wall, moved)
    assert (values.pin_rows, values.count) == (
        SHELF_PINS.resolve(side(), side(), reference).pin_rows,
        4,
    )
    pins = [(p.base.x, p.base.y) for p in pins_of(wall, moved)]
    assert flat(pins) == pytest.approx(
        flat([(p.base.x, p.base.y) for p in pins_of(side(), reference)])
    )


def test_repere_incline_refuse_le_cote() -> None:
    wall = framed(side(), RigidTransform.from_matrix(matrix(rotation_x(30.0), (0.0, 0.0, 0.0))))
    with pytest.raises(JointError, match=r"Le perçage se pose sur un côté debout") as error:
        SHELF_PINS.plan(wall, wall, ShelfPinsParams())
    assert error.value.template == NOT_UPRIGHT


def test_voisine_supprimee_retire_ses_taquets() -> None:
    wall = side()
    both = SHELF_PINS.resolve(wall, wall, ShelfPinsParams(neighbors=cabinet(360.0, 500.0)))
    one = SHELF_PINS.resolve(wall, wall, ShelfPinsParams(neighbors=cabinet(500.0)))
    assert (both.pin_rows, both.count) == ((8, 12), 4)
    assert (one.pin_rows, one.count) == ((12,), 2)
    assert one.rows == both.rows == 18  # la zone percée ne change pas


def test_voisine_assemblee_supprimee_agrandit_la_zone_percee() -> None:
    wall = side()
    bounded = SHELF_PINS.resolve(wall, wall, ShelfPinsParams(neighbors=cabinet()))
    no_bottom = SHELF_PINS.resolve(wall, wall, ShelfPinsParams(neighbors=(panel(-19.0),)))
    assert (bounded.rows, bounded.heights[0]) == (18, 83.0)
    assert (no_bottom.rows, no_bottom.heights[0]) == (18, 64.0)  # sans fond : 64 mm du bas du côté
    assert no_bottom.hole_count == 36  # même nombre de rangs, plus bas de 19 mm


@pytest.mark.parametrize(("height", "row"), [(360.0, 8), (424.0, 10), (500.0, 12)])
def test_voisine_deplacee_deplace_son_taquet(height: float, row: int) -> None:
    """Le taquet est au rang le plus haut sous le dessous de la tablette : 83 + 32 x rang."""
    wall = side()
    params = ShelfPinsParams(neighbors=cabinet(height))
    values = SHELF_PINS.resolve(wall, wall, params)
    assert values.pin_rows == (row,)
    assert {round(720.0 - p.base.x, 6) for p in pins_of(wall, params)} == {83.0 + 32 * row}
