# SPDX-License-Identifier: LGPL-2.1-or-later
"""Seuils de la vérification de l'assemblage lus dans la configuration de l'atelier (ADR 0069)."""

from __future__ import annotations

from freecad.menuiserie.core.interference import InterferenceSettings
from freecad.menuiserie.features import settings as config

__all__ = ["configured_settings"]


def configured_settings() -> InterferenceSettings:
    """Seuils réglés dans l'atelier, relus à chaque vérification. Une valeur hors bornes ou
    illisible est déjà ramenée au défaut par le catalogue. Le cache des mesures n'est pas à vider
    quand un seuil change : sa signature contient la tolérance et le volume minimal, et les autres
    seuils ne servent qu'au classement."""
    values = config.settings()
    return InterferenceSettings(
        contact_tolerance_mm=float(values.value(config.CHECK_CONTACT_TOLERANCE)),
        min_collision_volume_mm3=float(values.value(config.CHECK_MIN_VOLUME)),
        min_contact_area_mm2=float(values.value(config.CHECK_MIN_CONTACT_AREA)),
        near_gap_mm=float(values.value(config.CHECK_NEAR_GAP)),
    )
