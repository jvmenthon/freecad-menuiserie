# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes libres de la forme d'un usinage (lot C-b de l'issue #317) : quelles cotes un geste de la
souris pose, quelle cote une saisie fixe, et la liste ``FreeDimensions`` qui en résulte. Module
privé, pur, utilisé par :class:`~._shape_editor.ShapeEditor`."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox
from freecad.menuiserie.core.machining._shape_layout import DimKey
from freecad.menuiserie.core.machining.constraint import ROTATION_PROPERTY, merged_free

__all__ = ["drag_marks", "typed_names", "updated_free"]

Values = dict[str, Any]


def _offset(axis: int) -> str:
    return f"{AXIS_PREFIX[axis]}Offset"


def drag_marks(key: DimKey | None, box: ShapeBox | None) -> tuple[str, ...]:
    """Cotes que le geste ``key`` pose à la souris : le point de pose (le centre), la taille et la
    position de l'axe d'un côté tiré, l'angle de la poignée ronde."""
    if key is None:
        return (_offset(0), _offset(1))
    if key is DimKey.ANGLE:
        return (ROTATION_PROPERTY,)
    sizes = () if box is None or not box.sizes else (box.sizes[key.axis],)
    return (*sizes, _offset(key.axis))


def typed_names(key: DimKey, box: ShapeBox | None) -> tuple[str, ...]:
    """Cotes qu'une saisie sur l'étiquette ``key`` fixe : l'angle, la taille de la forme ou la
    position de l'axe de la cote."""
    if key is DimKey.ANGLE:
        return (ROTATION_PROPERTY,)
    if key in (DimKey.SIZE_U, DimKey.SIZE_V):
        return () if box is None or not box.sizes else (box.sizes[key.axis],)
    return (_offset(key.axis),)


def updated_free(
    stored: Iterable[str], before: Values, after: Values, marks: Iterable[str], fixed: Iterable[str]
) -> list[str]:
    """``FreeDimensions`` après un geste : ``stored`` sans les cotes ``fixed`` (saisies), plus
    celles de ``marks`` que le geste a vraiment changées (``before`` → ``after``)."""
    gone = set(fixed)
    kept = [name for name in dict.fromkeys(stored) if name not in gone]
    return merged_free(kept, [name for name in marks if after.get(name) != before.get(name)])
