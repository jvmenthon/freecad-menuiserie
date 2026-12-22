# SPDX-License-Identifier: LGPL-2.1-or-later
"""Étiquettes des cotes relatives de la forme d'un usinage dans la vue 3D (lot C-a, #317) :
quelle propriété règle chaque cote, et quand l'étiquette dit « 1/3 » au lieu des mm. Module privé,
pur, utilisé par :class:`~._shape_editor.ShapeEditor`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any, Final

from freecad.menuiserie.core.machining._shape_box import ShapeBox
from freecad.menuiserie.core.machining._shape_layout import DimKey, ShapeLayout, references
from freecad.menuiserie.core.machining.relative import RelativeRead, relative_label

__all__ = ["POSITION_PROPS", "property_of", "relative_text", "with_relative_texts"]

Values = dict[str, Any]
Reader = Callable[[str], RelativeRead | None]

# propriété de position réglée par chaque cote de position
POSITION_PROPS: Final = {
    DimKey.LEFT: "UOffset",
    DimKey.RIGHT: "UOffset",
    DimKey.BOTTOM: "VOffset",
    DimKey.TOP: "VOffset",
}


def property_of(key: DimKey, box: ShapeBox | None) -> str | None:
    """Propriété de l'usinage que règle la cote ``key`` (position, longueur ou largeur de la
    forme de ``box``) ; ``None`` pour un diamètre ou un angle, qui ne se donnent pas en relatif."""
    if key in POSITION_PROPS:
        return POSITION_PROPS[key]
    if key in (DimKey.SIZE_U, DimKey.SIZE_V) and box is not None and box.sizes:
        return box.sizes[key.axis]
    return None


def relative_text(
    key: DimKey, box: ShapeBox | None, values: Values, from_center: bool, read: Reader
) -> str:
    """« 1/3 » ou « 50 % » si la cote ``key`` est pilotée par une expression relative (``read``) et
    que l'étiquette mesure bien ce qu'elle dit (c'est la cote depuis le bord de la référence, à la
    constante près), vide sinon : l'étiquette montre des mm."""
    prop = property_of(key, box)
    if box is None or prop is None:
        return ""
    expected = 0.0
    if key in POSITION_PROPS:
        if key not in references(values) or box.spread(key.axis):
            return ""
        reach = box.reach(key.axis, key.at_end, from_center)
        expected = reach if key.at_end else -reach
    return relative_label(read(prop), expected)


def with_relative_texts(
    layout: ShapeLayout, box: ShapeBox, values: Values, from_center: bool, read: Reader
) -> ShapeLayout:
    """``layout`` dont les étiquettes des cotes relatives disent « 1/3 » au lieu des mm."""
    dims = []
    for key, dimension in layout.dims:
        text = relative_text(key, box, values, from_center, read)
        dims.append((key, replace(dimension, text=text) if text else dimension))
    return replace(layout, dims=tuple(dims))
