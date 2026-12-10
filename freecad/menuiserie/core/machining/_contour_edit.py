# SPDX-License-Identifier: LGPL-2.1-or-later
"""Géométrie de l'édition du contour dans la vue 3D (spécification § 5 ter, lot U-g).

Module privé, pur : tout ce que les poignées calculent, sans Coin3D ni Qt. Le rayon de la souris est
coupé par le plan de la face (:func:`ray_plane_hit`), le point est aimanté au millimètre, aux bords,
au milieu et aux autres points (:func:`snapped`), l'arête la plus proche d'un pixel reçoit un point
(:func:`inserted_point`), un point se retire (:func:`removed_point`) ou se déplace en gardant ses
ancrages (:func:`moved_point`). Les cotes affichées en permanence dans la vue sont données par
:func:`edge_dimensions` (longueur de chaque côté) et :func:`point_dimensions` (position ancrée du
point actif).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._contour_cut import (
    ContourCut,
    ContourPoint,
    anchored_at,
    contour_extents,
    contour_points,
)
from freecad.menuiserie.core.machining._errors import POINTS_COUNT, MachiningError
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._shapes import MAX_POINTS, MIN_POINTS

__all__ = [
    "Dimension",
    "dimension_text",
    "edge_dimensions",
    "inserted_point",
    "moved_point",
    "nearest_edge",
    "nearest_point",
    "point_dimensions",
    "ray_plane_hit",
    "removed_point",
    "snapped",
    "with_offset",
    "with_radius",
    "with_reference",
]

SNAP_PX: Final = 8.0  # distance (pixels) en deçà de laquelle une aimantation ou une poignée agit
_PARALLEL: Final = 1e-9
_REFERENCE_AT: Final = {Anchor.START: 0.0, Anchor.CENTER: 0.5, Anchor.END: 1.0}  # part de l'étendue


@dataclass(frozen=True)
class Dimension:
    """Cote affichée dans la vue : texte, bout de départ et d'arrivée de la ligne de cote (dans
    le plan de la face, en mm) et point où écrire le texte (``at`` s'il a été écarté des autres
    étiquettes, le milieu sinon)."""

    text: str
    start: Point2
    end: Point2
    at: Point2 | None = None

    @property
    def middle(self) -> Point2:
        """Milieu de la ligne de cote."""
        return (self.start[0] + self.end[0]) / 2, (self.start[1] + self.end[1]) / 2

    @property
    def label(self) -> Point2:
        """Point où le texte s'écrit."""
        return self.middle if self.at is None else self.at


def dimension_text(value: float) -> str:
    """Cote écrite sur une étiquette : au millimètre, au dixième sinon (« 50 », « 12.5 »)."""
    text = f"{round(value, 1):.1f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def ray_plane_hit(origin: Vec3, direction: Vec3, plane_z: float) -> Point2 | None:
    """Point (x, y) où la droite de la souris (``origin``, ``direction``, repère local de la pièce)
    coupe le plan ``z = plane_z`` de la face ; ``None`` si elle lui est parallèle (vue de chant)."""
    if abs(direction.z) < _PARALLEL:
        return None
    ratio = (plane_z - origin.z) / direction.z
    return origin.x + ratio * direction.x, origin.y + ratio * direction.y


def _projection(point: Point2, start: Point2, end: Point2) -> tuple[float, Point2]:
    """Distance de ``point`` au segment ``start`` - ``end`` et pied de la perpendiculaire."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length2 = dx * dx + dy * dy
    ratio = 0.0
    if length2 > 0.0:
        ratio = max(
            0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length2)
        )
    foot = (start[0] + ratio * dx, start[1] + ratio * dy)
    return math.dist(point, foot), foot


def nearest_edge(points: Sequence[Point2], at: Point2) -> tuple[int, float, Point2]:
    """Côté le plus proche de ``at`` : son rang ``i`` (du point ``i`` au suivant, le dernier
    rejoint le premier), la distance et le pied de la perpendiculaire sur le côté."""
    best: tuple[int, float, Point2] | None = None
    for index, start in enumerate(points):
        distance, foot = _projection(at, start, points[(index + 1) % len(points)])
        if best is None or distance < best[1]:
            best = (index, distance, foot)
    if best is None:
        raise ValueError("nearest_edge : aucun point")
    return best


def nearest_point(points: Sequence[Point2], at: Point2) -> tuple[int, float]:
    """Rang du point le plus proche de ``at`` et sa distance."""
    index = min(range(len(points)), key=lambda rank: math.dist(points[rank], at))
    return index, math.dist(points[index], at)


def _snap_axis(value: float, extent: float, tolerance: float, others: Sequence[float]) -> float:
    """``value`` ramenée sur un bord, le milieu ou la coordonnée d'un autre point s'il est à moins
    de ``tolerance`` mm ; arrondie au millimètre sinon ; toujours dans ``[0, extent]``."""
    targets = (0.0, extent / 2, extent, *others)
    nearest = min(targets, key=lambda target: abs(target - value))
    result = nearest if abs(nearest - value) <= tolerance else float(round(value))
    return max(0.0, min(extent, result))


def snapped(
    at: Point2, extents: tuple[float, float], tolerance: float, others: Sequence[Point2] = ()
) -> Point2:
    """Point ``at`` (mm) aimanté : bords, milieux et alignement sur les ``others`` à moins de
    ``tolerance`` mm, sinon au millimètre ; gardé dans la face de ``extents``."""
    return (
        _snap_axis(at[0], extents[0], tolerance, [point[0] for point in others]),
        _snap_axis(at[1], extents[1], tolerance, [point[1] for point in others]),
    )


def _replaced(cut: ContourCut, index: int, point: ContourPoint) -> ContourCut:
    points = list(cut.points)
    points[index] = point
    return replace(cut, points=tuple(points))


def _with_axis(point: ContourPoint, axis: int, anchored: Anchored) -> ContourPoint:
    """``point`` dont la cote ancrée de l'axe ``axis`` (0 : u, 1 : v) est ``anchored``."""
    return replace(point, u=anchored) if axis == 0 else replace(point, v=anchored)


def moved_point(cut: ContourCut, size: PartSize, index: int, at: Point2) -> ContourCut:
    """``cut`` dont le point ``index`` est en ``at`` (mm), avec les mêmes références (début,
    milieu, fin) et le même rayon : seul le décalage change."""
    extents = contour_extents(size, cut.face)
    point = cut.points[index]
    moved = replace(
        point,
        u=anchored_at(point.u.reference, at[0], extents[0]),
        v=anchored_at(point.v.reference, at[1], extents[1]),
    )
    return _replaced(cut, index, moved)


def with_reference(
    cut: ContourCut, size: PartSize, index: int, axis: int, reference: Anchor
) -> ContourCut:
    """``cut`` dont le point ``index`` est ancré sur ``reference`` pour l'axe ``axis`` (0 : u,
    1 : v) ; il reste au même endroit, seul le décalage est recalculé."""
    extents = contour_extents(size, cut.face)
    point = cut.points[index]
    position = point.resolve(extents)[axis]
    anchored = anchored_at(reference, position, extents[axis])
    return _replaced(cut, index, _with_axis(point, axis, anchored))


def with_offset(cut: ContourCut, index: int, axis: int, offset: float) -> ContourCut:
    """``cut`` dont le point ``index`` a le décalage ``offset`` (mm) sur l'axe ``axis``, depuis sa
    référence."""
    point = cut.points[index]
    anchored = replace((point.u, point.v)[axis], offset=offset)
    return _replaced(cut, index, _with_axis(point, axis, anchored))


def with_radius(cut: ContourCut, index: int, radius: float) -> ContourCut:
    """``cut`` dont le sommet ``index`` est arrondi du rayon ``radius`` (0 : angle vif)."""
    return _replaced(cut, index, replace(cut.points[index], radius=radius))


def inserted_point(cut: ContourCut, size: PartSize, edge: int, at: Point2) -> ContourCut:
    """``cut`` avec un point de plus en ``at`` (mm) sur le côté ``edge`` (après le point ``edge``) ;
    il reprend les références du point qui le précède, sans arrondi. ``MachiningError`` au-delà du
    nombre de points permis."""
    if len(cut.points) >= MAX_POINTS:
        raise MachiningError(POINTS_COUNT, {"minimum": str(MIN_POINTS), "maximum": str(MAX_POINTS)})
    extents = contour_extents(size, cut.face)
    before = cut.points[edge]
    created = ContourPoint(
        anchored_at(before.u.reference, at[0], extents[0]),
        anchored_at(before.v.reference, at[1], extents[1]),
    )
    points = [*cut.points[: edge + 1], created, *cut.points[edge + 1 :]]
    return replace(cut, points=tuple(points))


def removed_point(cut: ContourCut, index: int) -> ContourCut:
    """``cut`` sans le point ``index`` ; ``MachiningError`` s'il n'en resterait que deux."""
    if len(cut.points) <= MIN_POINTS:
        raise MachiningError(POINTS_COUNT, {"minimum": str(MIN_POINTS), "maximum": str(MAX_POINTS)})
    return replace(cut, points=(*cut.points[:index], *cut.points[index + 1 :]))


def edge_dimensions(points: Sequence[Point2]) -> tuple[Dimension, ...]:
    """Longueur de chaque côté du contour (du point ``i`` au suivant), pour l'afficher en
    permanence sur le côté."""
    count = len(points)
    return tuple(
        Dimension(
            dimension_text(math.dist(points[index], points[(index + 1) % count])),
            points[index],
            points[(index + 1) % count],
        )
        for index in range(count)
    )


def point_dimensions(cut: ContourCut, size: PartSize, index: int) -> tuple[Dimension, ...]:
    """Position ancrée du point ``index`` : sa distance, sur u puis sur v, à la référence choisie
    (bord de début, milieu ou bord de fin de la face), ligne de cote comprise."""
    extents = contour_extents(size, cut.face)
    point = cut.points[index]
    here = contour_points(cut, size)[index]
    dimensions = []
    for axis, anchored in enumerate((point.u, point.v)):
        origin = _REFERENCE_AT[anchored.reference] * extents[axis]
        start = (origin, here[1]) if axis == 0 else (here[0], origin)
        dimensions.append(Dimension(dimension_text(anchored.offset), start, here))
    return tuple(dimensions)
