# SPDX-License-Identifier: LGPL-2.1-or-later
"""Classement d'une paire de pièces d'après des mesures géométriques (seuils de la spécification).

Collision : volume commun > ``min_collision_volume_mm3`` ET plus petite dimension de ce volume >
tolérance. Contact : pas de collision, distance <= tolérance ET surface >= ``min_contact_area_mm2``
(arête et point ignorés). Un jeu (distance > tolérance) n'est ni l'un ni l'autre.
"""

from __future__ import annotations

from enum import Enum

from freecad.menuiserie.core.interference.model import (
    Nature,
    PairFinding,
    PairMeasures,
    pair_key,
)
from freecad.menuiserie.core.interference.settings import InterferenceSettings

__all__ = ["Relation", "classify_pair", "relation_of"]


class Relation(Enum):
    """Position relative de deux pièces, indépendamment des assemblages."""

    NONE = "none"
    CONTACT = "contact"
    COLLISION = "collision"


def relation_of(measures: PairMeasures, settings: InterferenceSettings) -> Relation:
    """Collision, contact ou rien pour ``measures`` (sert aussi à bâtir le graphe des liaisons)."""
    tolerance = settings.contact_tolerance_mm
    if (
        measures.common_volume_mm3 > settings.min_collision_volume_mm3
        and min(measures.common_dimensions_mm) > tolerance
    ):
        return Relation.COLLISION
    if (
        measures.distance_mm <= tolerance
        and measures.contact_area_mm2 >= settings.min_contact_area_mm2
    ):
        return Relation.CONTACT
    return Relation.NONE


def classify_pair(
    part_a: str, part_b: str, measures: PairMeasures, settings: InterferenceSettings
) -> PairFinding | None:
    """Ligne du rapport pour la paire, ou ``None`` si rien n'est à signaler.

    Collision sans assemblage : ``COLLISION`` ; avec assemblage : ``COLLISION_DESPITE_JOINT``
    (``repair`` si défait) ; contact non déclaré : ``UNJOINED_CONTACT`` ; contact déclaré, jeu,
    arête ou point : rien.
    """
    relation = relation_of(measures, settings)
    first, second = pair_key(part_a, part_b)
    if relation is Relation.COLLISION:
        nature = Nature.COLLISION_DESPITE_JOINT if measures.joined else Nature.COLLISION
        return PairFinding(first, second, nature, measures, repair=measures.undone)
    if relation is Relation.CONTACT and not measures.joined:
        return PairFinding(first, second, Nature.UNJOINED_CONTACT, measures)
    return None
