# SPDX-License-Identifier: LGPL-2.1-or-later
"""Points dont l'encombrement est celui d'une forme d'usinage (``PlanSolid``), pour le plan."""

from __future__ import annotations

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core._polyhedron import Cone, PlanSolid, Polyhedron, SlantedCylinder
from freecad.menuiserie.core.geometry import Box, Cylinder, Prism, Vec3

__all__ = ["solid_points", "widest_radius"]


def _swept_points(solid: Prism | Extrusion) -> list[Vec3]:
    """Sommets d'un prisme, ou coins de la boîte englobante d'un contour extrudé (arcs compris)."""
    if isinstance(solid, Prism):
        shift = solid.extrusion
        return [
            *solid.points,
            *(Vec3(p.x + shift.x, p.y + shift.y, p.z + shift.z) for p in solid.points),
        ]
    low, high = solid.section.bounds()
    return [
        solid.point(u, v, along)
        for u in (low[0], high[0])
        for v in (low[1], high[1])
        for along in (0.0, solid.length)
    ]


def widest_radius(solid: Cylinder | Cone | SlantedCylinder) -> float:
    """Plus grand rayon d'un cylindre, d'un cône ou d'un cylindre en biais."""
    return solid.radius if isinstance(solid, Cylinder) else solid.widest_radius


def solid_points(solid: PlanSolid) -> list[Vec3]:
    """Points dont l'encombrement est celui de ``solid`` (majoré pour un cylindre en biais)."""
    if isinstance(solid, Box):
        return [solid.min, solid.max]
    if isinstance(solid, Cylinder | Cone):
        radius = widest_radius(solid)
        index, sign = solid.axis.index, solid.axis.sign
        start = [solid.base.x, solid.base.y, solid.base.z]
        end = list(start)
        end[index] += sign * solid.height
        corners = []
        for point in (start, end):
            for delta in (-radius, radius):
                moved = [value + delta for value in point]
                moved[index] = point[index]
                corners.append(Vec3(*moved))
        return corners
    if isinstance(solid, Prism | Extrusion):
        return _swept_points(solid)
    if isinstance(solid, SlantedCylinder):
        d, h, r = solid.direction, solid.height, solid.radius
        tip = Vec3(solid.base.x + d.x * h, solid.base.y + d.y * h, solid.base.z + d.z * h)
        return [
            Vec3(p.x + sx * r, p.y + sy * r, p.z + sz * r)
            for p in (solid.base, tip)
            for sx, sy, sz in ((-1, -1, -1), (1, 1, 1))
        ]
    if isinstance(solid, Polyhedron):
        return list(solid.vertices())
    return []
