# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes libres d'un usinage dans le document (lot C-b de l'issue #317, ADR 0088) : lecture de
``FreeDimensions``, état « entièrement contraint » ou « sous-contraint » et écriture de la liste.

Les règles (quelles cotes comptent par famille, ce qui libère ou fixe une cote) sont dans
``core/machining/constraint.py`` ; ce module y ajoute ce que seul le document sait : une cote
pilotée par une expression ou qui suit une autre pièce n'est jamais libre, et une découpe par
esquisse prend l'état de son esquisse (``FullyConstrained`` du Sketcher). Information seule : le
calcul de la pièce n'en dépend jamais, rien ici ne lève pour un usinage mal formé.
"""

from __future__ import annotations

from collections.abc import Iterable

from freecad.menuiserie.core.machining.constraint import (
    FREE_PROPERTY,
    Constraint,
    constraint_of,
)
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.part_machining import read_values
from freecad.menuiserie.features.part_machining_refs import active_slots
from freecad.menuiserie.features.part_machining_relative import RELATIVE_SLOTS

__all__ = [
    "constraint_of_machining",
    "sketch_fully_constrained",
    "stored_free",
    "write_free",
]


def stored_free(machining: DocumentObject) -> list[str]:
    """Noms enregistrés dans ``FreeDimensions`` (vide pour un usinage d'avant la version 6)."""
    if FREE_PROPERTY not in machining.PropertiesList:
        return []
    return [str(name) for name in getattr(machining, FREE_PROPERTY)]


def write_free(machining: DocumentObject, names: Iterable[str]) -> None:
    """``FreeDimensions`` remplacée par ``names`` (sans doublon), seulement si elle change : un
    recalcul inutile n'est pas déclenché. Sans transaction ni recalcul."""
    wanted = list(dict.fromkeys(names))
    if FREE_PROPERTY in machining.PropertiesList and stored_free(machining) != wanted:
        setattr(machining, FREE_PROPERTY, wanted)


def sketch_fully_constrained(machining: DocumentObject) -> bool | None:
    """``FullyConstrained`` de l'esquisse liée à ``machining`` (propriété du Sketcher mise à jour
    à chaque résolution) ; ``None`` sans esquisse ou si FreeCAD ne la fournit pas (repli : aucune
    alerte, on ne devine pas l'état du Sketcher)."""
    sketch = getattr(machining, "Sketch", None)
    if sketch is None or "FullyConstrained" not in sketch.PropertiesList:
        return None
    return bool(sketch.FullyConstrained)


def _pinned(machining: DocumentObject, names: Iterable[str]) -> set[str]:
    """Cotes de ``names`` que rien ne laisse libres : pilotées par une expression, ou (position,
    longueur, largeur de la forme) qui suivent une autre pièce."""
    expressed = expressions_of(machining)
    slots = active_slots(machining)
    return {
        name
        for name in names
        if name in expressed or (name in RELATIVE_SLOTS and RELATIVE_SLOTS[name] in slots)
    }


def constraint_of_machining(machining: DocumentObject) -> Constraint:
    """État de l'usinage ``machining`` : cotes libres (celles de ``FreeDimensions`` qui comptent
    pour sa famille, hors expression et référence) et, pour une découpe par esquisse, état de
    l'esquisse. Une empreinte est toujours contrainte."""
    values = read_values(machining)
    stored = stored_free(machining)
    return constraint_of(
        values, stored, _pinned(machining, stored), sketch_fully_constrained(machining)
    )
