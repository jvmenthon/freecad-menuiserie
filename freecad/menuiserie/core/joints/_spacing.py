# SPDX-License-Identifier: LGPL-2.1-or-later
"""Répartition régulière de pièces rapportées (tourillons, mortaises) le long d'un contact."""

from __future__ import annotations

import math
from typing import Final

from freecad.menuiserie.core.geometry import JointError
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints._base import MAX_COUNT, mm_text
from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM, FLOAT_MARGIN

__all__ = [
    "EDGE_TOO_FAR",
    "MAX_DOWEL_COUNT",
    "check_edge_distance",
    "count_for",
    "positions",
    "spaced_count",
    "spacing_of",
]

MAX_DOWEL_COUNT: Final = MAX_COUNT  # nombre calculé, 50 au plus
EDGE_TOO_FAR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Distance au bord de {edge} mm trop grande pour un contact de {width} mm : {maximum} mm au "
    "plus (un seul tourillon ou une seule mortaise, au milieu).",
)


def check_edge_distance(width: float, edge: float) -> None:
    """Refuse une distance au bord saisie que même une pièce seule, au milieu du contact de
    ``width``, ne peut pas respecter. La distance saisie est un minimum : au-delà de la place
    pour deux pièces, une seule est mise au milieu, à ``width / 2`` des deux bords (audit des
    tests des assemblages, 2026-12-21)."""
    if edge > width / 2 + CONTACT_TOLERANCE_MM:
        text = {"edge": mm_text(edge), "width": mm_text(width), "maximum": mm_text(width / 2)}
        raise JointError(EDGE_TOO_FAR, text)


def spaced_count(span: float, ceiling: float, min_gap: float) -> int:
    """Nombre de pièces réparties sur ``span`` (du premier au dernier centre) : au moins 2,
    entraxe de ``ceiling`` au plus, ``MAX_DOWEL_COUNT`` au plus (l'entraxe dépasse alors
    ``ceiling`` sur un très long contact). 1 au milieu si ``span`` ne dépasse pas ``min_gap`` ;
    le nombre diminue tant que l'entraxe resterait inférieur ou égal à ``min_gap``."""
    if span <= min_gap:
        return 1
    count = min(MAX_DOWEL_COUNT, max(2, math.ceil(span / ceiling - FLOAT_MARGIN) + 1))
    while count > 1 and span / (count - 1) <= min_gap:
        count -= 1
    return count


def count_for(width: float, edge: float, size: float, max_spacing: float, default: float) -> int:
    """Nombre de pièces de ``size`` (le long du contact) sur ``width``, la première et la dernière
    à ``edge`` des bords, entre centres ``max_spacing`` au plus (0 : ``default``), jamais
    jointives (:func:`spaced_count`, tolérance de contact comprise)."""
    return spaced_count(width - 2 * edge, max_spacing or default, size + CONTACT_TOLERANCE_MM)


def positions(width: float, edge: float, count: int) -> tuple[float, ...]:
    """Positions régulières de ``count`` pièces de ``edge`` à ``width - edge`` (milieu pour une
    seule)."""
    if count == 1:
        return (width / 2,)
    step = (width - 2 * edge) / (count - 1)
    return tuple(edge + index * step for index in range(count))


def spacing_of(places: tuple[float, ...]) -> float:
    """Écart entre deux centres voisins de ``places`` (0 pour un seul)."""
    return places[1] - places[0] if len(places) > 1 else 0.0
