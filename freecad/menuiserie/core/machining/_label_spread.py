# SPDX-License-Identifier: LGPL-2.1-or-later
"""Étiquettes de cote écartées les unes des autres et des poignées, à l'écran (retour de jv du
2026-12-10 : « les labels se superposent »). Module privé, pur, en pixels.

Chaque étiquette part du milieu de sa ligne de cote ; si elle touche une étiquette déjà posée ou
une poignée, elle essaie, un pas à la fois, de s'écarter de sa ligne puis de glisser le long
d'elle, et garde la première place libre (ou celle qui touche le moins).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass, replace
from typing import Final, TypeVar

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._contour_edit import Dimension
from freecad.menuiserie.core.machining._contour_editor import GRAB_PX, LABEL_HALF_PX, Screen

__all__ = ["LabelSlot", "default_label_size", "spread_dimensions", "spread_labels"]

Key = TypeVar("Key", bound=Hashable)

GAP_PX: Final = 4.0  # écart minimal entre deux étiquettes, ou une étiquette et une poignée
MAX_STEPS: Final = 4  # pas essayés de chaque côté
_SHORT_PX: Final = 1e-6

Rect = tuple[float, float, float, float]  # gauche, bas, droite, haut


@dataclass(frozen=True)
class LabelSlot:
    """Étiquette à poser : clé, pixel du milieu de sa ligne de cote, direction de la ligne à
    l'écran (nulle pour une cote sans ligne), largeur et hauteur en pixels."""

    key: Hashable
    at: Point2
    along: Point2
    size: Point2


def default_label_size(_key: Hashable, _text: str) -> Point2:
    """Taille d'étiquette par défaut (pixels), sans vue qui la mesure."""
    return 2 * LABEL_HALF_PX[0], 2 * LABEL_HALF_PX[1]


def _rect(at: Point2, size: Point2) -> Rect:
    return (at[0] - size[0] / 2, at[1] - size[1] / 2, at[0] + size[0] / 2, at[1] + size[1] / 2)


def _touches(a: Rect, b: Rect) -> bool:
    return not (
        a[2] + GAP_PX <= b[0]
        or b[2] + GAP_PX <= a[0]
        or a[3] + GAP_PX <= b[1]
        or b[3] + GAP_PX <= a[1]
    )


def _directions(along: Point2) -> tuple[Point2, Point2]:
    """Écart hors de la ligne, puis glissement le long d'elle (unitaires, pixels)."""
    length = math.hypot(*along)
    if length < _SHORT_PX or not math.isfinite(length):
        return (0.0, 1.0), (1.0, 0.0)
    ux, uy = along[0] / length, along[1] / length
    return (-uy, ux), (ux, uy)


def _candidates(slot: LabelSlot) -> list[Point2]:
    across, along = _directions(slot.along)
    width, height = slot.size
    # un pas : la taille de l'étiquette dans la direction essayée, plus l'écart
    step_across = abs(across[0]) * width + abs(across[1]) * height + GAP_PX
    step_along = abs(along[0]) * width + abs(along[1]) * height + GAP_PX
    found = [slot.at]
    for count in range(1, MAX_STEPS + 1):
        for direction, step in ((across, step_across), (along, step_along)):
            for sign in (1.0, -1.0):
                shift = sign * count * step
                found.append((slot.at[0] + direction[0] * shift, slot.at[1] + direction[1] * shift))
    return found


def spread_labels(
    slots: Sequence[LabelSlot], obstacles: Sequence[tuple[Point2, float]] = ()
) -> dict[Hashable, Point2]:
    """Pixel du centre de chaque étiquette, dans l'ordre de ``slots`` (les premières gardent leur
    place) ; ``obstacles`` : poignées (pixel, demi-côté) que les étiquettes évitent."""
    placed: list[Rect] = [
        _rect(at, (2 * half, 2 * half))
        for at, half in obstacles
        if all(math.isfinite(value) for value in (*at, half))
    ]
    result: dict[Hashable, Point2] = {}
    for slot in slots:
        if not all(math.isfinite(value) for value in (*slot.at, *slot.along, *slot.size)):
            result[slot.key] = slot.at
            continue
        best, fewest = slot.at, -1
        for at in _candidates(slot):
            hits = sum(_touches(_rect(at, slot.size), other) for other in placed)
            if fewest < 0 or hits < fewest:
                best, fewest = at, hits
            if hits == 0:
                break
        placed.append(_rect(best, slot.size))
        result[slot.key] = best
    return result


def spread_dimensions(
    dims: Sequence[tuple[Key, Dimension]],
    screen: Screen,
    size_of: Callable[[Key, str], Point2],
    handles: Sequence[Point2],
) -> tuple[tuple[Key, Dimension], ...]:
    """``dims`` dont les étiquettes sont écartées les unes des autres et des poignées
    ``handles`` (points de la face) à l'écran ``screen`` ; ``size_of`` : taille en pixels de
    l'étiquette d'une cote d'après sa clé et son texte. Une étiquette qui ne bouge pas garde
    son milieu, comme celle dont la place ne se ramène pas sur la face (vue de chant)."""
    slots = []
    for key, dimension in dims:
        start, end = screen.to_screen(dimension.start), screen.to_screen(dimension.end)
        along = (end[0] - start[0], end[1] - start[1])
        at = screen.to_screen(dimension.middle)
        slots.append(LabelSlot(key, at, along, size_of(key, dimension.text)))
    obstacles = [(screen.to_screen(point), GRAB_PX) for point in handles]
    placed = spread_labels(slots, obstacles)
    result = []
    for slot, (key, dimension) in zip(slots, dims, strict=True):
        pixel = placed[key]
        moved = None if pixel == slot.at else screen.to_plane(pixel)
        result.append((key, dimension if moved is None else replace(dimension, at=moved)))
    return tuple(result)
