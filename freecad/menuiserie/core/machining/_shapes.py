# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formes prêtes à l'emploi : une stratégie par forme, dans un registre figé (spécification § 4.3).

Module privé. Ajouter une forme = une classe et une ligne dans :data:`SHAPES`, comme les profils
d'arête (``core/edges/_families.py``) et les perçages (:mod:`._holes`). Une stratégie rend le
**contour plan exact** (segments et arcs, sens direct) de la forme dans son propre repère, sans
position ni rotation ; :func:`shape_section` y applique l'ancrage et la rotation libre.

Repère propre de chaque forme (point « origine » de :class:`ShapeAnchor`) : le centre pour le rond
et le polygone régulier, le sommet de l'angle pour le secteur, le coin bas gauche (début de la
base ou de la corde) pour les autres formes, l'origine des points saisis pour le polygone par
points.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final, Protocol

from freecad.menuiserie.core._extrusion import Arc, Point2, Section, Segment
from freecad.menuiserie.core.machining._anchor import MAX_OFFSET_MM
from freecad.menuiserie.core.machining._contour import (
    Elements,
    rotation,
    rounded_polygon,
    section_of,
    transformed,
)
from freecad.menuiserie.core.machining._errors import (
    ANGLE_RANGE,
    OBLONG_PROPORTION,
    OFFSET_TOO_LARGE,
    POINTS_COUNT,
    RADIUS_TOO_SMALL,
    SHAPE_TOO_LARGE,
    SHAPE_TOO_SMALL,
    SIDES_RANGE,
    MachiningError,
    mm_text,
    require_finite,
)

__all__ = [
    "MAX_ANGLE_DEG",
    "MAX_POINTS",
    "MAX_SIDES",
    "MAX_SIZE_MM",
    "MIN_ANGLE_DEG",
    "MIN_POINTS",
    "MIN_RADIUS_MM",
    "MIN_SIDES",
    "MIN_SIZE_MM",
    "SHAPES",
    "ArcMode",
    "ShapeAnchor",
    "ShapeKind",
    "ShapeParams",
    "ShapeStrategy",
    "Vertex",
    "checked_radius",
    "checked_size",
    "shape",
    "shape_section",
]

MIN_SIZE_MM: Final = 1.0  # cote d'une forme (longueur, largeur, diamètre, corde, flèche, rayon)
MAX_SIZE_MM: Final = MAX_OFFSET_MM
MIN_RADIUS_MM: Final = 0.1  # rayon d'angle non nul ; 0 = angle vif
MIN_SIDES: Final = 3
MAX_SIDES: Final = 12
MIN_ANGLE_DEG: Final = 1.0  # angle d'un arc ou d'un secteur
MAX_ANGLE_DEG: Final = 359.0
MIN_POINTS: Final = 3
MAX_POINTS: Final = 64


class ShapeKind(str, Enum):
    """Forme ; les valeurs sont persistées : jamais renommées, en ajouter à la fin seulement."""

    RECTANGLE = "rectangle"
    ROUND = "round"
    OBLONG = "oblong"
    TRIANGLE = "triangle"
    POLYGON = "polygon"  # polygone régulier
    ARC = "arc"  # segment de disque
    SECTOR = "sector"  # secteur, demi-rond
    POINTS = "points"  # polygone par points


class ShapeAnchor(str, Enum):
    """Point de la forme posé sur la position de l'usinage : le centre, l'origine du repère de la
    forme, ou un des huit points de sa boîte englobante (milieux des côtés et coins). ``u-`` et
    ``u+`` : début et fin de u ; les valeurs sont persistées : jamais renommées."""

    CENTER = "center"  # centre de la boîte englobante
    ORIGIN = "origin"
    U_START = "u-"
    U_END = "u+"
    V_START = "v-"
    V_END = "v+"
    CORNER_START_START = "u-v-"
    CORNER_END_START = "u+v-"
    CORNER_START_END = "u-v+"
    CORNER_END_END = "u+v+"


class ArcMode(str, Enum):
    """Cotes d'un segment de disque ; les valeurs sont persistées : jamais renommées."""

    CHORD = "chord"  # corde et flèche
    RADIUS = "radius"  # rayon et angle


@dataclass(frozen=True)
class Vertex:
    """Sommet d'un polygone par points : (u, v) dans le repère de la forme et rayon d'arrondi
    facultatif (0 : angle vif)."""

    u: float
    v: float
    radius: float = 0.0

    def __post_init__(self) -> None:
        require_finite(self.u, self.v, self.radius)
        if max(abs(self.u), abs(self.v)) > MAX_OFFSET_MM:
            raise MachiningError(OFFSET_TOO_LARGE, {"maximum": mm_text(MAX_OFFSET_MM)})


@dataclass(frozen=True)
class ShapeParams:
    """Cotes d'une forme ; chaque forme lit celles qui la concernent, les autres sont ignorées.

    - rectangle : ``length``, ``width``, ``corner_radius`` ; oblong : ``length`` >= ``width``
    - rond : ``diameter`` ; polygone régulier : ``sides`` (3 à 12), ``diameter`` du cercle
      circonscrit, ou cote sur plats si ``across_flats`` (un côté à plat en bas)
    - triangle : base ``length``, hauteur ``width``, ``apex_offset`` du sommet par rapport au
      milieu de la base (0 : isocèle) ; ``right_angle`` : sommet au bout de la base, du côté du
      signe de ``apex_offset`` (début si 0)
    - arc : corde ``chord`` et flèche ``sagitta`` (``ArcMode.CHORD``), ou ``radius`` et ``angle``
      (``ArcMode.RADIUS``) ; corde à plat en bas, arc vers le haut
    - secteur : ``radius`` et ``angle`` (180 : demi-rond), un côté le long de u
    - points : ``points`` (3 à 64 sommets)

    ``anchor`` : point de la forme posé sur la position ; ``rotation`` : degrés dans le sens
    direct autour de ce point.
    """

    length: float = 100.0
    width: float = 50.0
    corner_radius: float = 0.0
    diameter: float = 50.0
    apex_offset: float = 0.0
    right_angle: bool = False
    sides: int = 6
    across_flats: bool = False
    arc_mode: ArcMode = ArcMode.CHORD
    chord: float = 100.0
    sagitta: float = 25.0
    radius: float = 50.0
    angle: float = 90.0
    points: tuple[Vertex, ...] = ()
    anchor: ShapeAnchor = ShapeAnchor.CENTER
    rotation: float = 0.0

    def __post_init__(self) -> None:
        require_finite(
            self.length,
            self.width,
            self.corner_radius,
            self.diameter,
            self.apex_offset,
            self.chord,
            self.sagitta,
            self.radius,
            self.angle,
            self.rotation,
        )


class ShapeStrategy(Protocol):
    """Calcul d'une forme : son contour dans son propre repère."""

    kind: ShapeKind

    def elements(self, params: ShapeParams) -> Elements:
        """Contour direct, ``MachiningError`` si les cotes sont hors bornes."""
        ...


def checked_size(value: float) -> float:
    """``value`` si c'est une cote permise, ``MachiningError`` sinon."""
    if value < MIN_SIZE_MM:
        raise MachiningError(SHAPE_TOO_SMALL, {"minimum": mm_text(MIN_SIZE_MM)})
    if value > MAX_SIZE_MM:
        raise MachiningError(SHAPE_TOO_LARGE, {"maximum": mm_text(MAX_SIZE_MM)})
    return value


def checked_radius(value: float) -> float:
    """``value`` si c'est un rayon d'angle permis (0 ou au moins :data:`MIN_RADIUS_MM`)."""
    if value != 0.0 and value < MIN_RADIUS_MM:
        raise MachiningError(RADIUS_TOO_SMALL, {"minimum": mm_text(MIN_RADIUS_MM)})
    return value


def _angle(value: float) -> float:
    if not MIN_ANGLE_DEG <= value <= MAX_ANGLE_DEG:
        raise MachiningError(
            ANGLE_RANGE, {"minimum": mm_text(MIN_ANGLE_DEG), "maximum": mm_text(MAX_ANGLE_DEG)}
        )
    return value


def _polygon(points: list[Point2], radii: list[float] | None = None) -> Elements:
    return rounded_polygon(points, radii or [0.0] * len(points))


class _Rectangle:
    kind = ShapeKind.RECTANGLE

    def elements(self, params: ShapeParams) -> Elements:
        length, width = checked_size(params.length), checked_size(params.width)
        radius = checked_radius(params.corner_radius)
        corners = [(0.0, 0.0), (length, 0.0), (length, width), (0.0, width)]
        return _polygon(corners, [radius] * 4)


class _Round:
    kind = ShapeKind.ROUND

    def elements(self, params: ShapeParams) -> Elements:
        radius = checked_size(params.diameter) / 2
        return (
            Arc((0.0, 0.0), radius, radius, 0.0, math.pi),
            Arc((0.0, 0.0), radius, radius, math.pi, 2 * math.pi),
        )


class _Oblong:
    kind = ShapeKind.OBLONG

    def elements(self, params: ShapeParams) -> Elements:
        length, width = checked_size(params.length), checked_size(params.width)
        if length < width:
            raise MachiningError(OBLONG_PROPORTION, {})
        corners = [(0.0, 0.0), (length, 0.0), (length, width), (0.0, width)]
        return _polygon(corners, [width / 2] * 4)  # bouts en demi-cercle


class _Triangle:
    kind = ShapeKind.TRIANGLE

    def elements(self, params: ShapeParams) -> Elements:
        base, height = checked_size(params.length), checked_size(params.width)
        offset = params.apex_offset
        if abs(offset) > MAX_OFFSET_MM:
            raise MachiningError(OFFSET_TOO_LARGE, {"maximum": mm_text(MAX_OFFSET_MM)})
        if params.right_angle:
            offset = base / 2 if offset > 0 else -base / 2
        return _polygon([(0.0, 0.0), (base, 0.0), (base / 2 + offset, height)])


class _RegularPolygon:
    kind = ShapeKind.POLYGON

    def elements(self, params: ShapeParams) -> Elements:
        sides = params.sides
        if (
            not isinstance(sides, int)
            or isinstance(sides, bool)
            or not MIN_SIDES <= sides <= MAX_SIDES
        ):
            raise MachiningError(
                SIDES_RANGE, {"minimum": str(MIN_SIDES), "maximum": str(MAX_SIDES)}
            )
        radius = checked_size(params.diameter) / 2
        if params.across_flats:
            radius /= math.cos(math.pi / sides)
        start = -math.pi / 2 + math.pi / sides  # un côté à plat en bas
        corners = [
            (
                radius * math.cos(start + 2 * math.pi * index / sides),
                radius * math.sin(start + 2 * math.pi * index / sides),
            )
            for index in range(sides)
        ]
        return _polygon(corners)


class _DiscSegment:
    kind = ShapeKind.ARC

    def _dimensions(self, params: ShapeParams) -> tuple[float, float]:
        """Corde et flèche, lues ou déduites du rayon et de l'angle."""
        if params.arc_mode is ArcMode.CHORD:
            return checked_size(params.chord), checked_size(params.sagitta)
        radius, half = checked_size(params.radius), math.radians(_angle(params.angle)) / 2
        return checked_size(2 * radius * math.sin(half)), checked_size(
            radius * (1 - math.cos(half))
        )

    def elements(self, params: ShapeParams) -> Elements:
        chord, sagitta = self._dimensions(params)
        radius = (chord * chord / 4 + sagitta * sagitta) / (2 * sagitta)
        first = math.atan2(radius - sagitta, chord / 2)  # de l'extrémité droite de la corde
        centre = (chord / 2, sagitta - radius)
        return (
            Segment((0.0, 0.0), (chord, 0.0)),
            Arc(centre, radius, radius, first, math.pi - first),
        )


class _Sector:
    kind = ShapeKind.SECTOR

    def elements(self, params: ShapeParams) -> Elements:
        radius, angle = checked_size(params.radius), math.radians(_angle(params.angle))
        arc = Arc((0.0, 0.0), radius, radius, 0.0, angle)
        return (Segment((0.0, 0.0), (radius, 0.0)), arc, Segment(arc.end, (0.0, 0.0)))


class _Points:
    kind = ShapeKind.POINTS

    def elements(self, params: ShapeParams) -> Elements:
        vertices = params.points
        if not MIN_POINTS <= len(vertices) <= MAX_POINTS:
            raise MachiningError(
                POINTS_COUNT, {"minimum": str(MIN_POINTS), "maximum": str(MAX_POINTS)}
            )
        corners = [(vertex.u, vertex.v) for vertex in vertices]
        return _polygon(corners, [checked_radius(vertex.radius) for vertex in vertices])


SHAPES: Final[MappingProxyType[ShapeKind, ShapeStrategy]] = MappingProxyType(
    {
        strategy.kind: strategy
        for strategy in (
            _Rectangle(),
            _Round(),
            _Oblong(),
            _Triangle(),
            _RegularPolygon(),
            _DiscSegment(),
            _Sector(),
            _Points(),
        )
    }
)

_BOX_POSITION: Final = {  # fraction de la boîte englobante (sur u, sur v)
    ShapeAnchor.CENTER: (0.5, 0.5),
    ShapeAnchor.U_START: (0.0, 0.5),
    ShapeAnchor.U_END: (1.0, 0.5),
    ShapeAnchor.V_START: (0.5, 0.0),
    ShapeAnchor.V_END: (0.5, 1.0),
    ShapeAnchor.CORNER_START_START: (0.0, 0.0),
    ShapeAnchor.CORNER_END_START: (1.0, 0.0),
    ShapeAnchor.CORNER_START_END: (0.0, 1.0),
    ShapeAnchor.CORNER_END_END: (1.0, 1.0),
}


def shape(kind: ShapeKind) -> ShapeStrategy:
    """Stratégie de ``kind``."""
    return SHAPES[kind]


def _anchor_point(anchor: ShapeAnchor, section: Section) -> Point2:
    """Point d'ancrage dans le repère de la forme."""
    if anchor is ShapeAnchor.ORIGIN:
        return (0.0, 0.0)
    low, high = section.bounds()
    fraction = _BOX_POSITION[anchor]
    return (
        low[0] + fraction[0] * (high[0] - low[0]),
        low[1] + fraction[1] * (high[1] - low[1]),
    )


def shape_section(kind: ShapeKind, params: ShapeParams) -> Section:
    """Contour de la forme ``kind`` posé sur son point d'ancrage (à l'origine (0, 0)), tourné de
    ``params.rotation`` degrés autour de ce point. ``MachiningError`` si les cotes sont hors
    bornes ou si le contour est impossible (par exemple un polygone par points qui se recoupe)."""
    elements = SHAPES[kind].elements(params)
    anchor = _anchor_point(params.anchor, section_of(elements))
    matrix = rotation(params.rotation)
    shift = (
        -(matrix[0][0] * anchor[0] + matrix[0][1] * anchor[1]),
        -(matrix[1][0] * anchor[0] + matrix[1][1] * anchor[1]),
    )
    return section_of(transformed(elements, matrix, shift))
