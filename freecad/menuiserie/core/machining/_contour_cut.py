# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour modifiable d'une pièce (spécification § 5 ter, lot U-g, ADR 0083 décision 7).

Module privé, pur. Une planche reste une boîte tant qu'on ne touche pas à son contour : le
contour est un usinage de famille ``contour``, un polygone fermé de points (u, v) **ancrés**
(début, milieu ou fin de chaque axe, comme toute cote ancrée) dont chaque sommet peut être arrondi
d'un rayon, posé sur une grande face (parement ou contre-parement). La matière **hors du contour**
est enlevée sur toute l'épaisseur, bornée à la boîte de la brute : un tenon rapporté qui dépasse
n'est jamais touché, et les points restent dans le rectangle de la face (on ne fait qu'enlever de
la matière ; pour agrandir la pièce, on change ses cotes et les points ancrés suivent).

Ce module décrit (:class:`ContourCut`, :class:`ContourPoint`), valide (:func:`check_contour` :
face, nombre de points, points dans la brute, contour simple) et donne le contour gardé
(:func:`contour_elements`) et son prisme (:func:`contour_prism`) ; la matière enlevée (la boîte de
la brute moins ce prisme) est calculée côté FreeCAD (``features/part_machining_contour``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from freecad.menuiserie.core._extrusion import Extrusion, Point2
from freecad.menuiserie.core.geometry import Axis
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._clip import clipped
from freecad.menuiserie.core.machining._contour import (
    EPSILON_MM,
    Elements,
    area,
    rounded_polygon,
    section_of,
)
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    POINTS_COUNT,
    MachiningError,
    require_finite,
)
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._shapes import MAX_POINTS, MIN_POINTS, checked_radius

__all__ = [
    "CONTOUR_FACES",
    "CONTOUR_FAMILY",
    "CONTOUR_OUTSIDE",
    "ContourCut",
    "ContourPoint",
    "anchored_at",
    "check_contour",
    "contour_elements",
    "contour_extents",
    "contour_points",
    "contour_prism",
    "removes_nothing",
]

CONTOUR_FAMILY: Final = "contour"  # valeur de ``Family``, persistée : jamais renommée
CONTOUR_FACES: Final = (Face.Z_POS, Face.Z_NEG)  # grandes faces seulement (jv, 2026-12-09)
_INSIDE_MM: Final = 1e-6  # tolérance du contrôle « point dans la brute »

CONTOUR_FACE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le contour se pose sur le parement ou le contre-parement (une grande face) seulement.",
)
CONTOUR_OUTSIDE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le point {number} est hors de la pièce : le contour reste dans la brute (pour agrandir la "
    "pièce, changez ses cotes).",
)


@dataclass(frozen=True)
class ContourPoint:
    """Sommet du contour : position ancrée sur u et sur v, rayon d'arrondi (0 : angle vif)."""

    u: Anchored
    v: Anchored
    radius: float = 0.0

    def __post_init__(self) -> None:
        require_finite(self.radius)
        checked_radius(self.radius)

    def resolve(self, extents: tuple[float, float]) -> Point2:
        """Position (u, v) en mm pour une face d'étendues ``extents``."""
        return self.u.resolve(extents[0]), self.v.resolve(extents[1])


def _corners() -> tuple[ContourPoint, ...]:
    """Les quatre coins de la face, sens direct : (début, début), (fin, début), (fin, fin),
    (début, fin) ; la fin est mesurée depuis la fin, donc elle suit une pièce qui s'allonge."""
    start, end = Anchored(Anchor.START, 0.0), Anchored(Anchor.END, 0.0)
    return (
        ContourPoint(start, start),
        ContourPoint(end, start),
        ContourPoint(end, end),
        ContourPoint(start, end),
    )


@dataclass(frozen=True)
class ContourCut:
    """Contour d'une pièce : ``points`` (3 à 64, dans l'ordre du pourtour) sur ``face``. Sans
    argument : les quatre coins de ``Z+``, c'est-à-dire la pièce entière, rien n'est enlevé."""

    points: tuple[ContourPoint, ...] = field(default_factory=_corners)
    face: Face = Face.Z_POS

    def __post_init__(self) -> None:
        if self.face not in CONTOUR_FACES:
            raise MachiningError(CONTOUR_FACE, {})
        if not MIN_POINTS <= len(self.points) <= MAX_POINTS:
            raise MachiningError(
                POINTS_COUNT, {"minimum": str(MIN_POINTS), "maximum": str(MAX_POINTS)}
            )


def anchored_at(reference: Anchor, position: float, extent: float) -> Anchored:
    """Cote ancrée sur ``reference`` qui désigne ``position`` mm (depuis le début) sur un axe de
    ``extent`` mm : l'inverse de :meth:`Anchored.resolve`."""
    if reference is Anchor.START:
        return Anchored(reference, position)
    if reference is Anchor.END:
        return Anchored(reference, extent - position)
    return Anchored(reference, position - extent / 2)


def contour_extents(size: PartSize, face: Face = Face.Z_POS) -> tuple[float, float]:
    """Étendues (u, v) de la face du contour, en mm."""
    return face_frame(face).extent(size)


def contour_points(cut: ContourCut, size: PartSize) -> tuple[Point2, ...]:
    """Positions (u, v) des points de ``cut`` sur une pièce de cotes ``size``, en mm."""
    extents = contour_extents(size, cut.face)
    return tuple(point.resolve(extents) for point in cut.points)


def _require_inside(points: tuple[Point2, ...], extents: tuple[float, float]) -> None:
    for number, (u, v) in enumerate(points, start=1):
        if not (
            -_INSIDE_MM <= u <= extents[0] + _INSIDE_MM
            and -_INSIDE_MM <= v <= extents[1] + _INSIDE_MM
        ):
            raise MachiningError(CONTOUR_OUTSIDE, {"number": str(number)})


def check_contour(cut: ContourCut, size: PartSize) -> Elements:
    """Contour gardé de ``cut`` sur ``size`` (segments et arcs, sens direct) ; ``MachiningError``
    si un point sort de la brute, si deux points sont confondus ou alignés, si un côté en recoupe
    un autre ou si un rayon est trop grand pour ses côtés."""
    extents = contour_extents(size, cut.face)
    points = contour_points(cut, size)
    _require_inside(points, extents)
    elements = rounded_polygon(points, [point.radius for point in cut.points])
    section_of(elements)  # contour simple, ``MachiningError`` sinon
    return elements


def contour_elements(size: PartSize, cut: ContourCut) -> Elements:
    """Contour gardé de ``cut``, borné au rectangle de la face (rien ne dépasse la brute)."""
    elements = check_contour(cut, size)
    bounded = clipped(elements, contour_extents(size, cut.face))
    if bounded is None:
        raise MachiningError(CONTOUR_INVALID, {})
    return bounded


def removes_nothing(size: PartSize, cut: ContourCut) -> bool:
    """Vrai si le contour est la face entière : aucune matière n'est enlevée."""
    extents = contour_extents(size, cut.face)
    return abs(area(contour_elements(size, cut)) - extents[0] * extents[1]) <= EPSILON_MM * 1e3


def contour_prism(size: PartSize, cut: ContourCut) -> Extrusion:
    """Prisme de la matière **gardée** : le contour extrudé sur l'épaisseur, dépassant de
    ``OVERRUN_MM`` de chaque côté. La matière enlevée est la boîte de la brute moins ce prisme."""
    frame = face_frame(cut.face)
    through = frame.through(size)
    return Extrusion(
        section_of(contour_elements(size, cut)),
        frame.point(size, 0.0, 0.0, -OVERRUN_MM),
        Axis.of(frame.u, 1).unit(),
        Axis.of(frame.v, 1).unit(),
        frame.inward.unit(),
        through + 2 * OVERRUN_MM,
    )
