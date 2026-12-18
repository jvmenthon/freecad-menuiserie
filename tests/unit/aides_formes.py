# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides communes aux tests des formes (lot U-b)."""

from __future__ import annotations

from typing import Any

from freecad.menuiserie.core._extrusion import Arc, Section, Segment
from freecad.menuiserie.core.machining import ShapeAnchor, ShapeKind, ShapeParams, shape_section

ORIGIN = ShapeAnchor.ORIGIN


def section(kind: ShapeKind, **params: Any) -> Section:
    """Contour de la forme ``kind``, ancré au centre de sa boîte sauf indication."""
    return shape_section(kind, ShapeParams(**params))


def box(section_: Section) -> tuple[tuple[float, float], tuple[float, float]]:
    low, high = section_.bounds()
    return (round(low[0], 6) + 0.0, round(low[1], 6) + 0.0), (
        round(high[0], 6) + 0.0,
        round(high[1], 6) + 0.0,
    )


def arcs(section_: Section) -> list[Arc]:
    return [element for element in section_.elements if isinstance(element, Arc)]


def segments(section_: Section) -> list[Segment]:
    return [element for element in section_.elements if isinstance(element, Segment)]
