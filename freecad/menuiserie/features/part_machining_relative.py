# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes d'un usinage données en pourcentage ou en fraction de leur pièce (spécification « Cotes
relatives et contraintes » § 2, lot C-a de l'issue #317).

Une cote relative est une **expression native de FreeCAD** posée sur la propriété de l'usinage
(``UOffset = Part003.Length * 1 / 3``) : elle suit la brute, qui est déjà le ``Part`` de l'usinage
(pas de cycle). Ce module pose, relit et retire cette expression ; les règles de calcul sont dans
``core/machining/_relative``. Écrire un nombre à la place de l'expression la retire.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    SIZE_SLOTS,
    MachiningError,
    Slot,
    description_of,
)
from freecad.menuiserie.core.machining.relative import (
    RELATIVE_REFERENCED,
    RELATIVE_SYNTAX,
    Relative,
    RelativePlan,
    RelativeRead,
    read_relative,
    read_relative_expression,
    relative_expression,
    relative_plan,
)
from freecad.menuiserie.features.freecad_types import DocumentObject, expression_of
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.part_machining import read_values
from freecad.menuiserie.features.part_machining_create import update_machining
from freecad.menuiserie.features.part_machining_frames import part_size
from freecad.menuiserie.features.part_machining_refs import active_slots

__all__ = [
    "RELATIVE_SLOTS",
    "clear_relative",
    "pose_relative",
    "refuse_referenced",
    "relative_of",
    "set_relative",
]

_NO_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage sans pièce : une cote relative a besoin de sa pièce de bois."
)

# Cote → emplacement où elle peut se référer à une autre pièce (alors pas de part relative).
RELATIVE_SLOTS: Final = {"UOffset": Slot.U, "VOffset": Slot.V, **SIZE_SLOTS}


def relative_of(machining: DocumentObject, prop: str) -> RelativeRead | None:
    """Part relative qui pilote la propriété ``prop`` de ``machining`` ; ``None`` si elle n'a pas
    d'expression, ou si son expression n'a pas la forme ``<brute>.<cote> * a / b`` (formule
    de l'utilisateur : elle reste telle quelle)."""
    blank = machining.Part
    text = expression_of(machining, prop)
    if blank is None or text is None:
        return None
    return read_relative_expression(text, str(blank.Name))


def refuse_referenced(machining: DocumentObject, prop: str) -> None:
    """``ValueError`` traduite si la cote ``prop`` suit une autre pièce (position ou taille
    référencée) : la part de sa pièce n'y a pas de sens, il faut la détacher."""
    slot = RELATIVE_SLOTS.get(prop)
    if slot is not None and slot in active_slots(machining):
        raise ValueError(translated(RELATIVE_REFERENCED))


def set_relative(machining: DocumentObject, plan: RelativePlan) -> None:
    """Pose sur ``machining`` l'expression de ``plan`` (``<brute>.<cote> * 1 / 3`` plus ou moins
    sa constante). La brute est nommée par son ``Name`` interne, jamais par son libellé. Sans
    transaction ni recalcul. ``ValueError`` traduite si la cote suit une autre pièce ou si
    l'usinage n'a plus de pièce."""
    blank = machining.Part
    if blank is None:
        raise ValueError(translated(_NO_PART))
    refuse_referenced(machining, plan.prop)
    text = relative_expression(str(blank.Name), plan.dimension, plan.relative, plan.constant)
    machining.setExpression(plan.prop, text)


def clear_relative(machining: DocumentObject, prop: str) -> None:
    """Retire l'expression relative de ``prop`` (la valeur du moment reste) ; sans effet s'il n'y
    en a pas. Une formule de l'utilisateur d'une autre forme n'est jamais touchée."""
    if relative_of(machining, prop) is not None:
        machining.setExpression(prop, None)


def pose_relative(
    machining: DocumentObject,
    prop: str,
    relative: Relative | str,
    at_end: bool | None = None,
    from_center: bool = True,
) -> None:
    """Donne la cote ``prop`` de ``machining`` en ``relative`` (une :class:`Relative` ou le texte
    tapé : « 1/3 », « 50 % ») : valeurs numériques du moment écrites d'abord (la référence du milieu
    devient « du début »), puis expression posée. Sans transaction ni recalcul. ``ValueError``
    traduite pour une cote qui ne s'y prête pas (diamètre, rayon, angle, profondeur, point du
    contour), une cote qui suit une autre pièce, un texte refusé (« 1/0 », « 150 % ») ou un usinage
    impossible."""
    refuse_referenced(machining, prop)
    with translated_errors():
        found = read_relative(relative) if isinstance(relative, str) else relative
        if found is None:
            raise MachiningError(RELATIVE_SYNTAX, {"text": str(relative)})
        if machining.Part is None:
            raise ValueError(translated(_NO_PART))
        values = read_values(machining)
        plan = relative_plan(values, part_size(machining.Part), prop, found, at_end, from_center)
        description = description_of(plan.values)
    update_machining(machining, description)
    set_relative(machining, plan)
