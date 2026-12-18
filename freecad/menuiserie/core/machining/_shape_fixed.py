# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes fixées de la forme d'un usinage (lot C-b de l'issue #317, ADR 0088) : quelles cotes une
étiquette ou une poignée de la vue 3D représente, et quels gestes la liste ``FixedDimensions``
interdit à la souris. Module privé, pur, utilisé par :class:`~._shape_editor.ShapeEditor`."""

from __future__ import annotations

from collections.abc import Collection
from enum import Enum
from typing import Final

from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox
from freecad.menuiserie.core.machining._shape_layout import DimKey
from freecad.menuiserie.core.machining.constraint import ROTATION_PROPERTY

__all__ = ["LockedHandle", "drag_names", "handle_kind", "is_locked", "typed_names"]

_SAME_MM: Final = 1e-9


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


def _moves_anchor(key: DimKey, box: ShapeBox | None) -> bool:
    """Vrai si tirer le côté ``key`` déplace le point de pose : le côté opposé reste en place, le
    point de pose ne bouge que s'il n'est pas sur ce côté (forme posée par un bord, retour de jv
    du 2026-12-18 : tirer le côté opposé au bord fixé ne déplace pas le bord fixé)."""
    if box is None or box.spread(key.axis):
        return True
    opposite = box.low[key.axis] if key.at_end else box.high[key.axis]
    return abs(opposite) > _SAME_MM


def drag_names(key: DimKey | None, box: ShapeBox | None) -> tuple[str, ...]:
    """Cotes qu'un geste de la souris change : le centre (position sur u et v), un côté tiré (la
    taille, et la position de l'axe si le point de pose bouge), la poignée ronde (l'angle)."""
    if key is None:
        return (_offset(0), _offset(1))
    if key is DimKey.ANGLE:
        return (ROTATION_PROPERTY,)
    sizes = () if box is None or not box.sizes else (box.sizes[key.axis],)
    return (*sizes, *((_offset(key.axis),) if _moves_anchor(key, box) else ()))


def typed_names(key: DimKey, box: ShapeBox | None) -> tuple[str, ...]:
    """Cotes qu'une saisie sur l'étiquette ``key`` fixe : l'angle, la taille de la forme ou la
    position de l'axe de la cote."""
    if key is DimKey.ANGLE:
        return (ROTATION_PROPERTY,)
    if key in (DimKey.SIZE_U, DimKey.SIZE_V):
        return () if box is None or not box.sizes else (box.sizes[key.axis],)
    return (_offset(key.axis),)


def is_locked(key: DimKey | None, box: ShapeBox | None, fixed: Collection[str]) -> bool:
    """Vrai si la poignée ``key`` (``None`` : le centre) ne peut plus être tirée : le centre quand
    ses deux positions sont fixées, un côté dont la taille ou la position de l'axe est fixée (il
    déplace le centre), la rotation quand l'angle est fixé."""
    names = drag_names(key, box)
    if key is None:
        return all(name in fixed for name in names)
    return any(name in fixed for name in names)
