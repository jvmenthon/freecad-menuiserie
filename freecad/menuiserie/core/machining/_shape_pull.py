# SPDX-License-Identifier: LGPL-2.1-or-later
"""Côté de la forme tiré à la souris (retour de jv du 2026-12-20 à 11 h 36, issue #317, ADR 0088) :
le geste est permis tant qu'il ne change que des cotes libres, la taille de la forme absorbant le
changement (:meth:`~.axis_rule.AxisRule.pull`) ; les cotes fixées ne bougent jamais. Module privé,
pur, utilisé par :class:`~._shape_editor.ShapeEditor`."""

from __future__ import annotations

from typing import Any, Final

from freecad.menuiserie.core.machining._shape_axes import SLOTS, rule_of
from freecad.menuiserie.core.machining._shape_box import (
    MIN_SIZE_MM,
    ShapeBox,
    resized,
    snap,
)
from freecad.menuiserie.core.machining._shape_layout import DimKey
from freecad.menuiserie.core.machining.axis_rule import Keep, Pull, Slot
from freecad.menuiserie.core.machining.constraint import Constraint

__all__ = ["kept", "pull_of", "pulled_values"]

Values = dict[str, Any]
_SAME_MM: Final = 1e-9


def _on_pose(box: ShapeBox, axis: int) -> frozenset[Slot]:
    """Côtés de la boîte où se trouve le point de pose sur ``axis`` (aucun pour une série répartie :
    ses marges la placent)."""
    if box.spread(axis):
        return frozenset()
    found = {Slot.START: box.low[axis], Slot.END: box.high[axis]}
    return frozenset(slot for slot, gap in found.items() if abs(gap) < _SAME_MM)


def pull_of(
    key: DimKey, values: Values, box: ShapeBox | None, state: Constraint, from_center: bool
) -> Pull | None:
    """Décision du côté ``key`` tiré à la souris ; ``None`` : le geste changerait une cote fixée
    (la poignée est grisée). Sans règle pour l'axe (la position n'y compte pas), seule la taille
    fixée ou calculée bloque."""
    if box is None or key not in SLOTS:
        return None
    rule = rule_of(key, values, box, state, from_center)
    if rule is not None:
        return rule.pull(SLOTS[key], _on_pose(box, key.axis))
    size = box.sizes[key.axis] if box.sizes else None
    held = {*state.fixed, *state.computed}
    return None if size in held else Pull(Keep.EDGE)


def kept(
    key: DimKey | None, values: Values, box: ShapeBox | None, state: Constraint, from_center: bool
) -> Keep:
    """Ce que garde en place la poignée ``key`` tirée : le point de pose si la cote de position
    est fixée, le bord d'en face sinon (et pour le centre et l'angle)."""
    pull = None if key is None else pull_of(key, values, box, state, from_center)
    return Keep.EDGE if pull is None else pull.keep


def pulled_values(
    values: Values, box: ShapeBox, key: DimKey, at: float, keep: Keep, tolerance: float
) -> Values | None:
    """``values`` dont le côté ``key`` est tiré en ``at`` (mm, aimanté à ``tolerance`` près) :
    le bord d'en face reste (``Keep.EDGE``) ou le point de pose (``Keep.POSE``, la forme grandit
    autour de lui). ``None`` si la forme mesurerait moins de ``MIN_SIZE_MM``."""
    axis, at_end = key.axis, key.at_end
    extent = box.extents[axis]
    edge = snap(at, (0.0, extent / 2, extent), box, axis, tolerance)
    if keep is Keep.POSE and not box.spread(axis):
        reach = box.high[axis] if at_end else -box.low[axis]
        gap = edge - box.centre[axis] if at_end else box.centre[axis] - edge
        new_size = gap / reach * box.own(axis) if reach > _SAME_MM else 0.0
        where = "centre"
    else:
        fixed = box.edge(axis, not at_end)
        new_size = (edge - fixed if at_end else fixed - edge) - box.span[axis]
        where = "low" if at_end else "high"
    return resized(values, box, axis, new_size, where) if new_size >= MIN_SIZE_MM else None
