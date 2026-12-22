# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides communes aux tests des découpes (lot U-b)."""

from __future__ import annotations

from typing import Any

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core.machining import (
    Cutout,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    Spacing,
    cutout_solids,
)
from tests.unit.aides_usinages import PLATE, box_of, extrusions

LENGTH, WIDTH, THICKNESS = 600.0, 400.0, 18.0
WHOLE = ((0.0, 0.0, 0.0), (LENGTH, WIDTH, THICKNESS))  # la boîte de la pièce


def cut(size: PartSize = PLATE, **fields: Any) -> list[Extrusion]:
    """Découpes de ``Cutout(**fields)`` dans le plateau."""
    return extrusions(cutout_solids(size, Cutout(**fields)))


def volume(solids: list[Extrusion]) -> float:
    return sum(solid.volume() for solid in solids)


def only(solids: list[Extrusion]) -> Extrusion:
    assert len(solids) == 1
    return solids[0]


def line(count: int, step: float, along: SeriesDirection = SeriesDirection.U) -> Series:
    return Series(SeriesKind.LINE, along, Spacing(count, step), Spacing(count, step))


def within_part(solid: Extrusion) -> bool:
    low, high = box_of(solid)
    return all(WHOLE[0][i] <= low[i] and high[i] <= WHOLE[1][i] for i in range(3))
