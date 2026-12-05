# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille initiale d'une nouvelle pièce limitée par les collisions : géométrie pure.

La pièce créée garde ses cotes par défaut tant qu'elle ne chevauche aucune autre pièce ; sinon
chaque cote, dans l'ordre longueur, largeur, épaisseur, est ramenée à la plus grande valeur
entière (en mm) sans chevauchement. Une pièce déjà chevauchée quand la cote est à son minimum
(pièce posée au même endroit, montant traversé au départ) n'arrête pas cette cote : la pièce
s'arrête à la pièce suivante qu'elle rencontre. Aucun import de FreeCAD ni de Qt.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Literal

from freecad.menuiserie.core._validation import MIN_DIMENSION_MM
from freecad.menuiserie.core.part_model import Dimensions

__all__ = ["Axis", "DimensionsHits", "limit_dimensions"]

DimensionsHits = Callable[[Dimensions], frozenset[int]]
"""Numéros des pièces que chevauche la pièce de ces cotes, posée comme la création la pose."""

Axis = Literal["length", "width", "thickness"]
_ALL_AXES: tuple[Axis, ...] = ("length", "width", "thickness")


def limit_dimensions(
    dimensions: Dimensions, hits: DimensionsHits, axes: Sequence[Axis] | None = None
) -> Dimensions:
    """``dimensions`` ramenées au jeu libre : inchangées si la pièce ne chevauche rien. Seules
    les cotes ``axes`` (dans cet ordre) sont limitées ; les autres sont gardées."""
    current = dimensions
    for axis in _ALL_AXES if axes is None else axes:
        if not hits(current):
            break
        current = _limited(current, axis, hits)
    return current


def _limited(dimensions: Dimensions, axis: Axis, hits: DimensionsHits) -> Dimensions:
    """Cote ``axis`` ramenée à la plus grande valeur libre (plus grande valeur entière, ou la
    valeur minimale si aucune ne l'est), sans compter les pièces déjà chevauchées à la valeur
    minimale. Inchangée si rien d'autre ne la gêne."""
    low, high = MIN_DIMENSION_MM, float(getattr(dimensions, axis))
    already = hits(replace(dimensions, **{axis: low}))

    def is_free(value: float) -> bool:
        return not hits(replace(dimensions, **{axis: value})) - already

    if is_free(high):
        return dimensions
    while high - low > 1.0:
        middle = float(int((low + high) / 2))
        if middle <= low:
            break
        if is_free(middle):
            low = middle
        else:
            high = middle
    return replace(dimensions, **{axis: low})
