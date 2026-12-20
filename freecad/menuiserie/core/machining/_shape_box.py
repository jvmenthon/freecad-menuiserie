# SPDX-License-Identifier: LGPL-2.1-or-later
"""Boîte d'une forme d'usinage sur sa face et valeurs qui la déplacent ou la redimensionnent,
pour :mod:`._shape_editor` (forme modifiée dans la vue 3D, maquette D). Module privé."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._cutout_params import Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._holes import HoleFamily, hole_family
from freecad.menuiserie.core.machining._series import Series, spread
from freecad.menuiserie.core.machining._shape_anchor import centred
from freecad.menuiserie.core.machining._shapes import ShapeKind, shape_section

__all__ = [
    "AXIS_PREFIX",
    "MIN_SIZE_MM",
    "SIZE_PROPERTIES_BY_KIND",
    "ShapeBox",
    "anchored",
    "centre_targets",
    "fitted_on_face",
    "moved_centre",
    "resized",
    "shape_bounds",
    "shape_box",
    "snap",
    "with_centre",
]

Values = dict[str, Any]
MIN_SIZE_MM: Final = 1.0
_SAME_MM: Final = 1e-9  # écart en deçà duquel deux positions sont la même
_MIN_MARGIN_MM: Final = 0.001  # une marge nulle serait automatique : la série glissée la garde
AXIS_PREFIX: Final = ("U", "V")  # préfixe des propriétés de position et de série par axe

# Propriétés de taille d'une forme sur u et sur v, proportionnelles à sa boîte.
_SIZE_PROPERTIES: Final = {
    ShapeKind.RECTANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.OBLONG: ("ShapeLength", "ShapeWidth"),
    ShapeKind.TRIANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.ROUND: ("ShapeDiameter", "ShapeDiameter"),
}
# Propriétés de taille d'une forme par genre (``constraint`` : cotes que la souris règle).
SIZE_PROPERTIES_BY_KIND: Final = _SIZE_PROPERTIES
_FAMILIES_WITH_SHAPE: Final = (CutoutFamily.OPENING, CutoutFamily.EDGE_CUT)


@dataclass(frozen=True)
class ShapeBox:
    """Forme posée sur la face : point de pose (centre), étendue de sa boîte autour de lui
    (``low`` ≤ 0 ≤ ``high`` sur u et v), étendue de la face et propriétés de taille (vide :
    taille non modifiable à la souris). Sur un axe où la série est répartie entre deux marges,
    ``centre`` est le point de pose du premier élément et ``span`` l'écart jusqu'au dernier (0
    ailleurs) : la boîte couvre alors toute la série et se place par ses marges. ``rotation`` :
    angle de la forme (``None`` : elle ne tourne pas à la souris, perçage, rond) et ``radius``
    la distance de son point de pose au plus loin de sa boîte sans rotation. ``plain`` : boîte de la
    forme **avant** sa rotation (``None`` si elle n'est pas tournée) : ses cotes de taille se
    mesurent le long de ses côtés tournés, ``low`` et ``high`` sont ceux de la forme tournée."""

    centre: Point2
    low: Point2
    high: Point2
    extents: Point2
    sizes: tuple[str, ...]
    span: Point2 = (0.0, 0.0)
    rotation: float | None = None
    radius: float = 0.0
    spreads: tuple[bool, bool] = (False, False)
    plain: tuple[Point2, Point2] | None = None

    def spread(self, axis: int) -> bool:
        """Vrai si la série est répartie entre deux marges sur ``axis`` (même si ses marges se
        croisent : la glisser les corrige)."""
        return self.spreads[axis]

    def point(self, axis: int, at_end: bool) -> float:
        """Point de pose du dernier élément sur ``axis`` si ``at_end``, du premier sinon."""
        return self.centre[axis] + (self.span[axis] if at_end else 0.0)

    def edge(self, axis: int, at_end: bool) -> float:
        """Bord de la boîte sur ``axis`` : de fin si ``at_end``, de début sinon."""
        return self.point(axis, at_end) + (self.high if at_end else self.low)[axis]

    def size(self, axis: int) -> float:
        """Taille de la boîte sur ``axis``."""
        return self.high[axis] - self.low[axis]

    @property
    def turned(self) -> bool:
        """Vrai si la forme est tournée : pas de poignée de taille (ses côtés ne suivent plus les
        axes de la face), mais ses cotes de longueur et de largeur se voient et se tapent."""
        return self.plain is not None

    def own(self, axis: int) -> float:
        """Taille de la forme sur son propre axe ``axis`` (0 : longueur, 1 : largeur), avant sa
        rotation : celle de la boîte tant qu'elle n'est pas tournée."""
        if self.plain is None:
            return self.size(axis)
        return self.plain[1][axis] - self.plain[0][axis]

    def mid(self, axis: int) -> float:
        """Écart du centre de la boîte au point de pose sur ``axis`` : 0 quand la forme est posée
        par son centre, la demi-taille (au signe près) quand elle l'est par un de ses bords."""
        value = (self.low[axis] + self.high[axis]) / 2
        return 0.0 if abs(value) < _SAME_MM else value

    def reach(self, axis: int, at_end: bool, from_center: bool) -> float:
        """Écart signé du point de pose au point que mesure une cote de position de ``axis`` : le
        centre de la boîte (``from_center``) ou son bord du côté de la cote."""
        if from_center:
            return self.mid(axis)
        return self.high[axis] if at_end else self.low[axis]

    @property
    def middle(self) -> Point2:
        """Centre de la boîte de la forme (le point de pose si elle est posée par son centre)."""
        return self.centre[0] + self.mid(0), self.centre[1] + self.mid(1)


def shape_bounds(description: Drilling | Cutout) -> tuple[Point2, Point2, tuple[str, ...]] | None:
    """Boîte autour du point de pose et propriétés de taille ; ``None`` sans forme posée."""
    if isinstance(description, Drilling):
        half = hole_family(description.family).footprint(description.params) / 2
        sizes = ("Diameter", "Diameter") if description.family is HoleFamily.HOLE else ()
        return (-half, -half), (half, half), sizes
    if description.family not in _FAMILIES_WITH_SHAPE:
        return None
    low, high = shape_section(description.shape, description.params).bounds()
    sizes = _SIZE_PROPERTIES.get(description.shape, ())  # une forme tournée garde ses cotes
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
        anchors = (description.u, description.v)
        placed = [
            _spread_on(description.series, axis, extents[axis], (bounds[0][axis], bounds[1][axis]))
            for axis in (0, 1)
        ]
        centre = tuple(
            anchors[axis].resolve(extents[axis]) if found is None else found[0]
            for axis, found in enumerate(placed)
        )
        span = tuple(0.0 if found is None else found[1] for found in placed)
        rotation, radius, plain = _turning(description)
    except (ValueError, KeyError):  # MachiningError est une ValueError
        return None
    return ShapeBox(
        (centre[0], centre[1]),
        bounds[0],
        bounds[1],
        extents,
        bounds[2],
        (span[0], span[1]),
        rotation,
        radius,
        (placed[0] is not None, placed[1] is not None),
        plain if bounds[2] else None,
    )


def _turning(
    description: Drilling | Cutout,
) -> tuple[float | None, float, tuple[Point2, Point2] | None]:
    """Angle d'une forme qui tourne à la souris, distance de son point de pose au plus loin de sa
    boîte sans rotation et cette boîte (seulement si la forme est tournée) ; ``(None, 0, None)``
    pour un perçage ou un rond."""
    if isinstance(description, Drilling) or description.shape is ShapeKind.ROUND:
        return None, 0.0, None
    params = description.params
    low, high = shape_section(description.shape, replace(params, rotation=0.0)).bounds()
    radius = max(abs(low[0]), abs(low[1]), abs(high[0]), abs(high[1]))
    turned = abs(params.rotation) > _SAME_MM
    return params.rotation, radius, ((low[0], low[1]), (high[0], high[1])) if turned else None


def _spread_on(
    series: Series, axis: int, extent: float, bounds: tuple[float, float]
) -> tuple[float, float] | None:
    """Point de pose du premier élément et écart jusqu'au dernier d'une série répartie entre
    deux marges sur ``axis`` ; ``None`` si la série n'y est pas répartie (la cote ancrée place
    alors la forme)."""
    spacing = series.spacings[axis]
    if spacing.count < 2 or spacing.step > 0:
        return None
    first, step = spread(spacing, extent, bounds)
    return first, step * (spacing.count - 1)


def with_centre(values: Values, box: ShapeBox, axis: int, centre: float) -> Values:
    """``values`` dont le point de pose sur ``axis`` est ``centre``, mesuré depuis la même
    référence qu'avant."""
    prefix, extent = AXIS_PREFIX[axis], box.extents[axis]
    if box.spread(axis):  # série répartie : ses marges la placent, l'écart entre ses bouts reste
        start = max(centre, _MIN_MARGIN_MM)
        end = max(extent - centre - box.span[axis], _MIN_MARGIN_MM)
        return {
            **values,
            f"MarginStart{prefix}": round(start, 6),
            f"MarginEnd{prefix}": round(end, 6),
        }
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
    if box.spread(axis):  # la série se place par ses marges, pas par la cote ancrée
        return with_centre(values, box, axis, centre)
    prefix = AXIS_PREFIX[axis]
    reference = Anchor.END if at_end else Anchor.START
    offset = box.extents[axis] - centre if at_end else centre
    return {**values, f"{prefix}Reference": reference.value, f"{prefix}Offset": round(offset, 6)}


def resized(values: Values, box: ShapeBox, axis: int, new_size: float, keep: str) -> Values:
    """``values`` dont la forme mesure ``new_size`` sur ``axis`` ; ``keep`` : bord gardé en place
    (``"low"``, ``"high"``) ou ``"centre"`` ; ``new_size`` est la cote de la forme sur son propre
    axe (avant sa rotation). Les autres cotes de la forme suivent leur proportion ; une forme ronde
    grandit sur les deux axes autour de son point de pose."""
    factor = max(new_size, MIN_SIZE_MM) / box.own(axis)
    prop = box.sizes[axis]
    resized = {**values, prop: round(float(values[prop]) * factor, 6)}
    if keep == "centre" or box.spread(axis):  # série répartie : ses marges restent
        return resized
    if keep == "low":
        centre = box.edge(axis, False) - box.low[axis] * factor
    else:
        centre = box.edge(axis, True) - box.high[axis] * factor
    return with_centre(resized, box, axis, centre)


def fitted_on_face(values: Values, size: PartSize) -> Values:
    """``values`` d'une forme qui vient de changer de face (retour de jv du 2026-12-10 : une
    lumière de 72 mm passée sur un chant de 18 mm en sortait) : plus large que la nouvelle face
    sur un axe, elle y prend la moitié de la face ; posée hors de la face, elle revient au
    milieu. Une forme tournée garde ses proportions. Une forme qui tient garde ses cotes ; une
    série répartie, ses marges (seul un élément est comparé à la face)."""
    for axis in (0, 1):  # boîte relue à chaque axe : un rond a une seule cote pour les deux
        box = shape_box(values, size)
        if box is not None and box.size(axis) > box.extents[axis]:
            values = _shrunk(values, box, axis, box.extents[axis] / 2)
    box = shape_box(values, size)
    if box is None:
        return values
    for axis in (0, 1):
        if not box.spread(axis) and not 0.0 <= box.centre[axis] <= box.extents[axis]:
            prefix = AXIS_PREFIX[axis]
            values = {**values, f"{prefix}Reference": Anchor.CENTER.value, f"{prefix}Offset": 0.0}
            values = centred(values, axis)  # posée par son centre : au milieu de la face
    return values


def _shrunk(values: Values, box: ShapeBox, axis: int, new_size: float) -> Values:
    """``values`` dont la boîte mesure ``new_size`` sur ``axis``, autour du point de pose : la
    cote de l'axe, ou toutes les cotes d'une forme tournée (sa boîte suit leur proportion)."""
    if box.sizes and not box.turned:
        return resized(values, box, axis, new_size, "centre")
    kind = values.get("ShapeKind")
    if box.rotation is None or kind not in {shape.value for shape in _SIZE_PROPERTIES}:
        return values
    factor = new_size / box.size(axis)
    props = set(_SIZE_PROPERTIES[ShapeKind(kind)])
    return {**values, **{prop: round(float(values[prop]) * factor, 6) for prop in props}}


def centre_targets(box: ShapeBox, axis: int) -> tuple[float, ...]:
    """Points de pose (du premier élément d'une série répartie) qui aimantent : forme ou série au
    milieu de la pièce, contre le bord du début ou de la fin."""
    extent, span = box.extents[axis], box.span[axis]
    return ((extent - span) / 2 - box.mid(axis), -box.low[axis], extent - box.high[axis] - span)


def moved_centre(
    values: Values, box: ShapeBox, centre: Point2, tolerance: float, held: tuple[bool, bool]
) -> Values:
    """``values`` dont la forme est déplacée pour que le centre de sa boîte soit en ``centre``
    (aimanté à ``tolerance`` mm près), sauf sur un axe de ``held`` (position fixée)."""
    moved = values
    for axis in (0, 1):
        if not held[axis]:
            at = snap(centre[axis] - box.mid(axis), centre_targets(box, axis), box, axis, tolerance)
            moved = with_centre(moved, box, axis, at)
    return moved


def snap(
    value: float, targets: tuple[float, ...], box: ShapeBox, axis: int, tolerance: float
) -> float:
    """``value`` (mm) aimantée à la cible la plus proche à moins de ``tolerance`` mm, bornée au
    dixième de la face (une face étroite, un chant, reste libre), sinon au millimètre."""
    extent = box.extents[axis]
    reach = min(tolerance, extent / 10)
    nearest = min(targets, key=lambda target: abs(target - value))
    result = nearest if abs(nearest - value) <= reach else float(round(value))
    return max(0.0, min(extent, result))
