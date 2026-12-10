# SPDX-License-Identifier: LGPL-2.1-or-later
"""Recherche de la brute et de la pièce usinée d'une pièce (ADR 0006, ADR 0083).

Module feuille : il ne connaît pas la classe ``MachinedPart`` (il reconnaît son ``TYPE``), pour que
les modules des usinages puissent lire la brute d'une pièce sans importer la pièce usinée, qui les
importe elle-même. :mod:`freecad.menuiserie.features.machined_part` en ré-exporte les fonctions.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.shaped_part import is_timber

__all__ = [
    "MACHINED_TYPE",
    "NOT_A_PART",
    "blank_of",
    "blank_or_self",
    "is_machined_part",
    "machined_part_of",
]

MACHINED_TYPE: Final = "Menuiserie::MachinedPart"  # ``MachinedPart.TYPE`` (test d'égalité)
NOT_A_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est ni une pièce de bois, ni une pièce en bois, ni une pièce usinée.",
)


def is_machined_part(obj: object) -> bool:
    """Vrai si ``obj`` est une pièce usinée de l'atelier (faux pour un objet supprimé)."""
    try:
        proxy = getattr(obj, "Proxy", None)
    except ReferenceError:  # objet FreeCAD supprimé du document
        return False
    return getattr(proxy, "TYPE", None) == MACHINED_TYPE


def blank_of(obj: DocumentObject) -> DocumentObject:
    """Brute d'une pièce : la pièce de bois elle-même, ou la ``Base`` d'une pièce usinée.
    ``TypeError`` traduite pour tout autre objet."""
    if is_timber(obj):
        return obj
    if is_machined_part(obj) and is_timber(obj.Base):
        return obj.Base
    raise TypeError(translated(NOT_A_PART, {"label": quoted_value(getattr(obj, "Label", obj))}))


def blank_or_self(obj: DocumentObject) -> DocumentObject:
    """La ``Base`` de ``obj`` si c'est une pièce usinée qui en a une, sinon ``obj`` lui-même ;
    jamais d'erreur (sélection de l'interface : tout objet)."""
    base = getattr(obj, "Base", None) if is_machined_part(obj) else None
    return obj if base is None else base


def machined_part_of(blank: DocumentObject) -> DocumentObject | None:
    """Pièce usinée de la brute ``blank`` (d'après ``blank.InList``), ``None`` s'il n'y en a pas."""
    for parent in blank.InList:
        if is_machined_part(parent) and parent.Base == blank:
            return parent
    return None
