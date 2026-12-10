# SPDX-License-Identifier: LGPL-2.1-or-later
"""Séries d'un usinage : ligne, grille (spécification § 4.4, bornes § 10).

Une série répète l'usinage **dans le même objet**. Sur un axe de la face (u ou v), les éléments se
placent soit à un pas fixe depuis la cote ancrée, soit répartis entre deux marges :

- pas (``step`` > 0) : le premier élément est à la cote ancrée, les suivants s'en éloignent vers
  l'intérieur de la pièce (début et centre : sens de l'axe ; fin : sens inverse) ; pour une
  référence « centre », la série est centrée sur la cote ancrée ;
- répartition (``step`` = 0, comme « 0 = automatique » des autres paramètres) : ``count``
  éléments régulièrement répartis entre ``margin_start`` (centre du premier, depuis le début de
  l'axe) et ``margin_end`` (centre du dernier, depuis la fin) ; la cote ancrée ne sert plus sur
  cet axe. Une marge à 0 est automatique : la matière laissée au bord est égale à celle laissée
  entre deux éléments, aucun élément n'est coupé par le bord (retour de jv du 2026-12-10).

La répartition est écrite ici plutôt que reprise de ``core/joints/_spacing.py`` : celle-ci est
symétrique (une seule marge), plafonnée à 50 pièces et liée aux assemblages, et ``core/machining``
ne doit rien importer de ``core/joints`` pour rester réutilisable dans un autre atelier.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Final

from freecad.menuiserie.core.machining._anchor import MAX_OFFSET_MM, Anchor, Anchored
from freecad.menuiserie.core.machining._errors import (
    OFFSET_TOO_LARGE,
    SERIES_COUNT,
    SERIES_MARGIN,
    SERIES_STEP,
    SERIES_TOO_LARGE,
    MachiningError,
    mm_text,
    require_finite,
)

__all__ = [
    "MAX_SERIES_ELEMENTS",
    "MIN_WEB_MM",
    "Series",
    "SeriesDirection",
    "SeriesKind",
    "Spacing",
    "series_points",
    "series_steps",
    "spread",
]

MAX_SERIES_ELEMENTS: Final = 1000  # temps de calcul des booléennes (spécification § 10)
MIN_WEB_MM: Final = 2.0  # matière minimale entre deux perçages voisins (CONTRIBUTING)
_ROUNDING_MM: Final = 1e-9


class SeriesKind(str, Enum):
    """Genre de série ; les valeurs sont persistées : jamais renommées."""

    SINGLE = "single"  # un seul élément
    LINE = "line"  # une ligne le long de u ou de v
    GRID = "grid"  # lignes x colonnes : mêmes réglages sur u et sur v


class SeriesDirection(str, Enum):
    """Axe d'une ligne dans la face ; les valeurs sont persistées : jamais renommées."""

    U = "u"
    V = "v"


@dataclass(frozen=True)
class Spacing:
    """Réglage d'un axe : nombre d'éléments, pas (0 : répartis entre les marges) et marges (0 :
    automatique)."""

    count: int = 1
    step: float = 0.0
    margin_start: float = 0.0
    margin_end: float = 0.0

    def __post_init__(self) -> None:
        require_finite(self.step, self.margin_start, self.margin_end)
        if (
            not isinstance(self.count, int)
            or isinstance(self.count, bool)
            or not 1 <= self.count <= MAX_SERIES_ELEMENTS
        ):
            raise MachiningError(SERIES_COUNT, {"maximum": str(MAX_SERIES_ELEMENTS)})
        if min(self.step, self.margin_start, self.margin_end) < 0:
            raise MachiningError(SERIES_MARGIN, {})
        if max(self.step, self.margin_start, self.margin_end) > MAX_OFFSET_MM:
            raise MachiningError(OFFSET_TOO_LARGE, {"maximum": mm_text(MAX_OFFSET_MM)})


@dataclass(frozen=True)
class Series:
    """Série d'un usinage. ``LINE`` lit le réglage de ``direction`` seulement ; ``GRID`` lit
    ``u`` (colonnes) et ``v`` (lignes) ; ``SINGLE`` n'en lit aucun."""

    kind: SeriesKind = SeriesKind.SINGLE
    direction: SeriesDirection = SeriesDirection.U
    u: Spacing = field(default_factory=Spacing)
    v: Spacing = field(default_factory=Spacing)

    def __post_init__(self) -> None:
        total = self.counts[0] * self.counts[1]
        if total > MAX_SERIES_ELEMENTS:
            raise MachiningError(
                SERIES_TOO_LARGE, {"maximum": str(MAX_SERIES_ELEMENTS), "count": str(total)}
            )

    @property
    def spacings(self) -> tuple[Spacing, Spacing]:
        """Réglages effectifs sur u et sur v (un seul élément sur un axe non utilisé)."""
        single = Spacing()
        if self.kind is SeriesKind.GRID:
            return self.u, self.v
        if self.kind is SeriesKind.LINE:
            return (self.u, single) if self.direction is SeriesDirection.U else (single, self.v)
        return single, single

    @property
    def counts(self) -> tuple[int, int]:
        """Nombre d'éléments sur u et sur v."""
        first, second = self.spacings
        return first.count, second.count


def spread(spacing: Spacing, extent: float, bounds: tuple[float, float]) -> tuple[float, float]:
    """Centre du premier élément et pas d'une répartition (``step`` = 0) de ``spacing.count`` ≥ 2
    éléments sur un axe de ``extent`` mm. ``bounds`` : étendue d'un élément autour de son point
    de pose (bas ≤ 0 ≤ haut). Une marge non nulle place le centre de l'élément extrême ; une
    marge nulle laisse au bord la même matière qu'entre deux éléments."""
    low, high = bounds
    count, size = spacing.count, high - low
    first = spacing.margin_start if spacing.margin_start > 0 else -low
    last = extent - spacing.margin_end if spacing.margin_end > 0 else extent - high
    automatic = (spacing.margin_start <= 0) + (spacing.margin_end <= 0)
    if automatic == 0:
        return first, (last - first) / (count - 1)
    gap = (last - first - (count - 1) * size) / (count - 1 + automatic)
    if spacing.margin_start <= 0:
        first += gap
    return first, size + gap


def _axis_positions(
    anchor: Anchored, spacing: Spacing, extent: float, bounds: tuple[float, float]
) -> tuple[float, ...]:
    """Positions des éléments sur un axe de ``extent`` mm, dans l'ordre croissant des indices."""
    count = spacing.count
    if count == 1:
        return (anchor.resolve(extent),)
    if spacing.step > 0:
        step, first = spacing.step, anchor.resolve(extent)
        if anchor.reference is Anchor.CENTER:
            first -= step * (count - 1) / 2
        sign = anchor.direction
    else:
        first, step = spread(spacing, extent, bounds)
        sign = 1
    minimum = bounds[1] - bounds[0] + MIN_WEB_MM
    if step < minimum - _ROUNDING_MM:
        raise MachiningError(
            SERIES_STEP, {"step": mm_text(step, minimum), "minimum": mm_text(minimum)}
        )
    return tuple(first + sign * index * step for index in range(count))


def _centred(size: float) -> tuple[float, float]:
    return -size / 2, size / 2


def series_points(
    series: Series,
    anchors: tuple[Anchored, Anchored],
    extents: tuple[float, float],
    footprint: float | tuple[float, float],
    bounds: tuple[tuple[float, float], tuple[float, float]] | None = None,
) -> tuple[tuple[float, float], ...]:
    """Centres (u, v) des éléments : colonne par colonne dans chaque ligne, ligne après ligne.

    ``extents``  étendue de la face sur u et v ; ``footprint``  plus grand diamètre d'un élément,
    ou son encombrement sur u et sur v (l'entraxe doit laisser :data:`MIN_WEB_MM` de matière
    entre deux éléments) ; ``bounds``  étendue d'un élément autour de son point de pose sur u et
    sur v, pour une forme qui n'est pas posée par son centre (centrée sur ``footprint`` sinon).
    """
    spacing_u, spacing_v = series.spacings
    sizes = (footprint, footprint) if isinstance(footprint, float | int) else footprint
    bounds_u, bounds_v = bounds if bounds is not None else (_centred(sizes[0]), _centred(sizes[1]))
    columns = _axis_positions(anchors[0], spacing_u, extents[0], bounds_u)
    rows = _axis_positions(anchors[1], spacing_v, extents[1], bounds_v)
    return tuple((u, v) for v in rows for u in columns)


def series_steps(
    series: Series, extents: tuple[float, float] | None, footprint: float | None
) -> list[float]:
    """Pas de la série sur chaque axe utilisé par plus d'un élément. Celui d'une répartition se
    calcule avec ``extents`` (étendue de la face) et le diamètre ``footprint`` des éléments ; il
    est omis sans ``extents``, ou pour une marge automatique sans ``footprint``."""
    found = []
    for index, spacing in enumerate(series.spacings):
        if spacing.count < 2:
            continue
        if spacing.step > 0:
            found.append(spacing.step)
        elif extents is None:
            continue
        elif footprint is not None:
            found.append(spread(spacing, extents[index], _centred(footprint))[1])
        elif spacing.margin_start > 0 and spacing.margin_end > 0:
            found.append(spread(spacing, extents[index], (0.0, 0.0))[1])
    return found
