# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des tests de ``core/machining`` : pièce type et tri des solides rendus."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

import pytest

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core._polyhedron import Cone, PlanSolid
from freecad.menuiserie.core.geometry import Cylinder
from freecad.menuiserie.core.machining import MachiningError, PartSize

PLATE = PartSize(600.0, 400.0, 18.0)  # plateau : L x l x e


def cylinders(solids: Sequence[PlanSolid]) -> list[Cylinder]:
    """Les cylindres de ``solids``."""
    return [solid for solid in solids if isinstance(solid, Cylinder)]


def cones(solids: Sequence[PlanSolid]) -> list[Cone]:
    """Les cônes de ``solids``."""
    return [solid for solid in solids if isinstance(solid, Cone)]


def centres(
    solids: Sequence[PlanSolid], index_u: int = 0, index_v: int = 1
) -> list[tuple[float, float]]:
    """Positions (u, v) des cylindres de ``solids``, lues dans les axes locaux ``index_u`` et
    ``index_v`` de leur base."""
    return [
        (round(c.base.component(index_u), 6), round(c.base.component(index_v), 6))
        for c in cylinders(solids)
    ]


def extrusions(solids: Sequence[PlanSolid]) -> list[Extrusion]:
    """Les contours extrudés de ``solids``."""
    return [solid for solid in solids if isinstance(solid, Extrusion)]


def box_of(solid: Extrusion) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Encombrement (minimum, maximum) d'un contour extrudé dans le repère local, au micron."""
    low, high = solid.section.bounds()
    corners = [
        solid.point(u, v, along)
        for u in (low[0], high[0])
        for v in (low[1], high[1])
        for along in (0.0, solid.length)
    ]
    return (
        tuple(round(min(c.component(i) for c in corners), 6) + 0.0 for i in range(3)),
        tuple(round(max(c.component(i) for c in corners), 6) + 0.0 for i in range(3)),
    )


@contextmanager
def refused(template: str) -> Iterator[None]:
    """Le bloc doit lever une ``MachiningError`` de gabarit ``template``."""
    with pytest.raises(MachiningError) as info:
        yield
    assert info.value.template == template
