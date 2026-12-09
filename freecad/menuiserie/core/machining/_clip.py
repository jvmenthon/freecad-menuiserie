# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe exacte d'un contour (segments et arcs de cercle) par le rectangle d'une face.

Module privé. Sert aux usinages bornés à la boîte de la brute (encoche, découpe de bord) : la part
du contour qui sort du rectangle ``[0, U] x [0, V]`` est retirée, jamais approchée. On coupe contre
les quatre demi-plans l'un après l'autre (Sutherland-Hodgman) : les arcs sont coupés à
l'intersection exacte avec la droite, les trous laissés dans le contour sont refermés par un
segment sur cette droite. Une forme concave coupée en deux morceaux n'est pas représentable : le
contour obtenu est alors refusé par :func:`~._contour.section_of`.
"""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Final

from freecad.menuiserie.core._extrusion import Arc, Point2, Segment
from freecad.menuiserie.core.machining._contour import (
    EPSILON_MM,
    Element,
    Elements,
    area,
    section_of,
)
from freecad.menuiserie.core.machining._errors import CONTOUR_INVALID, MachiningError

__all__ = ["clipped"]

_TURN: Final = 2 * math.pi
HalfPlane = tuple[float, float, float]  # (nx, ny, d) : les points p tels que n . p <= d


def _inside(plane: HalfPlane, point: Point2) -> bool:
    return plane[0] * point[0] + plane[1] * point[1] <= plane[2] + EPSILON_MM


def _clip_segment(segment: Segment, plane: HalfPlane) -> list[Element]:
    nx, ny, d = plane
    start = nx * segment.start[0] + ny * segment.start[1] - d
    end = nx * segment.end[0] + ny * segment.end[1] - d
    if start <= EPSILON_MM and end <= EPSILON_MM:
        return [segment]
    if start > EPSILON_MM and end > EPSILON_MM:
        return []
    cross = (
        segment.start[0] + (segment.end[0] - segment.start[0]) * start / (start - end),
        segment.start[1] + (segment.end[1] - segment.start[1]) * start / (start - end),
    )
    kept = Segment(segment.start, cross) if start <= EPSILON_MM else Segment(cross, segment.end)
    return [kept] if math.dist(kept.start, kept.end) > EPSILON_MM else []


def _cuts(arc: Arc, plane: HalfPlane) -> list[float]:
    """Paramètres (radians) où le cercle de ``arc`` coupe la droite, à l'intérieur de l'arc."""
    nx, ny, d = plane
    ratio = (d - nx * arc.center[0] - ny * arc.center[1]) / arc.rx
    if abs(ratio) >= 1.0:
        return []
    low, high = sorted((arc.first, arc.last))
    base, spread = math.atan2(ny, nx), math.acos(ratio)
    found: list[float] = []
    for boundary in (base + spread, base - spread):
        turns = range(
            math.floor((low - boundary) / _TURN), math.ceil((high - boundary) / _TURN) + 1
        )
        found += [
            value
            for value in (boundary + _TURN * k for k in turns)
            if low + EPSILON_MM < value < high - EPSILON_MM
        ]
    return sorted(found, reverse=arc.last < arc.first)


def _clip_arc(arc: Arc, plane: HalfPlane) -> list[Element]:
    bounds = [arc.first, *_cuts(arc, plane), arc.last]
    kept: list[Element] = []
    for first, last in pairwise(bounds):
        piece = Arc(arc.center, arc.rx, arc.ry, first, last)
        if abs(last - first) > EPSILON_MM / arc.rx and _inside(plane, piece.middle):
            kept.append(piece)
    return kept


def _clip_plane(elements: Elements, plane: HalfPlane) -> Elements | None:
    """Contour coupé par un demi-plan, ``None`` s'il n'en reste rien."""
    pieces: list[Element] = []
    for element in elements:
        if isinstance(element, Segment):
            pieces += _clip_segment(element, plane)
        else:
            pieces += _clip_arc(element, plane)
    if not pieces:
        return None
    closed: list[Element] = []
    bridges: list[Segment] = []
    for piece, following in zip(pieces, (*pieces[1:], pieces[0]), strict=True):
        closed.append(piece)
        if math.dist(piece.end, following.start) > EPSILON_MM:
            bridges.append(Segment(piece.end, following.start))
            closed.append(bridges[-1])
    _require_separate(bridges, plane)
    return tuple(closed)


def _require_separate(bridges: list[Segment], plane: HalfPlane) -> None:
    """``MachiningError`` si deux segments de fermeture se recouvrent sur la droite de coupe : la
    forme est coupée en plusieurs morceaux, que le contour ne peut pas représenter."""
    along = (-plane[1], plane[0])
    spans = sorted(
        sorted(along[0] * point[0] + along[1] * point[1] for point in (bridge.start, bridge.end))
        for bridge in bridges
    )
    if any(later[0] < earlier[1] - EPSILON_MM for earlier, later in pairwise(spans)):
        raise MachiningError(CONTOUR_INVALID, {})


def clipped(elements: Elements, extents: tuple[float, float]) -> Elements | None:
    """Part de ``elements`` comprise dans le rectangle ``[0, U] x [0, V]`` (``extents``), ``None``
    s'il n'y en a pas (contour hors du rectangle, ou réduit à une ligne). ``elements`` lui-même
    s'il y est déjà entièrement. ``MachiningError`` si la part gardée n'est pas un contour
    simple."""
    low, high = section_of(elements).bounds()
    if (
        low[0] >= -EPSILON_MM
        and low[1] >= -EPSILON_MM
        and high[0] <= extents[0] + EPSILON_MM
        and high[1] <= extents[1] + EPSILON_MM
    ):
        return elements
    planes: tuple[HalfPlane, ...] = (
        (-1.0, 0.0, 0.0),
        (1.0, 0.0, extents[0]),
        (0.0, -1.0, 0.0),
        (0.0, 1.0, extents[1]),
    )
    result: Elements | None = elements
    for plane in planes:
        if result is None:
            return None
        result = _clip_plane(result, plane)
    if result is None or len(result) < 2 or area(result) <= EPSILON_MM:
        return None
    section_of(result)  # contour simple, ``MachiningError`` sinon
    return result
