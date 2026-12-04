# SPDX-License-Identifier: LGPL-2.1-or-later
"""Copie proposée à l'ouverture de « Répéter » (jv, 2026-12-04).

Tant qu'aucune butée n'est choisie, le panneau propose une copie parallèle à l'original, à une
distance réglable (800 mm par défaut), le long de l'axe où les pièces sont le plus minces (leur
épaisseur) : deux côtés de caisson, deux étagères.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from freecad.menuiserie.core.repeat._model import AxisRepeat, RepeatAxis

__all__ = ["DEFAULT_COPY_DISTANCE_MM", "opening_line", "parallel_axis"]

DEFAULT_COPY_DISTANCE_MM: Final = 800.0
_ORDER: Final = (RepeatAxis.X, RepeatAxis.Y, RepeatAxis.Z)


def parallel_axis(extents: Mapping[RepeatAxis, float]) -> RepeatAxis:
    """Axe de la plus petite cote des pièces (leur épaisseur) ; à égalité, X puis Y puis Z. X si
    aucune cote n'est connue."""
    known = [axis for axis in _ORDER if axis in extents]
    if not known:
        return RepeatAxis.X
    return min(known, key=lambda axis: extents[axis])


def opening_line(axis: RepeatAxis, extent: float, distance: float) -> AxisRepeat:
    """Ligne « nombre sur une longueur » de la copie proposée : 2 éléments, la copie à
    ``distance`` de l'original (d'une face à la même face). La longueur compte la cote
    ``extent`` des pièces, déduite par défaut : le pas calculé vaut ``distance``."""
    span = round(distance + extent, 6)
    return AxisRepeat(axis, 2, round(distance, 6), span)
