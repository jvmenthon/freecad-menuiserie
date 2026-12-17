# SPDX-License-Identifier: LGPL-2.1-or-later
"""Chemin rapide sans OCC de la vérification : deux planches brutes sans usinage (ADR 0085).

Deux pièces de bois brutes d'équerre l'une par rapport à l'autre sont des boîtes : leur position
relative est exacte avec ``core.contact.relation`` (contact, chevauchement, écart), sans aucune
opération booléenne. Les mesures rendues sont celles que donnerait le calcul OCC sur les mêmes
formes (volume commun, distance, surface de contact). Pièces en biais : ``None``, l'appelant
passe par OCC.
"""

from __future__ import annotations

import math

from freecad.menuiserie.core.contact import Contact, Overlap, relation
from freecad.menuiserie.core.geometry import (
    PlacedBlock,
    is_square,
    moved_box,
    relative_transform,
)
from freecad.menuiserie.core.interference.model import PairMeasures

__all__ = ["block_distance", "block_measures"]


def block_distance(first: PlacedBlock, second: PlacedBlock) -> float | None:
    """Distance minimale entre deux planches d'équerre (0 si elles se touchent ou se
    chevauchent), ``None`` si elles sont en biais."""
    if not is_square(first, second):
        return None
    host_box = first.local_box()
    guest_box = moved_box(second.local_box(), relative_transform(first, second))
    gaps = [
        max(0.0, max(host_box.lo(i), guest_box.lo(i)) - min(host_box.hi(i), guest_box.hi(i)))
        for i in range(3)
    ]
    return math.sqrt(sum(gap * gap for gap in gaps))


def block_measures(first: PlacedBlock, second: PlacedBlock) -> PairMeasures | None:
    """Mesures géométriques de la paire (sans assemblage), ``None`` si les planches sont en biais.

    Chevauchement : volume et dimensions du volume commun ; contact par une face : surface ;
    sinon la distance (arête et point : surface nulle). Le volume commun d'un contact (recouvrement
    inférieur à la tolérance) n'est pas mesuré : il ne peut pas être une collision.
    """
    distance = block_distance(first, second)
    if distance is None:
        return None
    found = relation(first, second)
    if isinstance(found, Overlap):
        sizes = (found.common.size(0), found.common.size(1), found.common.size(2))
        return PairMeasures(math.prod(sizes), sizes, distance)
    if isinstance(found, Contact):
        sides = sorted(found.rectangle.size(i) for i in range(3))
        return PairMeasures(distance_mm=distance, contact_area_mm2=sides[1] * sides[2])
    return PairMeasures(distance_mm=distance)
