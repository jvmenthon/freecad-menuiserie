# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages de la vérification des collisions et des contacts (ADR 0085, spécification #307)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM

__all__ = [
    "DEFAULT_MIN_COLLISION_VOLUME_MM3",
    "DEFAULT_MIN_CONTACT_AREA_MM2",
    "DEFAULT_NEAR_GAP_MM",
    "InterferenceSettings",
]

DEFAULT_MIN_COLLISION_VOLUME_MM3: Final = 1.0  # en dessous, le volume commun est un arrondi
DEFAULT_MIN_CONTACT_AREA_MM2: Final = 100.0  # en dessous, le contact est une arête ou un point
DEFAULT_NEAR_GAP_MM: Final = 20.0  # au-delà, une pièce écartée l'est volontairement


def _require(name: str, value: float, *, strictly_positive: bool) -> None:
    """Refuse une valeur non finie, négative (ou nulle si ``strictly_positive``)."""
    if not math.isfinite(value) or value < 0 or (strictly_positive and value == 0):
        sens = "strictement positive" if strictly_positive else "positive ou nulle"
        raise ValueError(f"{name} doit être un nombre fini {sens} (reçu : {value!r}).")


@dataclass(frozen=True)
class InterferenceSettings:
    """Seuils de la vérification, en mm, mm² et mm³.

    ``contact_tolerance_mm`` : écart sous lequel deux formes se touchent, et plus petite
    dimension au-dessus de laquelle un volume commun est une vraie collision ;
    ``min_collision_volume_mm3`` : volume commun minimal d'une collision ;
    ``min_contact_area_mm2`` : surface minimale d'un contact (arête et point ignorés) ;
    ``near_gap_mm`` : écart sous lequel une pièce dans le vide est « rapprochable ».
    """

    contact_tolerance_mm: float = CONTACT_TOLERANCE_MM
    min_collision_volume_mm3: float = DEFAULT_MIN_COLLISION_VOLUME_MM3
    min_contact_area_mm2: float = DEFAULT_MIN_CONTACT_AREA_MM2
    near_gap_mm: float = DEFAULT_NEAR_GAP_MM

    def __post_init__(self) -> None:
        _require("La tolérance de contact", self.contact_tolerance_mm, strictly_positive=True)
        _require(
            "Le volume minimal de collision", self.min_collision_volume_mm3, strictly_positive=False
        )
        _require(
            "La surface minimale de contact", self.min_contact_area_mm2, strictly_positive=False
        )
        _require("L'écart de rapprochement", self.near_gap_mm, strictly_positive=False)
