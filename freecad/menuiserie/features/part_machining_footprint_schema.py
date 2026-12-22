# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie de l'empreinte de pièces traversantes (lot U-i,
spécification § 5 bis) : ``Version`` 3 de l'usinage.

``ThroughParts`` est un ``App::PropertyLinkListGlobal`` vers les pièces **brutes** traversantes
(jamais leur pièce usinée : si deux pièces s'empreintent l'une l'autre, ce serait une boucle). Une
liste, parce qu'une empreinte peut avoir plusieurs pièces traversantes (jv, 2026-12-09) ; globale,
comme les références du lot U-b2, pour qu'une pièce rangée dans un autre Std Part reste liée sans
« Links go out of the allowed scope ». ``FootprintGap`` est le jeu tout autour. ``ThroughCount``
garde le nombre de pièces traversantes posées : FreeCAD retire de la liste une pièce supprimée, ce
nombre seul permet d'avertir qu'elle manque. Les noms des propriétés ne changent jamais (ADR 0003).
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import HIDDEN_READ_ONLY
from freecad.menuiserie.features.part_machining_cutout_schema import default_spec
from freecad.menuiserie.features.schema import DISTANCE, PropertySpec

__all__ = ["FOOTPRINT_PROPERTIES", "THROUGH_COUNT", "THROUGH_PARTS"]

THROUGH_PARTS: Final = "ThroughParts"
THROUGH_COUNT: Final = "ThroughCount"
_GROUP: Final = "Empreinte"

FOOTPRINT_PROPERTIES: Final = (
    PropertySpec(
        THROUGH_PARTS,
        "App::PropertyLinkListGlobal",
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièces traversantes (pièces de bois brutes) dont l'empreinte est découpée dans la "
            "pièce ; l'empreinte suit leur position et leurs cotes.",
        ),
    ),
    default_spec(
        "FootprintGap",
        DISTANCE,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property", "Jeu laissé tout autour de chaque pièce traversante (0,5 mm)."
        ),
    ),
    PropertySpec(
        THROUGH_COUNT,
        "App::PropertyInteger",
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Nombre de pièces traversantes posées : si la liste en compte moins, l'une a été "
            "supprimée (avertissement). Ne pas modifier.",
        ),
        default=0,
        mode=HIDDEN_READ_ONLY,
    ),
)
