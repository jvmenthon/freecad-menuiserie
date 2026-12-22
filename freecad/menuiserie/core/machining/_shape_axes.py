# SPDX-License-Identifier: LGPL-2.1-or-later
"""État de chaque cote de la forme dans la vue 3D selon la règle « jamais surcontraint » (issue
#317, ADR 0088) : fixée (cadenas fermé), libre (cadenas ouvert), calculée (grise, cadenas inactif).
Module privé, pur, utilisé par :class:`~._shape_editor.ShapeEditor` : il fait le lien entre les
étiquettes (:class:`DimKey`) et les cotes d'un axe (:mod:`.axis_rule`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox
from freecad.menuiserie.core.machining._shape_layout import DimKey, ShapeLayout
from freecad.menuiserie.core.machining.axis_rule import AxisRule, Slot, Status, axis_rule
from freecad.menuiserie.core.machining.constraint import ROTATION_PROPERTY, Constraint

__all__ = ["SLOTS", "key_status", "key_statuses", "label_at", "rule_of"]

Values = dict[str, Any]
SLOTS: Final = {
    DimKey.LEFT: Slot.START,
    DimKey.RIGHT: Slot.END,
    DimKey.SIZE_U: Slot.SIZE,
    DimKey.BOTTOM: Slot.START,
    DimKey.TOP: Slot.END,
    DimKey.SIZE_V: Slot.SIZE,
}


def rule_of(
    key: DimKey, values: Values, box: ShapeBox | None, state: Constraint, from_center: bool
) -> AxisRule | None:
    """Règle de l'axe de la cote ``key`` ; ``None`` pour l'angle (hors règle), sans forme ou si la
    position de l'axe ne compte pas pour la famille de l'usinage."""
    if box is None or key not in SLOTS:
        return None
    counted = {*state.free, *state.fixed}
    if f"{AXIS_PREFIX[key.axis]}Offset" not in counted:
        return None
    return axis_rule(values, box, state.fixed, key.axis, from_center)


def key_status(
    key: DimKey, values: Values, box: ShapeBox | None, state: Constraint, from_center: bool
) -> Status | None:
    """État de la cote ``key`` ; ``None`` : ni cadenas ni calcul (angle 0° jamais tapé, diamètre
    d'un perçage, famille qui ne compte pas cette cote)."""
    if key is DimKey.ANGLE:
        if ROTATION_PROPERTY in state.fixed:
            return Status.FIXED
        return Status.FREE if ROTATION_PROPERTY in state.free else None
    rule = rule_of(key, values, box, state, from_center)
    return None if rule is None else rule.status(SLOTS[key])


def key_statuses(
    values: Values, box: ShapeBox | None, state: Constraint, from_center: bool
) -> dict[DimKey, Status]:
    """État de chaque cote qui en a un."""
    found = {key: key_status(key, values, box, state, from_center) for key in DimKey}
    return {key: status for key, status in found.items() if status is not None}


LABEL_MARGIN_PX: Final = 3.0  # marge autour d'une étiquette pour la cliquer


def label_at(
    layout: ShapeLayout, local: LocalPixels, label_size: Callable[[DimKey, str], Point2]
) -> DimKey | None:
    """Cote dont l'étiquette est sous le curseur (la plus proche de lui), s'il y en a une."""
    hits = []
    for key, dimension in layout.dims:
        width, height = label_size(key, dimension.text)
        half_w, half_h = width / 2 + LABEL_MARGIN_PX, height / 2 + LABEL_MARGIN_PX
        if local.within(dimension.label, half_w, half_h):
            hits.append((local.distance(dimension.label), key))
    return min(hits, key=lambda hit: hit[0])[1] if hits else None
