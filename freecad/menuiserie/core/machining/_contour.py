# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contours plans exacts (segments et arcs de cercle) dans le repère (u, v) d'une face.

Module privé : les briques communes des formes et des découpes. Un contour est une suite
d'éléments ``Segment`` et ``Arc`` de :mod:`freecad.menuiserie.core._extrusion`, mis bout à bout et
orientés dans le sens direct (trigonométrique) : c'est la ``Section`` d'une extrusion.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Final

from freecad.menuiserie.core._extrusion import Arc, Point2, Section, Segment
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    RADIUS_TOO_LARGE,
    MachiningError,
    mm_text,
)

__all__ = [
    "EPSILON_MM",
    "Element",
    "Elements",
    "Matrix2",
    "area",
    "mirror",
    "rotation",
    "rounded_polygon",
    "section_of",
    "transformed",
]

Element = Segment | Arc
Elements = tuple[Element, ...]
Matrix2 = tuple[tuple[float, float], tuple[float, float]]

EPSILON_MM: Final = 1e-9  # longueur sous laquelle un élément est écarté
_COLLINEAR: Final = 1e-9  # angle de virage (rad) sous lequel un sommet est « droit »
_SPIKE: Final = math.pi - 1e-6  # virage de demi-tour : pointe impossible à arrondir


def section_of(elements: Sequence[Element]) -> Section:
    """Section validée ; ``MachiningError`` si le contour est impossible (non fermé, qui se
    recoupe, d'aire nulle…)."""
    try:
        return Section(tuple(elements))
    except ValueError as error:
        raise MachiningError(CONTOUR_INVALID, {}) from error


def area(elements: Elements) -> float:
    """Aire signée du contour, en mm² (> 0 s'il est direct), sans le valider."""
    total = 0.0
    for element in elements:
        if isinstance(element, Segment):
            total += element.start[0] * element.end[1] - element.end[0] * element.start[1]
        else:
            (cx, cy), r = element.center, element.rx
            sweep = (element.first, element.last)
            total += (
                r * cx * (math.sin(sweep[1]) - math.sin(sweep[0]))
                - r * cy * (math.cos(sweep[1]) - math.cos(sweep[0]))
                + r * r * (sweep[1] - sweep[0])
            )
    return total / 2


def rotation(degrees: float) -> Matrix2:
    """Matrice de la rotation directe de ``degrees`` degrés."""
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return ((cos, -sin), (sin, cos))


def mirror(across_u: bool, across_v: bool) -> Matrix2:
    """Symétrie qui inverse u (``across_u``) et/ou v (``across_v``)."""
    return ((-1.0 if across_u else 1.0, 0.0), (0.0, -1.0 if across_v else 1.0))


def _apply(matrix: Matrix2, point: Point2, shift: Point2) -> Point2:
    return (
        matrix[0][0] * point[0] + matrix[0][1] * point[1] + shift[0],
        matrix[1][0] * point[0] + matrix[1][1] * point[1] + shift[1],
    )


def _turned(matrix: Matrix2, arc: Arc, shift: Point2, handedness: float) -> Arc:
    """Arc de cercle transformé (les arcs des formes sont des cercles, ``rx == ry``)."""
    direction = _apply(matrix, (math.cos(arc.first), math.sin(arc.first)), (0.0, 0.0))
    first = math.atan2(direction[1], direction[0])
    sweep = (arc.last - arc.first) * handedness
    return Arc(_apply(matrix, arc.center, shift), arc.rx, arc.ry, first, first + sweep)


def _reversed(element: Element) -> Element:
    if isinstance(element, Segment):
        return Segment(element.end, element.start)
    return Arc(element.center, element.rx, element.ry, element.last, element.first)


def transformed(elements: Elements, matrix: Matrix2, shift: Point2 = (0.0, 0.0)) -> Elements:
    """Contour image de ``elements`` par la rotation ou symétrie ``matrix`` (orthogonale) puis la
    translation ``shift`` ; le sens direct est conservé (un contour retourné est parcouru à
    l'envers)."""
    determinant = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    handedness = 1.0 if determinant > 0 else -1.0
    moved: list[Element] = []
    for element in elements:
        if isinstance(element, Segment):
            moved.append(
                Segment(_apply(matrix, element.start, shift), _apply(matrix, element.end, shift))
            )
        else:
            moved.append(_turned(matrix, element, shift, handedness))
    if handedness < 0:
        moved = [_reversed(element) for element in reversed(moved)]
    return tuple(moved)


def _signed_area(points: Sequence[Point2]) -> float:
    count = len(points)
    return (
        sum(
            points[i][0] * points[(i + 1) % count][1] - points[(i + 1) % count][0] * points[i][1]
            for i in range(count)
        )
        / 2
    )


def _unit(start: Point2, end: Point2) -> tuple[Point2, float]:
    length = math.dist(start, end)
    if length < EPSILON_MM:
        raise MachiningError(CONTOUR_INVALID, {})
    return ((end[0] - start[0]) / length, (end[1] - start[1]) / length), length


class _Fillet:
    """Sommet d'un polygone, éventuellement arrondi : points d'entrée et de sortie, arc,
    longueur de tangente prise sur chacun des deux côtés."""

    def __init__(self, before: Point2, vertex: Point2, after: Point2, radius: float) -> None:
        self.entry = self.exit = vertex
        self.arc: Arc | None = None
        self.tangent = 0.0
        incoming, _ = _unit(before, vertex)
        outgoing, _ = _unit(vertex, after)
        turn = math.atan2(
            incoming[0] * outgoing[1] - incoming[1] * outgoing[0],
            incoming[0] * outgoing[0] + incoming[1] * outgoing[1],
        )
        if radius <= 0 or abs(turn) < _COLLINEAR:
            return
        if abs(turn) > _SPIKE:
            raise MachiningError(CONTOUR_INVALID, {})
        self.tangent = radius * math.tan(abs(turn) / 2)
        self.entry = (
            vertex[0] - incoming[0] * self.tangent,
            vertex[1] - incoming[1] * self.tangent,
        )
        self.exit = (vertex[0] + outgoing[0] * self.tangent, vertex[1] + outgoing[1] * self.tangent)
        side = 1.0 if turn > 0 else -1.0  # le centre est du côté vers lequel le contour tourne
        centre = (
            self.entry[0] - side * incoming[1] * radius,
            self.entry[1] + side * incoming[0] * radius,
        )
        first = math.atan2(self.entry[1] - centre[1], self.entry[0] - centre[0])
        self.arc = Arc(centre, radius, radius, first, first + turn)


def rounded_polygon(points: Sequence[Point2], radii: Sequence[float]) -> Elements:
    """Contour direct du polygone ``points`` dont chaque sommet ``i`` est arrondi du rayon
    ``radii[i]`` (0 : angle vif). Un polygone donné dans le sens horaire est retourné.
    ``MachiningError`` si deux points sont confondus, si l'aire est nulle ou si un rayon est
    trop grand pour les côtés voisins."""
    count = len(points)
    if count < 3 or len(radii) != count or abs(_signed_area(points)) < EPSILON_MM:
        raise MachiningError(CONTOUR_INVALID, {})
    ordered, rays = list(points), list(radii)
    if _signed_area(points) < 0:
        ordered.reverse()
        rays.reverse()
    fillets = [
        _Fillet(ordered[i - 1], ordered[i], ordered[(i + 1) % count], rays[i]) for i in range(count)
    ]
    elements: list[Element] = []
    for index, fillet in enumerate(fillets):
        following = fillets[(index + 1) % count]
        side = math.dist(ordered[index], ordered[(index + 1) % count])
        if fillet.tangent + following.tangent > side + EPSILON_MM:
            raise MachiningError(RADIUS_TOO_LARGE, {"radius": mm_text(max(rays))})
        if fillet.arc is not None:
            elements.append(fillet.arc)
        if math.dist(fillet.exit, following.entry) > EPSILON_MM:
            elements.append(Segment(fillet.exit, following.entry))
    return tuple(elements)
