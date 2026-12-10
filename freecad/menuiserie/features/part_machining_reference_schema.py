# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie des références à une autre pièce ou à un
ensemble (lot U-b2, spécification § 5 bis) : ``Version`` 2 de l'usinage.

Quatre liens ``App::PropertyLinkSubGlobal`` (portée globale : l'ensemble référencé est rangé dans
un autre Std Part) vers la pièce brute ou l'ensemble référencé, avec le code de face local
(``"X+"``…) comme sous-élément, jamais un numéro de face (ADR 0056) ; deux jeux ; et le texte
``ReferenceCache`` qui garde la dernière valeur lue de chaque référence (une référence perdue garde
sa dernière valeur). Les noms des propriétés ne changent jamais (ADR 0003).
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Slot
from freecad.menuiserie.features.freecad_types import HIDDEN_READ_ONLY
from freecad.menuiserie.features.part_machining_cutout_schema import default_spec
from freecad.menuiserie.features.schema import DISTANCE, PropertySpec

__all__ = ["REFERENCE_PROPERTIES"]

LINK_SUB: Final = "App::PropertyLinkSubGlobal"
_GROUP: Final = "Références"

REFERENCE_PROPERTIES: Final = (
    PropertySpec(
        Slot.U.link_property,
        LINK_SUB,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce ou ensemble (et sa face, « X+ »…) sur laquelle se mesure la position sur le "
            "premier axe de la face ; vide : la position se mesure sur la face de la pièce.",
        ),
    ),
    PropertySpec(
        Slot.V.link_property,
        LINK_SUB,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce ou ensemble (et sa face, « X+ »…) sur laquelle se mesure la position sur le "
            "second axe de la face ; vide : la position se mesure sur la face de la pièce.",
        ),
    ),
    PropertySpec(
        Slot.LENGTH.link_property,
        LINK_SUB,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce ou ensemble dont l'étendue sur le premier axe de la face donne la longueur de "
            "la forme (plus le jeu) ; vide : la longueur est celle saisie.",
        ),
    ),
    PropertySpec(
        Slot.WIDTH.link_property,
        LINK_SUB,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pièce ou ensemble dont l'étendue sur le second axe de la face donne la largeur de "
            "la forme (plus le jeu) ; vide : la largeur est celle saisie.",
        ),
    ),
    default_spec(
        Slot.LENGTH.gap_property,
        DISTANCE,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Jeu ajouté à la longueur prise sur la pièce référencée (peut être < 0).",
        ),
    ),
    default_spec(
        Slot.WIDTH.gap_property,
        DISTANCE,
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Jeu ajouté à la largeur prise sur la pièce référencée (peut être < 0).",
        ),
    ),
    PropertySpec(
        "ReferenceCache",
        "App::PropertyString",
        _GROUP,
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Dernière valeur lue de chaque référence (JSON) : gardée si la pièce référencée est "
            "supprimée. Ne pas modifier.",
        ),
        default="",
        mode=HIDDEN_READ_ONLY,
    ),
)
