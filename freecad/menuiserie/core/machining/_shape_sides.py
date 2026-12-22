# SPDX-License-Identifier: LGPL-2.1-or-later
"""Début et fin fixés tous les deux sur un axe : la taille de la forme devient calculée (règle
« jamais surcontraint », issue #317, ADR 0088). Module privé, pur, utilisé par
:class:`~._shape_typing.ShapeTyping`.

Le début est gardé comme ancrage (``ShapeAnchor`` au bord du début, référence « du début ») : la
position ``UOffset`` mesure le début, la fin fixée est gardée dans ``UOpposite`` et dans
l'expression de la taille ``Part.Length - UOffset - <fin>``. Libérer le début fait de la fin la
position (ancrage au bord de la fin, référence « de la fin ») ; libérer la fin retire l'expression,
la taille garde sa valeur.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from freecad.menuiserie.core.machining._errors import SIDES_TOO_WIDE, MachiningError, mm_text
from freecad.menuiserie.core.machining._shape_anchor import side_anchor, with_anchor
from freecad.menuiserie.core.machining._shape_box import (
    AXIS_PREFIX,
    MIN_SIZE_MM,
    ShapeBox,
    anchored,
    resized,
)
from freecad.menuiserie.core.machining.axis_rule import Slot, opposite_name, position_side
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from freecad.menuiserie.core.machining.relative import (
    Relative,
    RelativePlan,
    RelativeRead,
    SizeExpression,
    blank_dimension,
)

__all__ = ["SidesPlan", "released_values", "sided_plan"]

Values = dict[str, Any]
Term = float | Relative


@dataclass(frozen=True)
class SidesPlan:
    """Ce que change la saisie du deuxième côté d'un axe : valeurs du moment, expression de la
    taille calculée et, si le côté du début a été tapé en part, son plan relatif."""

    values: Values
    expression: SizeExpression
    start: RelativePlan | None = None


def _value_of(term: Term, extent: float) -> float:
    return term.ratio * extent if isinstance(term, Relative) else term


def _kept_end(values: Values, box: ShapeBox, axis: int, read: RelativeRead | None) -> Term:
    """Fin que garde la position quand le début est tapé : la part qui pilotait ``UOffset`` si
    elle mesurait la fin, sinon les mm du moment."""
    end = box.extents[axis] - box.edge(axis, True)
    if read is not None and position_side(values, axis) is Slot.END:
        return read.relative
    return end


def sided_plan(
    values: Values,
    box: ShapeBox,
    slot: Slot,
    axis: int,
    term: Term,
    read: RelativeRead | None = None,
) -> SidesPlan:
    """Plan de la cote du côté ``slot`` de ``axis`` tapée ``term`` (des mm, ou une part) alors que
    la position fixe déjà l'autre côté : le début et la fin sont fixés, la taille est calculée.
    ``read`` : part qui pilote la position avant la saisie. ``MachiningError`` si la forme
    n'aurait plus ``MIN_SIZE_MM`` de large."""
    extent = box.extents[axis]
    start = box.edge(axis, False)
    end = extent - box.edge(axis, True)
    start_term: Term = start
    end_term: Term = end
    if slot is Slot.START:
        start_term, start = term, _value_of(term, extent)
        end_term = _kept_end(values, box, axis, read)
    else:
        end_term, end = term, _value_of(term, extent)
    size = extent - start - end
    if size < MIN_SIZE_MM:
        raise MachiningError(SIDES_TOO_WIDE, {"minimum": mm_text(MIN_SIZE_MM)})
    prefix = AXIS_PREFIX[axis]
    new = resized(values, box, axis, size, "centre")
    new = anchored(with_anchor(new, side_anchor(new, axis, False, False)), box, axis, start, False)
    fixed = [name for name in values.get(FIXED_PROPERTY, ()) if name != box.sizes[axis]]
    fixed += [f"{prefix}Offset", opposite_name(axis)]
    new = {**new, FIXED_PROPERTY: list(dict.fromkeys(fixed))}
    dimension = blank_dimension(str(values["Face"]), axis)
    constant = read.constant if slot is Slot.START and read is not None else 0.0
    expression = SizeExpression(box.sizes[axis], dimension, f"{prefix}Offset", end_term, constant)
    plan = None
    if slot is Slot.START and isinstance(start_term, Relative):
        plan = RelativePlan(new, f"{prefix}Offset", dimension, start_term)
    return SidesPlan(new, expression, plan)


def released_values(values: Values, box: ShapeBox, slot: Slot, axis: int) -> Values:
    """``values`` d'un axe dont le début et la fin étaient fixés, après la libération du côté
    ``slot`` : la fin libérée quitte ``FixedDimensions`` ; le début libéré laisse la fin comme
    position (ancrage au bord de la fin, référence « de la fin »). La taille garde sa valeur."""
    fixed = [name for name in values.get(FIXED_PROPERTY, ()) if name != opposite_name(axis)]
    new = {**values, FIXED_PROPERTY: fixed}
    if slot is Slot.START:
        anchor = side_anchor(new, axis, True, False)
        new = anchored(with_anchor(new, anchor), box, axis, box.edge(axis, True), True)
    return new
