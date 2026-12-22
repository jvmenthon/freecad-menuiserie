# SPDX-License-Identifier: LGPL-2.1-or-later
"""Paires candidates par balayage et élagage (« sweep and prune ») sur les boîtes englobantes.

Les boîtes globales alignées sur les axes sont élargies de la tolérance ; on trie sur l'axe de
plus grande étendue et on ne compare que les boîtes dont les intervalles se recouvrent sur cet
axe : O(n log n + k) pour k paires candidates. Le résultat est un pré-filtre : l'appelant mesure
ensuite chaque paire.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping

from freecad.menuiserie.core.geometry import Box
from freecad.menuiserie.core.interference.model import PairKey, pair_key

__all__ = ["candidate_pairs"]

_Bounds = tuple[tuple[float, float, float], tuple[float, float, float]]


def _padded(box: Box, pad: float) -> _Bounds:
    low = tuple(box.lo(i) - pad for i in range(3))
    high = tuple(box.hi(i) + pad for i in range(3))
    return (low[0], low[1], low[2]), (high[0], high[1], high[2])


def _widest_axis(bounds: Collection[_Bounds]) -> int:
    """Axe sur lequel l'ensemble des boîtes s'étend le plus (X en cas d'égalité)."""
    spans = [max(b[1][i] for b in bounds) - min(b[0][i] for b in bounds) for i in range(3)]
    return spans.index(max(spans))


def _overlap_other_axes(first: _Bounds, second: _Bounds, axis: int) -> bool:
    return all(
        first[0][i] <= second[1][i] and second[0][i] <= first[1][i] for i in range(3) if i != axis
    )


def candidate_pairs(
    boxes: Mapping[str, Box],
    tolerance_mm: float,
    selection: Collection[str] | None = None,
) -> list[PairKey]:
    """Paires de pièces dont les boîtes, élargies de ``tolerance_mm``, se recouvrent.

    Paires canoniques (identifiants triés), triées, sans doublon. Avec ``selection``, seules les
    paires dont au moins une pièce y figure sont gardées (on vérifie une pièce contre tout le
    document) ; ``None`` : tout le document.
    """
    if not math.isfinite(tolerance_mm) or tolerance_mm < 0:
        raise ValueError("La tolérance est un nombre fini positif ou nul.")
    if len(boxes) < 2:
        return []
    bounds = {name: _padded(box, tolerance_mm) for name, box in boxes.items()}
    axis = _widest_axis(bounds.values())
    order = sorted(bounds, key=lambda name: (bounds[name][0][axis], name))
    chosen = None if selection is None else frozenset(selection)
    found: list[PairKey] = []
    for index, first in enumerate(order):
        reach = bounds[first][1][axis]
        for second in order[index + 1 :]:
            if bounds[second][0][axis] > reach:
                break
            if chosen is not None and first not in chosen and second not in chosen:
                continue
            if _overlap_other_axes(bounds[first], bounds[second], axis):
                found.append(pair_key(first, second))
    found.sort()
    return found
