# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages de la vérification de l'assemblage : clés et catalogue du groupe « Vérification »
(ADR 0069 et 0085).

Ce module ne lit aucune préférence : il décrit seulement les réglages, que
:mod:`freecad.menuiserie.features.settings` réunit dans le catalogue de l'atelier. Ils sont rangés
dans les réglages avancés : les valeurs par défaut suffisent. Ils sont relus à chaque vérification
par :mod:`freecad.menuiserie.features.interference_settings`, pendant de ce module à la lecture
(il en fait un :class:`~freecad.menuiserie.core.interference.InterferenceSettings`) : toute clé
ajoutée ici s'y lit aussi.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference.settings import (
    DEFAULT_MIN_COLLISION_VOLUME_MM3,
    DEFAULT_NEAR_GAP_MM,
)
from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM, MIN_CONTACT_AREA_MM2
from freecad.menuiserie.features.settings_build import MM
from freecad.menuiserie.kit.config.catalog import Kind, Setting

__all__ = [
    "CHECK",
    "CHECK_CONTACT_TOLERANCE",
    "CHECK_MIN_CONTACT_AREA",
    "CHECK_MIN_VOLUME",
    "CHECK_NEAR_GAP",
    "interference_settings",
]

# Clés (noms des paramètres FreeCAD, figés : une clé renommée perd la valeur de l'utilisateur).
CHECK_CONTACT_TOLERANCE: Final = "CheckContactTolerance"
CHECK_MIN_VOLUME: Final = "CheckMinCollisionVolume"
CHECK_MIN_CONTACT_AREA: Final = "CheckMinContactArea"
CHECK_NEAR_GAP: Final = "CheckNearGap"

CHECK: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérification de l'assemblage")

_MM3: Final = QT_TRANSLATE_NOOP("Menuiserie", "mm³")
_MM2: Final = QT_TRANSLATE_NOOP("Menuiserie", "mm²")

# Bornes : sous le minimum le seuil ne distingue plus rien (arrondis de calcul), au-dessus il
# masquerait de vraies collisions ou rapprocherait des pièces sans rapport.
_TOLERANCE_RANGE_MM: Final = (0.001, 1.0)
_VOLUME_RANGE_MM3: Final = (0.001, 1000.0)
_AREA_RANGE_MM2: Final = (0.01, 10000.0)
_NEAR_GAP_RANGE_MM: Final = (1.0, 1000.0)


def _setting(
    key: str,
    default: float,
    label: str,
    tooltip: str,
    unit: str,
    bounds: tuple[float, float],
) -> Setting:
    return Setting(
        key,
        Kind.FLOAT,
        default,
        label,
        tooltip,
        CHECK,
        unit=unit,
        minimum=bounds[0],
        maximum=bounds[1],
        advanced=True,
    )


def interference_settings() -> list[Setting]:
    """Seuils de « Vérifier l'assemblage » : tolérance de contact, volume minimal de collision,
    surface minimale de contact et écart de « Rapprocher »."""
    return [
        _setting(
            CHECK_CONTACT_TOLERANCE,
            CONTACT_TOLERANCE_MM,
            QT_TRANSLATE_NOOP("Menuiserie", "Tolérance de contact"),
            QT_TRANSLATE_NOOP(
                "Menuiserie",
                "Écart sous lequel deux pièces se touchent ; épaisseur minimale d'une collision.",
            ),
            MM,
            _TOLERANCE_RANGE_MM,
        ),
        _setting(
            CHECK_MIN_VOLUME,
            DEFAULT_MIN_COLLISION_VOLUME_MM3,
            QT_TRANSLATE_NOOP("Menuiserie", "Volume minimal d'une collision"),
            QT_TRANSLATE_NOOP(
                "Menuiserie", "Un volume commun plus petit n'est pas signalé comme une collision."
            ),
            _MM3,
            _VOLUME_RANGE_MM3,
        ),
        _setting(
            CHECK_MIN_CONTACT_AREA,
            MIN_CONTACT_AREA_MM2,
            QT_TRANSLATE_NOOP("Menuiserie", "Surface minimale d'un contact"),
            QT_TRANSLATE_NOOP(
                "Menuiserie", "Un contact par une surface plus petite (arête, point) est ignoré."
            ),
            _MM2,
            _AREA_RANGE_MM2,
        ),
        _setting(
            CHECK_NEAR_GAP,
            DEFAULT_NEAR_GAP_MM,
            QT_TRANSLATE_NOOP("Menuiserie", "Écart maximal pour « Rapprocher »"),
            QT_TRANSLATE_NOOP(
                "Menuiserie",
                "Une pièce dans le vide n'est proposée au rapprochement qu'à cet écart ou moins.",
            ),
            MM,
            _NEAR_GAP_RANGE_MM,
        ),
    ]
