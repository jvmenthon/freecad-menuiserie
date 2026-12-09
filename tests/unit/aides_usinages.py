# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des tests de ``core/machining`` : pièce type et tri des solides rendus."""

from __future__ import annotations

from collections.abc import Sequence

from freecad.menuiserie.core._polyhedron import Cone, PlanSolid
from freecad.menuiserie.core.geometry import Cylinder
from freecad.menuiserie.core.machining import PartSize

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
