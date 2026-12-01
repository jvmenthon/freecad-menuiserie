# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets cassés du panneau « Structure » (jv, 2026-12-01, maquette A), en lecture seule :
objet en erreur (assemblage dont les pièces ne se touchent plus, pièce dont la source est
refusée…) et pièce en bois dont le dessin a changé sans que ses assemblages aient été réparés.

Une ligne de pièce montre la pièce usinée à la place de sa brute : les deux sont lues. Une pièce
encore à recalculer n'est pas jugée (elle le sera au recalcul suivant).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.drawn_reference import is_modified, is_settled
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_part import blank_or_self
from freecad.menuiserie.features.shaped_part import is_shaped_part

__all__ = ["row_alerts"]

IN_ERROR: Final = QT_TRANSLATE_NOOP("Menuiserie", "« {label} » est en erreur.")
TO_REPAIR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le dessin de « {label} » a changé : ses assemblages sont à réparer."
)
REMEDY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« Réparer les assemblages » replace les pièces voisines."
)


def row_alerts(doc: Document, keys: Iterable[str]) -> dict[str, str]:
    """Message d'alerte de chaque ligne cassée parmi ``keys`` (noms d'objets de ``doc``). Le
    remède est ajouté aux objets en erreur quand une pièce en bois du document est à réparer."""
    objects = [obj for key in dict.fromkeys(keys) if key and (obj := doc.getObject(key))]
    errors = {obj.Name: text for obj in objects if (text := _error_of(obj))}
    repairs = {obj.Name: text for obj in objects if (text := _repair_of(obj))}
    if repairs:
        remedy = translated(REMEDY)
        errors = {name: f"{text}\n{remedy}" for name, text in errors.items()}
    return {**repairs, **errors}


def _error_of(obj: DocumentObject) -> str:
    """Message d'erreur de la ligne de ``obj`` (ou de sa brute), vide si rien n'est en erreur."""
    for candidate in dict.fromkeys((obj, blank_or_self(obj))):
        if "Invalid" in candidate.State:
            status = str(candidate.getStatusString() or "").strip()
            return status or translated(IN_ERROR, {"label": quoted_value(candidate.Label)})
    return ""


def _repair_of(obj: DocumentObject) -> str:
    """Message de la pièce en bois de la ligne de ``obj`` dont le dessin attend une réparation."""
    blank = blank_or_self(obj)
    if not is_shaped_part(blank) or not is_settled(blank) or not is_modified(blank):
        return ""
    return translated(TO_REPAIR, {"label": quoted_value(blank.Label)})
