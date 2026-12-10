# SPDX-License-Identifier: LGPL-2.1-or-later
"""Boîte d'une forme d'usinage sur sa face et valeurs qui la déplacent ou la redimensionnent,
pour :mod:`._shape_editor` (forme modifiée dans la vue 3D, maquette D). Module privé."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._cutout_params import Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._holes import HoleFamily, hole_family
from freecad.menuiserie.core.machining._shapes import ShapeKind, shape_section

__all__ = [
    "MIN_SIZE_MM",
    "ShapeBox",
    "anchored",
    "resized",
    "shape_bounds",
    "shape_box",
    "with_centre",
]

Values = dict[str, Any]
MIN_SIZE_MM: Final = 1.0
_PREFIX: Final = ("U", "V")

# Propriétés de taille d'une forme sur u et sur v, proportionnelles à sa boîte.
_SIZE_PROPERTIES: Final = {
    ShapeKind.RECTANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.OBLONG: ("ShapeLength", "ShapeWidth"),
    ShapeKind.TRIANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.ROUND: ("ShapeDiameter", "ShapeDiameter"),
}
_FAMILIES_WITH_SHAPE: Final = (CutoutFamily.OPENING, CutoutFamily.EDGE_CUT)


@dataclass(frozen=True)
class ShapeBox:
    """Forme posée sur la face : point de pose (centre), étendue de sa boîte autour de lui
    (``low`` ≤ 0 ≤ ``high`` sur u et v), étendue de la face et propriétés de taille (vide :
    taille non modifiable à la souris)."""

    centre: Point2
    low: Point2
    high: Point2
    extents: Point2
    sizes: tuple[str, ...]

    def edge(self, axis: int, at_end: bool) -> float:
        """Bord de la boîte sur ``axis`` : de fin si ``at_end``, de début sinon."""
        return self.centre[axis] + (self.high if at_end else self.low)[axis]

    def size(self, axis: int) -> float:
        """Taille de la boîte sur ``axis``."""
        return self.high[axis] - self.low[axis]


def shape_bounds(description: Drilling | Cutout) -> tuple[Point2, Point2, tuple[str, ...]] | None:
    """Boîte autour du point de pose et propriétés de taille ; ``None`` sans forme posée."""
    if isinstance(description, Drilling):
        half = hole_family(description.family).footprint(description.params) / 2
        sizes = ("Diameter", "Diameter") if description.family is HoleFamily.HOLE else ()
        return (-half, -half), (half, half), sizes
    if description.family not in _FAMILIES_WITH_SHAPE:
        return None
    low, high = shape_section(description.shape, description.params).bounds()
    turned = abs(description.params.rotation) > 1e-9
    sizes = () if turned else _SIZE_PROPERTIES.get(description.shape, ())
    return (low[0], low[1]), (high[0], high[1]), sizes


def shape_box(values: Values, size: PartSize) -> ShapeBox | None:
    """Boîte de la forme décrite par ``values`` sur la pièce de cotes ``size`` ; ``None`` si
    l'usinage n'a pas de forme posée (encoche, rainure, coin, esquisse) ou s'il est refusé."""
    try:
        description = description_of(values)
        if not isinstance(description, Drilling | Cutout):
            return None
        bounds = shape_bounds(description)
        if bounds is None:
            return None
        extents = face_frame(Face(values["Face"])).extent(size)
        centre = (description.u.resolve(extents[0]), description.v.resolve(extents[1]))
    except (ValueError, KeyError):  # MachiningError est une ValueError
        return None
    return ShapeBox(centre, bounds[0], bounds[1], extents, bounds[2])


def with_centre(values: Values, box: ShapeBox, axis: int, centre: float) -> Values:
    """``values`` dont le point de pose sur ``axis`` est ``centre``, mesuré depuis la même
    référence qu'avant."""
    prefix, extent = _PREFIX[axis], box.extents[axis]
    reference = Anchor(values[f"{prefix}Reference"])
    if reference is Anchor.START:
        offset = centre
    elif reference is Anchor.END:
        offset = extent - centre
    else:
        offset = centre - extent / 2
    return {**values, f"{prefix}Offset": round(offset, 6)}


def anchored(values: Values, box: ShapeBox, axis: int, centre: float, at_end: bool) -> Values:
    """``values`` dont le point de pose sur ``axis`` est ``centre``, mesuré depuis la fin de
    l'axe si ``at_end`` (« De la fin »), depuis le début sinon."""
    prefix = _PREFIX[axis]
    reference = Anchor.END if at_end else Anchor.START
    offset = box.extents[axis] - centre if at_end else centre
    return {**values, f"{prefix}Reference": reference.value, f"{prefix}Offset": round(offset, 6)}


def resized(values: Values, box: ShapeBox, axis: int, new_size: float, keep: str) -> Values:
    """``values`` dont la forme mesure ``new_size`` sur ``axis`` ; ``keep`` : bord gardé en place
    (``"low"``, ``"high"``) ou ``"centre"``. Les autres cotes de la forme suivent leur
    proportion ; une forme ronde grandit sur les deux axes autour de son point de pose."""
    factor = max(new_size, MIN_SIZE_MM) / box.size(axis)
    prop = box.sizes[axis]
    resized = {**values, prop: round(float(values[prop]) * factor, 6)}
    if keep == "centre":
        return resized
    if keep == "low":
        centre = box.edge(axis, False) - box.low[axis] * factor
    else:
        centre = box.edge(axis, True) - box.high[axis] * factor
    return with_centre(resized, box, axis, centre)
