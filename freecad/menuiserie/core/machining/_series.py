# SPDX-License-Identifier: LGPL-2.1-or-later
"""Séries d'un usinage : ligne, grille (spécification § 4.4, bornes § 10).

Une série répète l'usinage **dans le même objet**. Sur un axe de la face (u ou v), les éléments se
placent soit à un pas fixe depuis la cote ancrée, soit répartis entre deux marges :

- pas (``step`` > 0) : le premier élément est à la cote ancrée, les suivants s'en éloignent vers
  l'intérieur de la pièce (début et centre : sens de l'axe ; fin : sens inverse) ; pour une
  référence « centre », la série est centrée sur la cote ancrée ;
- répartition (``step`` = 0, comme « 0 = automatique » des autres paramètres) : ``count``
  éléments régulièrement répartis entre ``margin_start`` (depuis le début de l'axe) et
  ``margin_end`` (depuis la fin) ; la cote ancrée ne sert plus sur cet axe.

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
    """Réglage d'un axe : nombre d'éléments, pas (0 : répartis entre les marges) et marges."""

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


def _axis_positions(
    anchor: Anchored, spacing: Spacing, extent: float, footprint: float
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
        step = (extent - spacing.margin_start - spacing.margin_end) / (count - 1)
        first, sign = spacing.margin_start, 1
    minimum = footprint + MIN_WEB_MM
    if step < minimum - _ROUNDING_MM:
        raise MachiningError(
            SERIES_STEP, {"step": mm_text(step, minimum), "minimum": mm_text(minimum)}
        )
    return tuple(first + sign * index * step for index in range(count))


def series_points(
    series: Series,
    anchors: tuple[Anchored, Anchored],
    extents: tuple[float, float],
    footprint: float | tuple[float, float],
) -> tuple[tuple[float, float], ...]:
    """Centres (u, v) des éléments : colonne par colonne dans chaque ligne, ligne après ligne.

    ``extents``  étendue de la face sur u et v ; ``footprint``  plus grand diamètre d'un élément,
    ou son encombrement sur u et sur v (l'entraxe doit laisser :data:`MIN_WEB_MM` de matière
    entre deux éléments).
    """
    spacing_u, spacing_v = series.spacings
    sizes = (footprint, footprint) if isinstance(footprint, float | int) else footprint
    columns = _axis_positions(anchors[0], spacing_u, extents[0], sizes[0])
    rows = _axis_positions(anchors[1], spacing_v, extents[1], sizes[1])
    return tuple((u, v) for v in rows for u in columns)
