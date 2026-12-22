# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes fixées de la forme d'un usinage (lot C-b de l'issue #317, ADR 0088) : quelles cotes une
étiquette ou une poignée de la vue 3D représente, et quels gestes la liste ``FixedDimensions``
interdit à la souris. Module privé, pur, utilisé par :class:`~._shape_editor.ShapeEditor`."""

from __future__ import annotations

from collections.abc import Collection
from enum import Enum

from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox
from freecad.menuiserie.core.machining._shape_layout import DimKey
from freecad.menuiserie.core.machining.constraint import ROTATION_PROPERTY

__all__ = ["LockedHandle", "drag_names", "handle_kind", "is_locked", "typed_names"]


class LockedHandle(Enum):
    """Famille d'une poignée grisée : l'infobulle dit pourquoi elle ne se tire pas."""

    CENTRE = "centre"
    SIDE = "side"
    ANGLE = "angle"


def handle_kind(key: DimKey | None) -> LockedHandle:
    """Famille de la poignée ``key`` (``None`` : le centre)."""
    if key is None:
        return LockedHandle.CENTRE
    return LockedHandle.ANGLE if key is DimKey.ANGLE else LockedHandle.SIDE


def _offset(axis: int) -> str:
    return f"{AXIS_PREFIX[axis]}Offset"


def drag_names(key: DimKey | None) -> tuple[str, ...]:
    """Cotes qu'un geste de la souris change hors tirage d'un côté : le centre (position sur u et
    v) ou la poignée ronde (l'angle). Un côté tiré se décide par axe (:mod:`._shape_pull`)."""
    if key is None:
        return (_offset(0), _offset(1))
    return (ROTATION_PROPERTY,) if key is DimKey.ANGLE else ()


def typed_names(key: DimKey, box: ShapeBox | None) -> tuple[str, ...]:
    """Cotes qu'une saisie sur l'étiquette ``key`` fixe : l'angle, la taille de la forme ou la
    position de l'axe de la cote."""
    if key is DimKey.ANGLE:
        return (ROTATION_PROPERTY,)
    if key in (DimKey.SIZE_U, DimKey.SIZE_V):
        return () if box is None or not box.sizes else (box.sizes[key.axis],)
    return (_offset(key.axis),)


def is_locked(key: DimKey | None, fixed: Collection[str]) -> bool:
    """Vrai si la poignée ``key`` (``None`` : le centre) ne peut plus être tirée : le centre quand
    ses deux positions sont fixées, la rotation quand l'angle est fixé. Un côté se décide par
    :func:`~._shape_pull.pull_of`."""
    names = drag_names(key)
    return bool(names) and all(name in fixed for name in names)
