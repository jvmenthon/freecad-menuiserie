# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages des chants : clés et catalogue du groupe « Chants » (ADR 0031, 0069).

Ce module ne lit aucune préférence : il décrit seulement les réglages, que
:mod:`freecad.menuiserie.features.settings` réunit dans le catalogue de l'atelier.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.edges import BROKEN_EDGE_MM, EdgeFamily
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.settings_build import flag_setting, length_setting
from freecad.menuiserie.kit.config.catalog import Kind, Setting

__all__ = [
    "BROKEN_EDGE",
    "BROKEN_EDGE_SIZE",
    "EDGES",
    "EDGE_PROFILE",
    "EDGE_PROFILE_SIZE",
    "edge_settings",
]

# Clés (noms des paramètres FreeCAD, figés : une clé renommée perd la valeur de l'utilisateur).
BROKEN_EDGE: Final = "NewPartBrokenEdge"
BROKEN_EDGE_SIZE: Final = "NewPartBrokenEdgeSize"
EDGE_PROFILE: Final = "EdgeProfileFamily"
EDGE_PROFILE_SIZE: Final = "EdgeProfileSize"

EDGES: Final = QT_TRANSLATE_NOOP("Menuiserie", "Chants")

_MAX_EDGE_MM: Final = 100.0


def edge_settings() -> list[Setting]:
    """Arête cassée des pièces neuves et profil proposé par la finition des chants."""
    return [
        flag_setting(
            BROKEN_EDGE,
            False,
            QT_TRANSLATE_NOOP("Menuiserie", "Arête cassée sur les pièces neuves"),
            QT_TRANSLATE_NOOP(
                "Menuiserie", "Ajoute une arête cassée à toutes les arêtes d'une pièce neuve."
            ),
            EDGES,
        ),
        length_setting(
            BROKEN_EDGE_SIZE,
            BROKEN_EDGE_MM,
            QT_TRANSLATE_NOOP("Menuiserie", "Taille de l'arête cassée"),
            QT_TRANSLATE_NOOP("Menuiserie", "Rayon de l'arête cassée des pièces neuves."),
            EDGES,
            maximum=_MAX_EDGE_MM,
            remember_last=True,
        ),
        Setting(
            EDGE_PROFILE,
            Kind.CHOICE,
            EdgeFamily.ROUND.value,
            QT_TRANSLATE_NOOP("Menuiserie", "Profil proposé"),
            QT_TRANSLATE_NOOP(
                "Menuiserie", "Profil proposé à l'ouverture de la finition des chants."
            ),
            EDGES,
            choices=tuple(family.value for family in EdgeFamily),
            remember_last=True,
        ),
        length_setting(
            EDGE_PROFILE_SIZE,
            BROKEN_EDGE_MM,
            QT_TRANSLATE_NOOP("Menuiserie", "Taille du profil proposé"),
            QT_TRANSLATE_NOOP(
                "Menuiserie", "Cote proposée à l'ouverture de la finition des chants."
            ),
            EDGES,
            maximum=_MAX_EDGE_MM,
            remember_last=True,
        ),
    ]
