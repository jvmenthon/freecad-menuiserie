# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôle léger, en lecture seule, de ce que la réparation des assemblages aurait à faire (ADR
0074, spécification « Réparer les assemblages », § 7) : pièces en bois dont le dessin a changé,
clé de mémoire des propositions refusées, compensation seule d'une pièce sans assemblage.

Sert à la commande (grisée si rien n'est à réparer) et à l'observateur de l'interface ; ne lit
que ``DrawnBounds``, ``SourceBounds`` et l'état des pièces : jamais leur source, jamais d'écriture.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from freecad.menuiserie.core.drawn_bounds import Bounds
from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM
from freecad.menuiserie.features.drawn_bounds_store import read_bounds
from freecad.menuiserie.features.drawn_reference import (
    DRAWN_BOUNDS,
    reference_owner,
    reference_state,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair_model import RepairPlan
from freecad.menuiserie.features.machined_part import blank_or_self
from freecad.menuiserie.features.shaped_part import is_shaped_part

__all__ = [
    "DrawingKey",
    "compensation_only",
    "drawing_key",
    "is_settled",
    "modified_parts",
    "scope_of",
]

DrawingKey = tuple[str, str, Bounds]  # (document, Name de la pièce, DrawnBounds)
_UNSETTLED: Final = ("Touched", "Invalid", "Recompute", "Recompute2")


def is_settled(part: DocumentObject) -> bool:
    """Vrai si ``part`` n'est ni à recalculer (``Touched``), ni invalide, ni en cours de recalcul :
    son encombrement dessiné est celui de sa source. Faux pour un objet supprimé."""
    try:
        return not any(state in part.State for state in _UNSETTLED)
    except (ReferenceError, RuntimeError):
        return False


def modified_parts(
    parts: Iterable[DocumentObject], *, settled_only: bool = True
) -> list[DocumentObject]:
    """Pièces en bois modifiées parmi ``parts`` (pièce porteuse de la référence : la source pour
    une copie liée de répétition), une fois chacune, par ``Name``. Une pièce encore à recalculer
    est ignorée jusqu'au recalcul suivant (sauf si ``settled_only`` est faux), ainsi que celle
    dont la référence est à initialiser."""
    found: dict[tuple[str, str], DocumentObject] = {}
    for part in parts:
        if not is_shaped_part(part):
            continue
        owner = reference_owner(part)
        if settled_only and not (is_settled(part) and is_settled(owner)):
            continue
        state = reference_state(owner)
        if state is not None and state.modified(CONTACT_TOLERANCE_MM):
            found[(owner.Document.Name, owner.Name)] = owner
    return [found[key] for key in sorted(found)]


def drawing_key(part: DocumentObject) -> DrawingKey | None:
    """Clé d'un dessin proposé : (document, ``Name``, ``DrawnBounds``), ``None`` si l'encombrement
    est absent. Un refus est mémorisé par cette clé : le même dessin n'est pas reproposé, un autre
    l'est."""
    drawn = read_bounds(part, DRAWN_BOUNDS)
    return None if drawn is None else (part.Document.Name, part.Name, drawn)


def scope_of(selection: Iterable[DocumentObject], doc: object) -> list[DocumentObject]:
    """Pièces à contrôler : les pièces en bois de ``selection`` (pièce usinée comprise : on lit sa
    brute) ; toutes celles de ``doc`` si la sélection n'en contient aucune."""
    chosen = [blank_or_self(obj) for obj in selection]
    found = [obj for obj in chosen if is_shaped_part(obj)]
    if found:
        return found
    return [obj for obj in getattr(doc, "Objects", []) if is_shaped_part(obj)]


def compensation_only(plan: RepairPlan) -> bool:
    """Vrai si ``plan`` n'a rien à demander : chaque groupe est une pièce modifiée sans assemblage,
    sans conflit ni choix (la compensation seule est appliquée sans panneau, jv 2026-11-29)."""
    return bool(plan.groups) and all(
        not group.joints and not group.conflicts and not group.choice_required
        for group in plan.groups
    )
