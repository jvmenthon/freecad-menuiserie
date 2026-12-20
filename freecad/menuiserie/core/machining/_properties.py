# SPDX-License-Identifier: LGPL-2.1-or-later
"""Valeurs à plat d'un usinage de pièce ↔ description du calcul (ADR 0083, lot U-c).

Module privé, pur. L'objet « Usinage » du document persiste chaque champ d'une description dans une
propriété : ce module lit un dictionnaire ``{nom de propriété: valeur simple}`` (nombres en
mm ou en degrés, textes, listes) et rend la description immuable (:class:`Drilling` ou
:class:`Cutout`), ou fait l'inverse. L'objet ``PartMachining`` (``features/``) ne fait que lire
et écrire ses propriétés dans ce dictionnaire. Contrat de persistance (ADR 0003) : les noms de
propriétés et les valeurs des énumérations ne changent jamais ; les valeurs ne font que
s'ajouter à la fin.

Une seule propriété ``Family`` porte la famille (perçage ou découpe) ; les paramètres des autres
familles restent dans l'objet, ignorés, comme dans :class:`Cutout`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from freecad.menuiserie.core._polyhedron import PlanSolid
from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._contour_cut import (
    CONTOUR_FAMILY,
    ContourCut,
    ContourPoint,
)
from freecad.menuiserie.core.machining._cutout_params import (
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    GrooveParams,
    NotchParams,
    NotchSide,
)
from freecad.menuiserie.core.machining._cutouts import cutout_solids
from freecad.menuiserie.core.machining._drilling import Drilling, drilling_solids
from freecad.menuiserie.core.machining._faces import Face, PartSize
from freecad.menuiserie.core.machining._footprint import (
    DEFAULT_GAP_MM,
    FOOTPRINT_FAMILY,
    Footprint,
)
from freecad.menuiserie.core.machining._holes import HoleFamily, HoleParams
from freecad.menuiserie.core.machining._reference import REFERENCE_DEFAULTS
from freecad.menuiserie.core.machining._series import (
    Series,
    SeriesDirection,
    SeriesKind,
    Spacing,
)
from freecad.menuiserie.core.machining._shapes import (
    ArcMode,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    Vertex,
)
from freecad.menuiserie.core.machining._sketch_cut import SKETCH_FAMILY, SketchCut, SketchPlacement

__all__ = [
    "PROPERTY_CHOICES",
    "PROPERTY_DEFAULTS",
    "PROPERTY_FAMILIES",
    "Description",
    "description_from_values",
    "description_solids",
    "is_contour_family",
    "is_drilling_family",
    "is_footprint_family",
    "is_sketch_family",
    "values_from_description",
]

Description = Drilling | Cutout | Footprint | SketchCut | ContourCut

PROPERTY_FAMILIES: Final = (
    *(family.value for family in (*HoleFamily, *CutoutFamily)),
    FOOTPRINT_FAMILY,  # lot U-i : ajoutée à la fin, jamais renommée
    SKETCH_FAMILY,  # lot U-f : de même
    CONTOUR_FAMILY,  # lot U-g : de même
)
_DRILLING_FAMILIES: Final = frozenset(family.value for family in HoleFamily)


@dataclass(frozen=True)
class _Field:
    """Un champ d'une description et la propriété qui le porte (``decode`` : valeur de la
    propriété → valeur du champ)."""

    attr: str
    prop: str
    decode: Callable[[Any], Any] = float


def _vertices(raw: Any) -> tuple[Vertex, ...]:
    return tuple(Vertex(*point) for point in raw)


def _corners(raw: Any) -> tuple[Corner, ...]:
    return tuple(Corner(value) for value in raw)


_HOLE: Final = (
    _Field("diameter", "Diameter"),
    _Field("depth", "Depth"),
    _Field("pointed", "Pointed", bool),
    _Field("counterbore_diameter", "CounterboreDiameter"),
    _Field("counterbore_depth", "CounterboreDepth"),
    _Field("countersink_diameter", "CountersinkDiameter"),
    _Field("countersink_angle", "CountersinkAngle"),
)
_SHAPE: Final = (
    _Field("length", "ShapeLength"),
    _Field("width", "ShapeWidth"),
    _Field("corner_radius", "ShapeCornerRadius"),
    _Field("diameter", "ShapeDiameter"),
    _Field("apex_offset", "ShapeApexOffset"),
    _Field("right_angle", "ShapeRightAngle", bool),
    _Field("sides", "ShapeSides", int),
    _Field("across_flats", "ShapeAcrossFlats", bool),
    _Field("arc_mode", "ShapeArcMode", ArcMode),
    _Field("chord", "ShapeChord"),
    _Field("sagitta", "ShapeSagitta"),
    _Field("radius", "ShapeRadius"),
    _Field("angle", "ShapeAngle"),
    _Field("points", "ShapePoints", _vertices),
    _Field("anchor", "ShapeAnchor", ShapeAnchor),
    _Field("rotation", "ShapeRotation"),
)
_NOTCH: Final = (
    _Field("length", "NotchLength"),
    _Field("width", "NotchWidth"),
    _Field("inner_radius", "NotchInnerRadius"),
    _Field("side", "NotchSide", NotchSide),
)
_GROOVE: Final = (
    _Field("width", "GrooveWidth"),
    _Field("start_distance", "GrooveStartDistance"),
    _Field("end_distance", "GrooveEndDistance"),
    _Field("round_ends", "GrooveRoundEnds", bool),
    _Field("along", "GrooveAlong", SeriesDirection),
)
_CORNER: Final = (
    _Field("kind", "CornerKind", CornerKind),
    _Field("radius", "CornerRadius"),
    _Field("distance_u", "CornerDistanceU"),
    _Field("distance_v", "CornerDistanceV"),
    _Field("corners", "Corners", _corners),
)


def _spacing_fields(axis: str) -> tuple[_Field, ...]:
    """Champs d'un réglage de série sur ``axis`` (``"U"`` ou ``"V"``)."""
    return (
        _Field("count", f"Count{axis}", int),
        _Field("step", f"Step{axis}"),
        _Field("margin_start", f"MarginStart{axis}"),
        _Field("margin_end", f"MarginEnd{axis}"),
    )


_SPACING_U: Final = _spacing_fields("U")
_SPACING_V: Final = _spacing_fields("V")

# Valeurs possibles des énumérations, par propriété (identifiants persistés).
PROPERTY_CHOICES: Final[dict[str, list[str]]] = {
    "Family": list(PROPERTY_FAMILIES),
    "Face": [face.value for face in Face],
    "UReference": [anchor.value for anchor in Anchor],
    "VReference": [anchor.value for anchor in Anchor],
    "ShapeKind": [kind.value for kind in ShapeKind],
    "ShapeAnchor": [anchor.value for anchor in ShapeAnchor],
    "ShapeArcMode": [mode.value for mode in ArcMode],
    "NotchSide": [side.value for side in NotchSide],
    "GrooveAlong": [direction.value for direction in SeriesDirection],
    "CornerKind": [kind.value for kind in CornerKind],
    "SeriesKind": [kind.value for kind in SeriesKind],
    "SeriesDirection": [direction.value for direction in SeriesDirection],
    "SketchPlacement": [placement.value for placement in SketchPlacement],  # version 7 (ADR 0089)
}


def is_drilling_family(family: str) -> bool:
    """Vrai si ``family`` (valeur de ``Family``) est un perçage, faux pour une découpe."""
    return family in _DRILLING_FAMILIES


def is_footprint_family(family: str) -> bool:
    """Vrai si ``family`` (valeur de ``Family``) est l'empreinte d'une pièce traversante."""
    return family == FOOTPRINT_FAMILY


def is_sketch_family(family: str) -> bool:
    """Vrai si ``family`` (valeur de ``Family``) est la découpe par esquisse."""
    return family == SKETCH_FAMILY


def is_contour_family(family: str) -> bool:
    """Vrai si ``family`` (valeur de ``Family``) est le contour modifiable de la pièce."""
    return family == CONTOUR_FAMILY


def _contour_points(values: Mapping[str, Any]) -> tuple[ContourPoint, ...]:
    """Points du contour : décalages et rayons dans ``ShapePoints``, références (début, milieu,
    fin) de u et de v dans ``ContourAnchors`` (``start:end`` ; « début » si la liste est plus
    courte, document d'avant les références)."""
    references = list(values.get("ContourAnchors", ()))
    points = []
    for rank, entry in enumerate(values["ShapePoints"]):
        try:  # document abîmé : élément non itérable ou de mauvaise longueur
            u, v, radius = entry
        except TypeError as error:
            raise ValueError(f"ShapePoints[{rank}]") from error
        text = references[rank] if rank < len(references) else ""
        u_ref, _, v_ref = text.partition(":")
        points.append(
            ContourPoint(
                Anchored(Anchor(u_ref or Anchor.START.value), float(u)),
                Anchored(Anchor(v_ref or Anchor.START.value), float(v)),
                float(radius),
            )
        )
    return tuple(points)


def _contour_values(description: ContourCut) -> dict[str, Any]:
    return {
        "Family": CONTOUR_FAMILY,
        "Face": description.face.value,
        "ShapePoints": [
            (point.u.offset, point.v.offset, point.radius) for point in description.points
        ],
        "ContourAnchors": [
            f"{point.u.reference.value}:{point.v.reference.value}" for point in description.points
        ],
    }


def _read(cls: Callable[..., Any], fields: tuple[_Field, ...], values: Mapping[str, Any]) -> Any:
    """Instance de ``cls`` dont chaque champ est lu dans sa propriété."""
    return cls(**{field.attr: field.decode(values[field.prop]) for field in fields})


def _encoded(value: Any) -> Any:
    """Valeur d'un champ telle qu'une propriété la porte : énumération → son identifiant, sommet
    → (u, v, rayon), liste → liste de valeurs encodées."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Vertex):
        return (value.u, value.v, value.radius)
    if isinstance(value, tuple):
        return [_encoded(item) for item in value]
    return value


def _write(instance: Any, fields: tuple[_Field, ...]) -> dict[str, Any]:
    """Valeurs de propriétés des champs de ``instance``."""
    return {field.prop: _encoded(getattr(instance, field.attr)) for field in fields}


def _anchored(values: Mapping[str, Any], axis: str) -> Anchored:
    return Anchored(Anchor(values[f"{axis}Reference"]), float(values[f"{axis}Offset"]))


def _series(values: Mapping[str, Any]) -> Series:
    return Series(
        SeriesKind(values["SeriesKind"]),
        SeriesDirection(values["SeriesDirection"]),
        _read(Spacing, _SPACING_U, values),
        _read(Spacing, _SPACING_V, values),
    )


def description_from_values(values: Mapping[str, Any]) -> Description:
    """Description du calcul d'après les valeurs des propriétés d'un usinage. ``ValueError`` si
    une énumération a une valeur inconnue (document d'une version plus récente), ``MachiningError``
    si une valeur est hors bornes (``core/machining``)."""
    family = str(values["Family"])
    if is_footprint_family(family):
        return Footprint(
            Face(values["Face"]), float(values["Depth"]), float(values["FootprintGap"])
        )
    if is_sketch_family(family):
        return SketchCut(
            Face(values["Face"]),
            float(values["Depth"]),
            placement=SketchPlacement(values["SketchPlacement"]),
            u=_anchored(values, "U"),
            v=_anchored(values, "V"),
            rotation=float(values["ShapeRotation"]),
        )
    if is_contour_family(family):
        return ContourCut(_contour_points(values), Face(values["Face"]))
    face, u, v = Face(values["Face"]), _anchored(values, "U"), _anchored(values, "V")
    if is_drilling_family(family):
        params = _read(HoleParams, _HOLE, values)
        return Drilling(HoleFamily(family), face, u, v, params, _series(values))
    return Cutout(
        CutoutFamily(family),
        face,
        u,
        v,
        float(values["Depth"]),
        ShapeKind(values["ShapeKind"]),
        _read(ShapeParams, _SHAPE, values),
        _read(NotchParams, _NOTCH, values),
        _read(GrooveParams, _GROOVE, values),
        _read(CornerParams, _CORNER, values),
        _series(values),
    )


def _common_values(description: Drilling | Cutout) -> dict[str, Any]:
    """Valeurs des propriétés communes aux perçages et aux découpes : famille, face, cotes
    ancrées, série."""
    series = description.series
    return {
        "Family": description.family.value,
        "Face": description.face.value,
        "UReference": description.u.reference.value,
        "UOffset": description.u.offset,
        "VReference": description.v.reference.value,
        "VOffset": description.v.offset,
        "SeriesKind": series.kind.value,
        "SeriesDirection": series.direction.value,
        **_write(series.u, _SPACING_U),
        **_write(series.v, _SPACING_V),
    }


def values_from_description(description: Description) -> dict[str, Any]:
    """Valeurs des propriétés qui décrivent ``description`` (les propriétés des autres familles
    n'y figurent pas : elles gardent leur valeur)."""
    if isinstance(description, Footprint):
        return {
            "Family": FOOTPRINT_FAMILY,
            "Face": description.face.value,
            "Depth": description.depth,
            "FootprintGap": description.gap,
        }
    if isinstance(description, ContourCut):
        return _contour_values(description)
    if isinstance(description, SketchCut):
        return {
            "Family": SKETCH_FAMILY,
            "Face": description.face.value,
            "Depth": description.depth,
            "SketchPlacement": description.placement.value,
            "UReference": description.u.reference.value,
            "UOffset": description.u.offset,
            "VReference": description.v.reference.value,
            "VOffset": description.v.offset,
            "ShapeRotation": description.rotation,
        }
    values = _common_values(description)
    if isinstance(description, Drilling):
        return {**values, **_write(description.params, _HOLE)}
    return {
        **values,
        "Depth": description.depth,
        "ShapeKind": description.shape.value,
        **_write(description.params, _SHAPE),
        **_write(description.notch, _NOTCH),
        **_write(description.groove, _GROOVE),
        **_write(description.corner, _CORNER),
    }


# Valeur de chaque propriété pour un usinage neuf : trou Ø 8 débouchant, centré sur la face Z+,
# sans jeu de taille référencée (les références sont des liens, hors de ce dictionnaire).
PROPERTY_DEFAULTS: Final[dict[str, Any]] = {
    **values_from_description(Cutout()),
    **values_from_description(Drilling()),
    "FootprintGap": DEFAULT_GAP_MM,
    "ContourAnchors": [],
    "SketchPlacement": SketchPlacement.DRAWN.value,  # version 7 : un ancien document reste drawn
    "FixedDimensions": [],  # lot C-b : cotes fixées (``constraint.FIXED_PROPERTY``), vide : libres
    **REFERENCE_DEFAULTS,
}


def description_solids(size: PartSize, description: Description) -> tuple[PlanSolid, ...]:
    """Solides à retirer d'une pièce de cotes ``size`` pour ``description``, dans son repère
    local (``MachiningError`` si l'usinage est impossible). Une empreinte n'en a pas ici : ses
    solides dépendent de la position des pièces traversantes (:func:`footprint_plan`) ; une découpe
    par esquisse non plus : son contour est lu dans l'esquisse (``features/``) ; ni un contour de
    pièce : la matière enlevée est la boîte moins le prisme du contour (``features/``)."""
    if isinstance(description, Footprint | SketchCut | ContourCut):
        return ()
    if isinstance(description, Drilling):
        return drilling_solids(size, description)
    return cutout_solids(size, description)
