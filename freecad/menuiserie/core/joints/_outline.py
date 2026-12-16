# SPDX-License-Identifier: LGPL-2.1-or-later
"""Enlèvement limité au contour réel d'une pièce non rectangulaire (ADR 0087).

Une pièce en bois (forme dessinée) est vue par les assemblages comme son encombrement. Quand
elle est logée dans une autre, l'enlèvement doit suivre son contour réel, pas sa boîte : le
contour (boucle extérieure, plan XY de la pièce) est découpé en morceaux convexes d'au plus
``MAX_PLANES`` côtés, et chaque morceau coupe la boîte d'enlèvement par les plans de ses côtés
(perpendiculaires au plan de la pièce). Les trous du contour ne sont pas suivis. Module privé,
Python pur.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from functools import lru_cache
from typing import Final

from freecad.menuiserie.core._polyhedron import MAX_PLANES, Plane, Polyhedron, clipped_box
from freecad.menuiserie.core.geometry import Box, RigidTransform, Vec3

__all__ = [
    "MAX_OUTLINE_PIECES",
    "MAX_OUTLINE_POINTS",
    "PIECES_CACHE_SIZE",
    "clipped_to_outline",
    "convex_pieces",
    "reset_outline_cache",
    "widened",
]

Point = tuple[float, float]
Piece = tuple[Point, ...]

# Au-delà, pas de découpage, la pièce est vue comme sa boîte (§ 4.9 : temps borné ; la
# triangulation par oreilles coûte O(n³), soit environ un million d'opérations à 100 points).
MAX_OUTLINE_POINTS: Final = 100
MAX_OUTLINE_PIECES: Final = 32  # morceaux convexes au plus (un polyèdre d'enlèvement chacun)
PIECES_CACHE_SIZE: Final = 64  # contours découpés gardés (aperçu, panneau et recalcul)
_EPS: Final = 1e-6  # mm : points confondus, côtés alignés


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _area(loop: Sequence[Point]) -> float:
    count = len(loop)
    return (
        sum(
            loop[i][0] * loop[(i + 1) % count][1] - loop[(i + 1) % count][0] * loop[i][1]
            for i in range(count)
        )
        / 2
    )


def _cleaned(loop: Sequence[Point]) -> list[Point]:
    """Boucle dans le sens direct, sans point double ni sommet aligné sur ses voisins."""
    points = list(loop) if _area(loop) > 0 else list(reversed(loop))
    changed = True
    while changed and len(points) >= 3:
        changed = False
        for index in range(len(points)):
            before, point = points[index - 1], points[index]
            after = points[(index + 1) % len(points)]
            if abs(_cross(before, point, after)) <= _EPS * max(1.0, _span(before, after)):
                del points[index]
                changed = True
                break
    return points


def _span(a: Point, b: Point) -> float:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _inside_triangle(point: Point, a: Point, b: Point, c: Point) -> bool:
    return (
        _cross(a, b, point) >= -_EPS
        and _cross(b, c, point) >= -_EPS
        and (_cross(c, a, point) >= -_EPS)
    )


def _triangles(points: list[Point]) -> list[list[int]] | None:
    """Triangulation par oreilles (indices dans ``points``), ``None`` si la boucle n'est pas
    simple."""
    remaining = list(range(len(points)))
    triangles: list[list[int]] = []
    while len(remaining) > 3:
        for position, current in enumerate(remaining):
            before = remaining[position - 1]
            after = remaining[(position + 1) % len(remaining)]
            a, b, c = points[before], points[current], points[after]
            if _cross(a, b, c) <= _EPS:
                continue
            others = (i for i in remaining if i not in (before, current, after))
            if any(_inside_triangle(points[i], a, b, c) for i in others):
                continue
            triangles.append([before, current, after])
            del remaining[position]
            break
        else:
            return None
    triangles.append(remaining)
    return triangles


def _merged(first: list[int], second: list[int]) -> list[int] | None:
    """Les deux polygones réunis par un côté commun (sens direct), ``None`` sans côté commun."""
    for index, start in enumerate(first):
        end = first[(index + 1) % len(first)]
        if start not in second or end not in second:
            continue
        position = second.index(end)
        if second[(position + 1) % len(second)] != start:
            continue
        rest = [second[(position + k) % len(second)] for k in range(2, len(second))]
        return first[: index + 1] + rest + first[index + 1 :]
    return None


def _edges(polygon: list[int]) -> list[tuple[int, int]]:
    return [(polygon[i], polygon[(i + 1) % len(polygon)]) for i in range(len(polygon))]


def _merged_convex(polygons: list[list[int]], points: list[Point]) -> list[list[int]]:
    """Réunit en une passe les polygones voisins tant que l'union reste convexe et d'au plus
    ``MAX_PLANES`` sommets. Un index des côtés orientés donne le voisin de chaque côté."""
    owner: dict[tuple[int, int], int] = {}
    alive: dict[int, list[int]] = dict(enumerate(polygons))
    for key, polygon in alive.items():
        owner.update({edge: key for edge in _edges(polygon)})
    for key in range(len(polygons)):
        for start, end in _edges(polygons[key]):  # côtés d'origine du triangle
            first, second = owner.get((start, end)), owner.get((end, start))
            if first is None or second is None or first == second:
                continue
            union = _merged(alive[first], alive[second])
            if union is None or len(union) > MAX_PLANES or not _convex(union, points):
                continue
            for edge in _edges(alive[first]) + _edges(alive[second]):
                owner.pop(edge, None)
            del alive[second]
            alive[first] = union
            owner.update({edge: first for edge in _edges(union)})
    return list(alive.values())


def _convex(polygon: list[int], points: list[Point]) -> bool:
    count = len(polygon)
    return all(
        _cross(points[polygon[i - 1]], points[polygon[i]], points[polygon[(i + 1) % count]])
        >= -_EPS
        for i in range(count)
    )


@lru_cache(maxsize=PIECES_CACHE_SIZE)
def convex_pieces(loop: Piece) -> tuple[Piece, ...] | None:
    """Contour ``loop`` découpé en morceaux convexes (sens direct) d'au plus ``MAX_PLANES``
    sommets : triangulation par oreilles, puis triangles voisins réunis tant que le morceau reste
    convexe. ``None`` si le contour est dégénéré, non simple, à coordonnées non finies, trop
    détaillé (``MAX_OUTLINE_POINTS``) ou donnant plus de ``MAX_OUTLINE_PIECES`` morceaux.
    Résultat mémorisé par contour (cache borné, ``convex_pieces.cache_clear()`` le vide)."""
    if len(loop) > MAX_OUTLINE_POINTS or not all(math.isfinite(c) for p in loop for c in p):
        return None
    points = _cleaned(loop)
    if len(points) < 3:
        return None
    polygons = _triangles(points)
    area = _area(points)
    if polygons is None or area <= _EPS:
        return None
    covered = sum(_area([points[i] for i in triangle]) for triangle in polygons)
    if abs(covered - area) > _EPS * max(1.0, area):  # boucle croisée : triangles en trop
        return None
    polygons = _merged_convex(polygons, points)
    if len(polygons) > MAX_OUTLINE_PIECES:
        return None
    return tuple(tuple(points[i] for i in polygon) for polygon in polygons)


def reset_outline_cache() -> None:
    """Vide le cache des contours découpés (rechargement, fermeture du dernier document)."""
    convex_pieces.cache_clear()


def _planes(piece: Piece, to_frame: RigidTransform) -> tuple[Plane, ...]:
    """Côtés du morceau en demi-espaces (perpendiculaires au plan XY de la pièce), exprimés dans
    le repère où ``to_frame`` place la pièce ; la normale pointe hors du morceau."""
    planes = []
    for index, (ax, ay) in enumerate(piece):
        bx, by = piece[(index + 1) % len(piece)]
        plane = Plane(Vec3(ax, ay, 0.0), Vec3(by - ay, ax - bx, 0.0))
        planes.append(plane.moved(to_frame))
    return tuple(planes)


def clipped_to_outline(
    box: Box,
    pieces: Sequence[Piece],
    outline_frame: RigidTransform,
    box_frame: RigidTransform | None = None,
) -> tuple[Polyhedron, ...]:
    """``box``, posée dans le repère courant par ``box_frame`` (défaut : identité), limitée au
    contour : un polyèdre par morceau qui garde de la matière. ``outline_frame`` place le repère
    de la pièce au contour dans le repère courant. Un morceau plus mince que
    ``CONTACT_TOLERANCE_MM`` (pointe très effilée) est laissé de côté par :func:`clipped_box`."""
    frame = box_frame or RigidTransform.identity()
    clipped = (clipped_box(box, frame, _planes(piece, outline_frame)) for piece in pieces)
    return tuple(solid for solid in clipped if solid is not None)


def widened(pieces: Sequence[Piece], box: Box, axis: int, overrun: float) -> tuple[Piece, ...]:
    """Morceaux dont les sommets posés sur les bouts de ``box`` (axe ``axis``, 0 ou 1) sont
    repoussés de ``overrun`` vers l'extérieur : l'enlèvement dépasse la pièce qui traverse, comme
    sa boîte prolongée (ADR 0034). Un morceau convexe le reste."""

    def moved(point: Point) -> Point:
        values = list(point)
        if abs(values[axis] - box.lo(axis)) <= _EPS:
            values[axis] -= overrun
        elif abs(values[axis] - box.hi(axis)) <= _EPS:
            values[axis] += overrun
        return (values[0], values[1])

    return tuple(tuple(moved(point) for point in piece) for piece in pieces)
