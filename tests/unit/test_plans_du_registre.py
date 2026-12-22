# SPDX-License-Identifier: LGPL-2.1-or-later
"""Plan d'usinage de chacun des treize types du registre sur son montage de référence : nombre de
solides de chaque groupe et volumes exacts (ceux des montages d'intégration, J3 et J4)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Box, Cylinder, PlacedBlock, Prism
from freecad.menuiserie.core.joints import JointKind, JointPlan, strategy_for
from freecad.menuiserie.core.joints.dovetail import DovetailParams
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.feet import FootParams
from freecad.menuiserie.core.joints.glue import GlueParams
from freecad.menuiserie.core.joints.half_lap import HalfLapParams
from freecad.menuiserie.core.joints.miter import MiterParams
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.rabbet import RabbetParams
from freecad.menuiserie.core.joints.shelf_pins import Neighbor, ShelfPinsParams
from freecad.menuiserie.core.joints.slides import SlideParams
from freecad.menuiserie.core.joints.slots import (
    SlotParams,
    half_stadium,
    rounded_rectangle,
)
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from freecad.menuiserie.core.vectors import cross
from tests.unit.aides_assemblages import (
    block,
    board,
    dovetail_corner,
    miter_corner,
    placed,
    rail,
    rotation_y,
    stile,
)
from tests.unit.test_assemblages import side_and_back

GROUPS = ("host_cuts", "host_additions", "guest_cuts", "guest_additions", "guest_trims", "inserts")
Pair = tuple[PlacedBlock, PlacedBlock]


def solid_volume(solid: object) -> float:
    """Volume d'un solide de plan : boîte, cylindre ou prisme (aire du polygone x extrusion)."""
    if isinstance(solid, Box):
        return solid.size(0) * solid.size(1) * solid.size(2)
    if isinstance(solid, Cylinder):
        return math.pi * solid.radius**2 * solid.height
    assert isinstance(solid, Prism)
    points = solid.points
    area = [cross(a, b) for a, b in zip(points, (*points[1:], points[0]), strict=True)]
    total = sum(
        v.x * solid.extrusion.x + v.y * solid.extrusion.y + v.z * solid.extrusion.z for v in area
    )
    return abs(total) / 2


def polygon_area(points: tuple[tuple[float, float], ...]) -> float:
    pairs = zip(points, (*points[1:], points[0]), strict=True)
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs)) / 2


@dataclass(frozen=True)
class Expected:
    """Nombre de solides de chaque groupe (dans l'ordre de ``GROUPS``) et volume total des
    groupes dont il est connu exactement (les enlèvements qui débordent de la pièce portent une
    surépaisseur de coupe : leur volume n'est pas celui de la matière retirée)."""

    counts: tuple[int, int, int, int, int, int]
    volumes: dict[str, float] = field(default_factory=dict)


DOVETAIL_TAIL = (42 - 18 * math.tan(math.radians(10))) * 18 * 18  # une queue de 42 mm côté pointe
TENON_HOLE = polygon_area(rounded_rectangle(20, 6, 3))  # section d'une mortaise de faux tenon
BISCUIT_SLOT = polygon_area(half_stadium(56, 12.5))


def lr32_side() -> Pair:
    """Côté de caisson debout (720 de haut) : l'hôte et l'invitée sont la même pièce."""
    wall = placed((720.0, 500.0, 19.0), rotation_y(90.0), (0.0, 0.0, 0.0))
    return wall, wall


def lr32_params() -> ShelfPinsParams:
    """Fond et dessus assemblés au côté : 18 rangs de 2 trous."""
    bottom = Neighbor(block((600.0, 500.0, 19.0), (19.0, 0.0, -720.0)), True)
    top = Neighbor(block((600.0, 500.0, 19.0), (19.0, 0.0, -19.0)), True)
    return ShelfPinsParams(neighbors=(bottom, top))


def panel_pair() -> Pair:
    panel = block((600.0, 500.0, 19.0))
    return panel, panel


def slide_sides() -> Pair:
    return block((500.0, 300.0, 19.0)), block((450.0, 150.0, 16.0), (0.0, 50.0, 31.7))


def boards() -> Pair:
    """Deux lames de 300 x 100 x 22, chant contre chant."""
    size = (300.0, 100.0, 22.0)
    return block(size), block(size, (0.0, 100.0, 0.0))


HOLE = math.pi * 5**2
CASES: list[tuple[JointKind, Callable[[], Pair], Any, Expected]] = [
    (
        JointKind.MORTISE_TENON,
        lambda: (stile(), rail()),
        MortiseTenonParams(),
        Expected((1, 0, 0, 1, 0, 0), {"host_cuts": 42 * 40 * 7, "guest_additions": 40 * 40 * 7}),
    ),
    (
        JointKind.TONGUE_GROOVE,
        lambda: (board(), board(100.0)),
        TongueGrooveParams(),
        Expected(
            (1, 0, 0, 1, 0, 0), {"host_cuts": 1000 * 11 * 7, "guest_additions": 1000 * 10 * 7}
        ),
    ),
    (
        JointKind.RABBET,
        side_and_back,
        RabbetParams(),
        Expected((1, 0, 0, 0, 0, 0), {"host_cuts": 600 * 10 * 6}),
    ),
    (
        JointKind.DOWELS,
        lambda: (stile(), rail()),
        DowelParams(),
        Expected(
            (2, 0, 2, 0, 0, 2),
            {"host_cuts": 2 * HOLE * 21, "guest_cuts": 2 * HOLE * 21, "inserts": 2 * HOLE * 40},
        ),
    ),
    (
        JointKind.HALF_LAP,
        lambda: (stile(), block((600.0, 60.0, 22.0), (330.0, -270.0, 0.0), 90.0)),
        HalfLapParams(),
        Expected((1, 0, 1, 0, 0, 0), {"host_cuts": 60 * 60 * 11, "guest_cuts": 60 * 60 * 11}),
    ),
    (
        JointKind.DOVETAIL,
        dovetail_corner,
        DovetailParams(),
        Expected((3, 0, 0, 3, 0, 0), {"guest_additions": 3 * DOVETAIL_TAIL}),
    ),
    (
        JointKind.MITER,
        miter_corner,
        MiterParams(),
        Expected((1, 0, 1, 0, 0, 0)),
    ),
    (
        JointKind.LOOSE_TENON,
        boards,
        SlotParams(),
        Expected(
            (3, 0, 3, 0, 0, 3),
            {
                "host_cuts": 3 * TENON_HOLE * 21,
                "guest_cuts": 3 * TENON_HOLE * 21,
                "inserts": 3 * TENON_HOLE * 40,
            },
        ),
    ),
    (
        JointKind.BISCUIT,
        boards,
        SlotParams(),
        Expected(
            (3, 0, 3, 0, 0, 3),
            {"host_cuts": 3 * BISCUIT_SLOT * 4, "guest_cuts": 3 * BISCUIT_SLOT * 4},
        ),
    ),
    (
        JointKind.FOOT,
        panel_pair,
        FootParams(foot_material="wood"),
        Expected((4, 0, 0, 0, 0, 8), {"host_cuts": 4 * HOLE * 12}),
    ),
    (
        JointKind.SHELF_PINS,
        lr32_side,
        lr32_params(),
        Expected((36, 0, 0, 0, 0, 0), {"host_cuts": 36 * math.pi * 2.5**2 * 12}),
    ),
    (
        JointKind.DRAWER_SLIDE,
        slide_sides,
        SlideParams(),
        Expected(
            (3, 0, 3, 0, 0, 1),
            {
                "host_cuts": 3 * math.pi * 2.5**2 * 12,
                "guest_cuts": 3 * math.pi * 1.5**2 * 8,
                "inserts": 450 * 45 * 12.7,
            },
        ),
    ),
    (JointKind.GLUE, boards, GlueParams(), Expected((0, 0, 0, 0, 0, 0))),
]


def test_un_cas_par_type() -> None:
    assert [kind for kind, *_ in CASES] == list(JointKind)


@pytest.mark.parametrize(("kind", "pieces", "params", "expected"), CASES, ids=lambda v: str(v))
def test_plan_par_le_registre(
    kind: JointKind, pieces: Callable[[], Pair], params: Any, expected: Expected
) -> None:
    host, guest = pieces()
    strategy = strategy_for(kind)
    assert strategy.kind is kind
    plan = strategy.plan(host, guest, params)
    assert isinstance(plan, JointPlan)
    assert strategy.resolve(host, guest, params) is not None
    assert tuple(len(getattr(plan, group)) for group in GROUPS) == expected.counts
    for group, volume in expected.volumes.items():
        assert sum(solid_volume(s) for s in getattr(plan, group)) == pytest.approx(
            volume, rel=1e-6
        ), group
