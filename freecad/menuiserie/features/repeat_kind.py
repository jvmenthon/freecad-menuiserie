# SPDX-License-Identifier: LGPL-2.1-or-later
"""Prédicats de bas niveau de la répétition : « est une répétition », « est une copie liée »
(ADR 0081, audit du 2026-12-06, F2).

Les modules de bas niveau (épaisseurs, ensemble, pièces) ont besoin de ces deux questions sans
tirer :mod:`.repeat` (qui dépend d'eux) : le type du proxy est donc lu par son identifiant de
type figé (ADR 0043), sans importer la classe ``Repeat``.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.repeat_props import COPY_PROPERTY_NAMES

__all__ = ["REPEAT_TYPE", "is_copy", "is_repeat"]

REPEAT_TYPE: Final = "Menuiserie::Repeat"  # chemin figé (ADR 0043)


def is_repeat(obj: object) -> bool:
    """Vrai si ``obj`` est une répétition de l'atelier (faux pour un objet supprimé)."""
    try:
        proxy = getattr(obj, "Proxy", None)
    except ReferenceError:  # objet FreeCAD supprimé du document
        return False
    return getattr(proxy, "TYPE", None) == REPEAT_TYPE


def is_copy(obj: DocumentObject) -> bool:
    """Vrai si ``obj`` est une copie liée à une répétition."""
    return all(name in obj.PropertiesList for name in COPY_PROPERTY_NAMES) and is_repeat(obj.Repeat)
