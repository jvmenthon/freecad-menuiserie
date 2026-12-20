# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes fixées d'un usinage dans le document (lot C-b de l'issue #317, ADR 0088) : lecture de
``FixedDimensions``, état « entièrement contraint » ou « sous-contraint », écriture de la liste et
libération d'une cote (cadenas ouvert).

Les règles (quelles cotes comptent par famille, ce qui fixe une cote) sont dans
``core/machining/constraint.py`` ; ce module y ajoute ce que seul le document sait : une cote
pilotée par une expression ou qui suit une autre pièce est toujours fixée, et une découpe par
esquisse prend l'état de son esquisse (``FullyConstrained`` du Sketcher). Information seule : le
calcul de la pièce n'en dépend jamais, rien ici ne lève pour un usinage mal formé.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining.axis_rule import OPPOSITE_PROPERTIES
from freecad.menuiserie.core.machining.constraint import (
    FIXED_PROPERTY,
    Constraint,
    constraint_of,
)
from freecad.menuiserie.core.machining.relative import (
    SIZE_PROPERTIES,
    SizeExpression,
    is_size_expression,
    size_expression_text,
)
from freecad.menuiserie.features.freecad_types import (
    DocumentObject,
    expression_of,
    expressions_of,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.part_machining import read_values
from freecad.menuiserie.features.part_machining_refs import active_slots, reference_of
from freecad.menuiserie.features.part_machining_relative import RELATIVE_SLOTS

__all__ = [
    "clear_size_expression",
    "constraint_of_machining",
    "release_dimensions",
    "set_size_expression",
    "sketch_fully_constrained",
    "stored_fixed",
    "write_fixed",
]

_NO_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage sans pièce : une taille calculée a besoin de sa pièce de bois."
)
_LINKED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Cote liée à {piece} : détacher la référence pour la libérer."
)
_LINKED_LOST: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Cote liée à une autre pièce : détacher la référence pour la libérer."
)


def stored_fixed(machining: DocumentObject) -> list[str]:
    """Noms enregistrés dans ``FixedDimensions`` (vide pour un usinage d'avant la version 6)."""
    if FIXED_PROPERTY not in machining.PropertiesList:
        return []
    return [str(name) for name in getattr(machining, FIXED_PROPERTY)]


def write_fixed(machining: DocumentObject, names: Iterable[str]) -> None:
    """``FixedDimensions`` remplacée par ``names`` (sans doublon), seulement si elle change : un
    recalcul inutile n'est pas déclenché. Sans transaction ni recalcul."""
    wanted = list(dict.fromkeys(names))
    if FIXED_PROPERTY in machining.PropertiesList and stored_fixed(machining) != wanted:
        setattr(machining, FIXED_PROPERTY, wanted)


def sketch_fully_constrained(machining: DocumentObject) -> bool | None:
    """``FullyConstrained`` de l'esquisse liée à ``machining`` (propriété du Sketcher mise à jour
    à chaque résolution) ; ``None`` sans esquisse ou si FreeCAD ne la fournit pas (repli : aucune
    alerte, on ne devine pas l'état du Sketcher)."""
    sketch = getattr(machining, "Sketch", None)
    if sketch is None or "FullyConstrained" not in sketch.PropertiesList:
        return None
    return bool(sketch.FullyConstrained)


def _pinned(machining: DocumentObject) -> set[str]:
    """Cotes que le document fixe d'office : pilotées par une expression, ou (position, longueur,
    largeur de la forme) qui suivent une autre pièce."""
    slots = active_slots(machining)
    linked = {name for name, slot in RELATIVE_SLOTS.items() if slot in slots}
    return {*expressions_of(machining), *linked}


def constraint_of_machining(machining: DocumentObject) -> Constraint:
    """État de l'usinage ``machining`` : cotes fixées (celles de ``FixedDimensions``, plus celles
    que pilote une expression ou une référence) et libres parmi celles qui comptent pour sa
    famille, et, pour une découpe par esquisse, état de l'esquisse. Une empreinte est toujours
    contrainte."""
    return constraint_of(
        read_values(machining),
        stored_fixed(machining),
        _pinned(machining),
        sketch_fully_constrained(machining),
    )


def _refuse_linked(machining: DocumentObject, name: str) -> None:
    """``ValueError`` traduite si la cote ``name`` suit une autre pièce : le cadenas ne détache
    pas la référence."""
    slot = RELATIVE_SLOTS.get(name)
    if slot is None or slot not in active_slots(machining):
        return
    reference = reference_of(machining, slot)
    if reference is None:
        raise ValueError(translated(_LINKED_LOST))
    raise ValueError(translated(_LINKED, {"piece": str(reference.target.Label)}))


def set_size_expression(machining: DocumentObject, expression: SizeExpression) -> None:
    """Pose sur la taille de ``machining`` l'expression de la taille calculée (début et fin
    fixés : ``Part003.Length - UOffset - 50 mm``, règle « jamais surcontraint »). La brute est
    nommée par son ``Name`` interne. Sans transaction ni recalcul ; ``ValueError`` traduite sans
    pièce."""
    blank = machining.Part
    if blank is None:
        raise ValueError(translated(_NO_PART))
    machining.setExpression(expression.prop, size_expression_text(str(blank.Name), expression))


def clear_size_expression(machining: DocumentObject, prop: str) -> None:
    """Retire l'expression de la taille calculée de ``prop`` (la valeur du moment reste) ; une
    formule de l'utilisateur d'une autre forme n'est jamais touchée."""
    text = expression_of(machining, prop)
    if text is not None and is_size_expression(text):
        machining.setExpression(prop, None)


def _opposite_released(machining: DocumentObject, names: list[str]) -> list[str]:
    """``names`` complétés : la position libérée (``UOffset``) libère aussi la fin fixée avec elle
    (``UOpposite``), et la taille calculée de l'axe perd son expression. Une fin libérée seule
    (``UOpposite``) retire de même l'expression."""
    wanted = list(names)
    for axis, (opposite, size) in enumerate(zip(OPPOSITE_PROPERTIES, SIZE_PROPERTIES, strict=True)):
        offset = f"{'UV'[axis]}Offset"
        if opposite in stored_fixed(machining) and (offset in wanted or opposite in wanted):
            wanted.append(opposite)
            clear_size_expression(machining, size)
    return wanted


def release_dimensions(machining: DocumentObject, names: Iterable[str]) -> None:
    """Cotes ``names`` libérées (cadenas ouvert) : retirées de ``FixedDimensions`` ; une expression
    qui les pilote (dont une part en % ou en fraction) est retirée, la valeur du moment reste.
    Début et fin fixés : libérer l'un libère aussi la fin et retire l'expression de la taille
    calculée (la vue 3D garde la fin comme position, voir ``ShapeEditor``). ``ValueError``
    traduite, avant toute écriture, si l'une suit une autre pièce (la référence se détache avec
    ✕). Sans transaction ni recalcul."""
    wanted = list(dict.fromkeys(names))
    for name in wanted:
        _refuse_linked(machining, name)
    wanted = _opposite_released(machining, wanted)
    expressed = expressions_of(machining)
    for name in wanted:
        if name in expressed and name not in OPPOSITE_PROPERTIES:
            machining.setExpression(name, None)
    write_fixed(machining, [name for name in stored_fixed(machining) if name not in wanted])
