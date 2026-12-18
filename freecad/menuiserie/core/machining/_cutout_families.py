# SPDX-License-Identifier: LGPL-2.1-or-later
"""Familles de découpe : une stratégie par famille, dans un registre figé (spécification § 4.2).

Module privé. Ajouter une famille = une classe et une ligne dans :data:`CUTOUT_FAMILIES`, comme
les perçages (:mod:`._holes`). Une stratégie rend les contours plans des éléments de la série dans
le repère (u, v) de la face, chacun avec la position de son origine ; :mod:`._cutouts` en tire les
solides. Une famille **bornée** (encoche, découpe de bord, coin) ne rend que des contours compris
dans le rectangle de la face : jamais de matière hors de la boîte de la brute (spécification § 6,
un tenon qui dépasse n'est pas coupé).
"""

from __future__ import annotations

import math
from itertools import combinations
from types import MappingProxyType
from typing import Final, Protocol

from freecad.menuiserie.core._extrusion import Arc, Point2, Section, Segment
from freecad.menuiserie.core.machining._anchor import MAX_OFFSET_MM
from freecad.menuiserie.core.machining._clip import clipped
from freecad.menuiserie.core.machining._contour import (
    EPSILON_MM,
    Elements,
    mirror,
    rotation,
    rounded_polygon,
    section_of,
    transformed,
)
from freecad.menuiserie.core.machining._cutout_params import (
    Corner,
    CornerKind,
    Cutout,
    CutoutFamily,
)
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM
from freecad.menuiserie.core.machining._errors import (
    CORNER_NONE,
    CORNER_OVERLAP,
    DISTANCE_NEGATIVE,
    GROOVE_LENGTH,
    OFFSET_TOO_LARGE,
    SERIES_UNSUPPORTED,
    MachiningError,
    mm_text,
)
from freecad.menuiserie.core.machining._series import SeriesDirection, series_points
from freecad.menuiserie.core.machining._shapes import checked_radius, checked_size, shape_section

__all__ = ["CUTOUT_FAMILIES", "CutoutStrategy", "Placed", "cutout_family"]

Placed = tuple[Section, Point2]
"""Contour d'un élément de la série et position (u, v) de l'origine de ce contour."""

_ORIGIN: Final = (0.0, 0.0)
_IDENTITY: Final = rotation(0.0)


class CutoutStrategy(Protocol):
    """Calcul d'une famille de découpe."""

    family: CutoutFamily
    bounded: bool  # contours compris dans le rectangle de la face
    through_only: bool  # la profondeur est ignorée : toujours traversant

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        """Contours des éléments de la série sur une face de ``extents`` (u, v) ; ceux qui sont
        entièrement hors de la face sont écartés. ``MachiningError`` si les cotes ne conviennent
        pas."""
        ...


def _overlaps(section: Section, at: Point2, extents: tuple[float, float]) -> bool:
    """Vrai si l'encombrement du contour posé en ``at`` recouvre le rectangle de la face."""
    low, high = section.bounds()
    return all(
        low[axis] + at[axis] < extents[axis] - EPSILON_MM and high[axis] + at[axis] > EPSILON_MM
        for axis in (0, 1)
    )


def _footprint(section: Section) -> tuple[float, float]:
    low, high = section.bounds()
    return high[0] - low[0], high[1] - low[1]


def _bounds(section: Section) -> tuple[tuple[float, float], tuple[float, float]]:
    """Étendue de ``section`` autour de son point de pose, sur u puis sur v."""
    low, high = section.bounds()
    return (low[0], high[0]), (low[1], high[1])


def _only_along(description: Cutout, axis: int | None) -> None:
    """``MachiningError`` si la série a plusieurs éléments ailleurs que le long de ``axis``
    (``None`` : la série doit n'avoir qu'un élément)."""
    counts = description.series.counts
    if any(count != 1 for index, count in enumerate(counts) if index != axis):
        raise MachiningError(SERIES_UNSUPPORTED, {})


def _bounded(elements: Elements, extents: tuple[float, float]) -> Placed | None:
    """Contour borné au rectangle de la face, ``None`` s'il ne reste rien."""
    kept = clipped(elements, extents)
    return None if kept is None else (section_of(kept), _ORIGIN)


class _Opening:
    family = CutoutFamily.OPENING
    bounded = False
    through_only = False

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        section = shape_section(description.shape, description.params)
        points = series_points(
            description.series,
            (description.u, description.v),
            extents,
            _footprint(section),
            _bounds(section),
        )
        return tuple((section, point) for point in points if _overlaps(section, point, extents))


class _EdgeCut:
    family = CutoutFamily.EDGE_CUT
    bounded = True
    through_only = False

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        section = shape_section(description.shape, description.params)
        points = series_points(
            description.series,
            (description.u, description.v),
            extents,
            _footprint(section),
            _bounds(section),
        )
        placed = (
            _bounded(transformed(section.elements, _IDENTITY, point), extents) for point in points
        )
        return tuple(item for item in placed if item is not None)


def _span(
    end: bool | None, size: float, extent: float, centre: float
) -> tuple[float, float, str | None]:
    """Bornes (début, fin) de l'encoche sur un axe et côté intérieur (``lo`` ou ``hi``) ;
    ``None`` : axe le long du bord, les deux côtés sont intérieurs."""
    if end is None:
        return centre - size / 2, centre + size / 2, None
    if end:
        return extent - size, extent, "lo"
    return 0.0, size, "hi"


def _notch_polygon(description: Cutout, extents: tuple[float, float], centre: float) -> Elements:
    """Rectangle de l'encoche posé sur son coin ou son bord, angles intérieurs arrondis."""
    params = description.notch
    length, width = checked_size(params.length), checked_size(params.width)
    radius = checked_radius(params.inner_radius)
    side = params.side
    along = side.free_axis
    u_low, u_high, u_inner = _span(side.u_end, length, extents[0], centre if along == 0 else 0.0)
    v_low, v_high, v_inner = _span(side.v_end, width, extents[1], centre if along == 1 else 0.0)
    corners = [(u_low, v_low), (u_high, v_low), (u_high, v_high), (u_low, v_high)]
    ends = [("lo", "lo"), ("hi", "lo"), ("hi", "hi"), ("lo", "hi")]
    radii = [
        radius if u_inner in (None, u_end) and v_inner in (None, v_end) else 0.0
        for u_end, v_end in ends
    ]
    return rounded_polygon(corners, radii)


class _Notch:
    family = CutoutFamily.NOTCH
    bounded = True
    through_only = False

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        params = description.notch
        along = params.side.free_axis
        _only_along(description, along)
        if along is None:
            centres = [0.0]
        else:
            points = series_points(
                description.series,
                (description.u, description.v),
                extents,
                (params.length, params.width),
            )
            centres = [point[along] for point in points]
        placed = (
            _bounded(_notch_polygon(description, extents, centre), extents) for centre in centres
        )
        return tuple(item for item in placed if item is not None)


def _distance(value: float) -> float:
    """Distance d'un bout de rainure à son bord : 0 (filante) à :data:`MAX_OFFSET_MM`."""
    if value < 0:
        raise MachiningError(DISTANCE_NEGATIVE, {})
    if value > MAX_OFFSET_MM:
        raise MachiningError(OFFSET_TOO_LARGE, {"maximum": mm_text(MAX_OFFSET_MM)})
    return value


def _groove_polygon(description: Cutout, length: float, centre: float) -> Elements:
    """Rectangle de la rainure de centre ``centre`` sur l'axe transversal, bouts ouverts
    prolongés de :data:`~._drilling.OVERRUN_MM` hors de la pièce, bouts arrêtés droits ou
    ronds."""
    params = description.groove
    half = checked_size(params.width) / 2
    start, end = _distance(params.start_distance), _distance(params.end_distance)
    if start + end >= length:
        raise MachiningError(GROOVE_LENGTH, {"start": mm_text(start), "end": mm_text(end)})
    first = start if start > 0 else -OVERRUN_MM
    last = length - end if end > 0 else length + OVERRUN_MM
    rounded_start = half if params.round_ends and start > 0 else 0.0
    rounded_end = half if params.round_ends and end > 0 else 0.0
    corners = [
        (first, centre - half),
        (last, centre - half),
        (last, centre + half),
        (first, centre + half),
    ]
    if params.along is SeriesDirection.V:
        corners = [(across, along) for along, across in corners]
    return rounded_polygon(corners, [rounded_start, rounded_end, rounded_end, rounded_start])


class _Groove:
    family = CutoutFamily.GROOVE
    bounded = False
    through_only = False

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        along = 0 if description.groove.along is SeriesDirection.U else 1
        across = 1 - along
        _only_along(description, across)
        footprint = [0.0, 0.0]
        footprint[across] = checked_size(description.groove.width)
        points = series_points(
            description.series,
            (description.u, description.v),
            extents,
            (footprint[0], footprint[1]),
        )
        placed = (
            (section_of(_groove_polygon(description, extents[along], point[across])), _ORIGIN)
            for point in points
        )
        return tuple(item for item in placed if _overlaps(item[0], item[1], extents))


def _corner_elements(description: Cutout) -> tuple[Elements, float, float]:
    """Matière enlevée au coin (début, début) et ses deux distances le long de u et de v."""
    params = description.corner
    if params.kind is CornerKind.ROUND:
        radius = checked_size(params.radius)
        centre = (radius, radius)
        arc = Arc(centre, radius, radius, -math.pi / 2, -math.pi)  # creux vers le coin
        return (
            (
                Segment(_ORIGIN, (radius, 0.0)),
                arc,
                Segment((0.0, radius), _ORIGIN),
            ),
            radius,
            radius,
        )
    along_u, along_v = checked_size(params.distance_u), checked_size(params.distance_v)
    return (
        (
            Segment(_ORIGIN, (along_u, 0.0)),
            Segment((along_u, 0.0), (0.0, along_v)),
            Segment((0.0, along_v), _ORIGIN),
        ),
        along_u,
        along_v,
    )


def _check_corners(
    corners: tuple[Corner, ...], reach: tuple[float, float], extents: tuple[float, float]
) -> None:
    """``MachiningError`` si aucun coin n'est choisi, si un coin dépasse la face ou si deux coins
    d'un même bord se recoupent."""
    if not corners:
        raise MachiningError(CORNER_NONE, {})
    if reach[0] > extents[0] + EPSILON_MM or reach[1] > extents[1] + EPSILON_MM:
        raise MachiningError(CORNER_OVERLAP, {})
    for first, second in combinations(corners, 2):
        if first.at_v_end == second.at_v_end:  # même bord de v : se partagent la longueur de u
            overlap = 2 * reach[0] > extents[0] + EPSILON_MM
        elif first.at_u_end == second.at_u_end:
            overlap = 2 * reach[1] > extents[1] + EPSILON_MM
        else:
            overlap = False  # coins opposés : jamais voisins
        if overlap:
            raise MachiningError(CORNER_OVERLAP, {})


class _Corners:
    family = CutoutFamily.CORNER
    bounded = True
    through_only = True

    def contours(self, description: Cutout, extents: tuple[float, float]) -> tuple[Placed, ...]:
        _only_along(description, None)
        local, along_u, along_v = _corner_elements(description)
        corners = tuple(dict.fromkeys(description.corner.corners))
        _check_corners(corners, (along_u, along_v), extents)
        return tuple(
            (
                section_of(
                    transformed(
                        local,
                        mirror(corner.at_u_end, corner.at_v_end),
                        (
                            extents[0] if corner.at_u_end else 0.0,
                            extents[1] if corner.at_v_end else 0.0,
                        ),
                    )
                ),
                _ORIGIN,
            )
            for corner in corners
        )


CUTOUT_FAMILIES: Final[MappingProxyType[CutoutFamily, CutoutStrategy]] = MappingProxyType(
    {
        strategy.family: strategy
        for strategy in (_Opening(), _Notch(), _EdgeCut(), _Groove(), _Corners())
    }
)


def cutout_family(family: CutoutFamily) -> CutoutStrategy:
    """Stratégie de ``family``."""
    return CUTOUT_FAMILIES[family]
