# SPDX-License-Identifier: LGPL-2.1-or-later
"""Étiquettes de cote écartées les unes des autres et des poignées, à l'écran (retour de jv du
2026-12-10 : « les labels se superposent »). Module privé, pur, en pixels.

Chaque étiquette part du milieu de sa ligne de cote ; si elle touche une étiquette déjà posée ou
une poignée, elle glisse le long de sa ligne (« la cote doit être dans l'axe », jv), un demi-pas à
la fois de part et d'autre, sans sortir de la vue (``bounds``, en pixels), et garde la première
place libre. Sans place libre, elle se pose au-delà d'un bout de sa ligne (celui qui touche le
moins, dans la vue si possible), puis passe devant les autres pour une nouvelle pose.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass, replace
from typing import Final, TypeVar

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._contour_edit import Dimension
from freecad.menuiserie.core.machining._contour_editor import GRAB_PX, LABEL_HALF_PX, Screen

__all__ = [
    "MAX_RESPREAD",
    "LabelSlot",
    "Rect",
    "default_label_size",
    "spread_dimensions",
    "spread_labels",
]

Key = TypeVar("Key", bound=Hashable)

GAP_PX: Final = 4.0  # écart minimal entre deux étiquettes, ou une étiquette et une poignée
MAX_STEPS: Final = 8  # pas essayés de chaque côté
MAX_RESPREAD: Final = 16  # nouvelles poses au plus quand une étiquette reste sans place libre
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


def _direction(along: Point2) -> Point2:
    """Direction unitaire de la ligne à l'écran ; verticale pour une cote sans ligne."""
    length = math.hypot(*along)
    if length < _SHORT_PX or not math.isfinite(length):
        return 0.0, 1.0
    return along[0] / length, along[1] / length


def _along_extent(slot: LabelSlot) -> float:
    """Taille de l'étiquette sur la direction de sa ligne (pixels)."""
    ux, uy = _direction(slot.along)
    return abs(ux) * slot.size[0] + abs(uy) * slot.size[1]


def _shifted(slot: LabelSlot, shift: float) -> Point2:
    """Milieu de l'étiquette ``slot`` décalé de ``shift`` pixels le long de sa ligne."""
    ux, uy = _direction(slot.along)
    return slot.at[0] + ux * shift, slot.at[1] + uy * shift


def _candidates(slot: LabelSlot) -> list[Point2]:
    step = _along_extent(slot) + GAP_PX
    found = [slot.at]
    for count in range(1, MAX_STEPS + 1):
        for sign in (1.0, -1.0):
            found.append(_shifted(slot, sign * count * step / 2))  # demi-pas : la plus proche
    return found


def _beyond_ends(slot: LabelSlot) -> list[Point2]:
    """Places au-delà de chaque bout de la ligne, l'étiquette collée au bout."""
    reach = math.hypot(*slot.along) / 2 + _along_extent(slot) / 2 + GAP_PX
    return [_shifted(slot, reach), _shifted(slot, -reach)]


def _inside(rect: Rect, bounds: Rect | None) -> bool:
    """Vrai si ``rect`` tient dans la vue ``bounds`` (toujours vrai sans vue connue)."""
    return bounds is None or (
        bounds[0] <= rect[0]
        and bounds[1] <= rect[1]
        and rect[2] <= bounds[2]
        and rect[3] <= bounds[3]
    )


def _hits(at: Point2, size: Point2, placed: Sequence[Rect]) -> int:
    rect = _rect(at, size)
    return sum(_touches(rect, other) for other in placed)


def _best_place(slot: LabelSlot, placed: list[Rect], bounds: Rect | None) -> tuple[Point2, int]:
    """Première place libre dans la vue ; sinon celle qui touche le moins, sur la ligne ou au-delà
    d'un de ses bouts (au-delà d'abord à égalité : la ligne reste lisible). Rend aussi le nombre
    de rectangles que l'étiquette y touche."""
    shown = [at for at in _candidates(slot) if _inside(_rect(at, slot.size), bounds)]
    for at in shown:
        if _hits(at, slot.size, placed) == 0:
            return at, 0
    beyond = [at for at in _beyond_ends(slot) if _inside(_rect(at, slot.size), bounds)]
    options = beyond + shown  # min garde le premier à égalité : au-delà d'abord
    if not options:
        return slot.at, _hits(slot.at, slot.size, placed)
    scored = [(_hits(at, slot.size, placed), index, at) for index, at in enumerate(options)]
    hits, _index, best = min(scored)
    return best, hits


def _spread_in_order(
    slots: Sequence[LabelSlot], handles: list[Rect], bounds: Rect | None
) -> tuple[dict[Hashable, Point2], list[Hashable]]:
    """Places des étiquettes posées dans l'ordre de ``slots``, et les clés de celles qui n'ont
    pas trouvé de place libre."""
    placed = list(handles)
    result: dict[Hashable, Point2] = {}
    crowded: list[Hashable] = []
    for slot in slots:
        if not all(math.isfinite(value) for value in (*slot.at, *slot.along, *slot.size)):
            result[slot.key] = slot.at
            continue
        best, hits = _best_place(slot, placed, bounds)
        if hits:
            crowded.append(slot.key)
        placed.append(_rect(best, slot.size))
        result[slot.key] = best
    return result, crowded


def _crowded_first(
    order: list[LabelSlot], crowded: list[Hashable], tried: set[tuple[Hashable, ...]]
) -> list[LabelSlot] | None:
    """``order`` avec la première étiquette sans place libre passée devant, dans un ordre pas
    encore essayé ; ``None`` s'il n'y en a pas."""
    for key in crowded:
        first = next(slot for slot in order if slot.key == key)
        moved = [first, *(slot for slot in order if slot is not first)]
        if tuple(slot.key for slot in moved) not in tried:
            return moved
    return None


def spread_labels(
    slots: Sequence[LabelSlot],
    obstacles: Sequence[tuple[Point2, float]] = (),
    bounds: Rect | None = None,
) -> dict[Hashable, Point2]:
    """Pixel du centre de chaque étiquette, posée dans l'ordre de ``slots`` (les premières gardent
    leur place tant que toutes en trouvent une) ; ``obstacles`` : poignées (pixel, demi-côté)
    que les étiquettes évitent ; ``bounds`` : la vue (gauche, bas, droite, haut), que les places
    essayées ne quittent pas.

    Une étiquette restée sans place libre passe devant les autres et la pose recommence (retour
    de jv du 2026-12-18 : la cote de largeur, posée d'abord au-dessus de la forme, cachait la
    cote du haut, qui n'a pas d'autre place sur sa ligne) ; la pose qui laisse le moins
    d'étiquettes sans place libre est gardée, la première à égalité. Au plus
    :data:`MAX_RESPREAD` nouvelles poses, chacune dans un ordre pas encore essayé."""
    handles: list[Rect] = [
        _rect(at, (2 * half, 2 * half))
        for at, half in obstacles
        if all(math.isfinite(value) for value in (*at, half))
    ]
    order = list(slots)
    best, crowded = _spread_in_order(order, handles, bounds)
    fewest = len(crowded)
    tried = {tuple(slot.key for slot in order)}
    for _round in range(min(len(order), MAX_RESPREAD)):
        moved = _crowded_first(order, crowded, tried)
        if moved is None:
            break
        order = moved
        tried.add(tuple(slot.key for slot in order))
        result, crowded = _spread_in_order(order, handles, bounds)
        if len(crowded) < fewest:
            best, fewest = result, len(crowded)
    return best


def spread_dimensions(
    dims: Sequence[tuple[Key, Dimension]],
    screen: Screen,
    size_of: Callable[[Key, str], Point2],
    handles: Sequence[Point2],
    bounds: Rect | None = None,
) -> tuple[tuple[Key, Dimension], ...]:
    """``dims`` dont les étiquettes sont écartées les unes des autres et des poignées
    ``handles`` (points de la face) à l'écran ``screen`` ; ``size_of`` : taille en pixels de
    l'étiquette d'une cote d'après sa clé et son texte ; ``bounds`` : la vue en pixels. Une
    étiquette qui ne bouge pas garde son milieu, comme celle dont la place ne se ramène pas sur
    la face (vue de chant)."""
    slots = []
    for key, dimension in dims:
        start, end = screen.to_screen(dimension.start), screen.to_screen(dimension.end)
        along = (end[0] - start[0], end[1] - start[1])
        at = screen.to_screen(dimension.middle)
        slots.append(LabelSlot(key, at, along, size_of(key, dimension.text)))
    obstacles = [(screen.to_screen(point), GRAB_PX) for point in handles]
    placed = spread_labels(slots, obstacles, bounds)
    result = []
    for slot, (key, dimension) in zip(slots, dims, strict=True):
        pixel = placed[key]
        moved = None if pixel == slot.at else screen.to_plane(pixel)
        result.append((key, dimension if moved is None else replace(dimension, at=moved)))
    return tuple(result)
