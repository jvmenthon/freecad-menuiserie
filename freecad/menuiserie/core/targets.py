# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cibles géométriques et repères communs : repère orthonormé, face, arête, sommet, quart de tour.

Objets valeur immuables, exprimés en coordonnées globales du document (mm) et validés à la
construction (``ValueError`` citant le champ fautif). Ils ne dépendent que de ``geometry`` :
``snap``, ``distance``, ``align``, ``magnet``, ``shaped`` et ``furniture`` les partagent sans
dépendre les uns des autres (audit du 2026-12-06, m2).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final

from freecad.menuiserie.core.geometry import (
    ANGLE_TOLERANCE,
    CONTACT_TOLERANCE_MM,
    Matrix3,
    RigidTransform,
    Vec3,
)
from freecad.menuiserie.core.vectors import cross, dot, is_finite, norm, unit

__all__ = [
    "QUARTER_TURN_X",
    "QUARTER_TURN_Y",
    "QUARTER_TURN_Z",
    "EdgeTarget",
    "FaceTarget",
    "Frame",
    "Target",
    "Turn",
    "VertexTarget",
]

# Quarts de tour directs (+90°) autour des axes X, Y et Z.
QUARTER_TURN_X: Final[Matrix3] = ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
QUARTER_TURN_Y: Final[Matrix3] = ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))
QUARTER_TURN_Z: Final[Matrix3] = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))


def _check_vector(owner: str, field: str, vector: Vec3) -> None:
    if not is_finite(vector):
        raise ValueError(f"{owner}.{field} : coordonnées non finies")


def _unit_axis(field: str, vector: Vec3) -> Vec3:
    _check_vector("Frame", field, vector)
    if abs(norm(vector) - 1.0) > ANGLE_TOLERANCE:
        raise ValueError(f"Frame.{field} : le vecteur doit être unitaire")
    return vector


@dataclass(frozen=True)
class Frame:
    """Repère orthonormé direct ; ``z`` est la normale sortante de la matière.

    Les axes sont renormalisés à la construction (Gram-Schmidt) : ``z = x ∧ y`` exactement.
    """

    origin: Vec3
    x: Vec3
    y: Vec3
    z: Vec3

    def __post_init__(self) -> None:
        _check_vector("Frame", "origin", self.origin)
        x, y, z = _unit_axis("x", self.x), _unit_axis("y", self.y), _unit_axis("z", self.z)
        if max(abs(dot(x, y)), abs(dot(y, z)), abs(dot(x, z))) > ANGLE_TOLERANCE:
            raise ValueError("Frame : les axes x, y et z doivent être orthogonaux")
        if dot(cross(x, y), z) < 1.0 - ANGLE_TOLERANCE:
            raise ValueError("Frame.z : le repère doit être direct (z = x ∧ y)")
        y = unit(y - x.scaled(dot(x, y)))
        object.__setattr__(self, "x", unit(x))
        object.__setattr__(self, "y", y)
        object.__setattr__(self, "z", cross(self.x, y))

    def to_transform(self) -> RigidTransform:
        """Transformation repère de l'élément → repère global."""
        x, y, z = self.x, self.y, self.z
        return RigidTransform(((x.x, y.x, z.x), (x.y, y.y, z.y), (x.z, y.z, z.z)), self.origin)


def _check_name(owner: str, name: str) -> None:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{owner}.name : nom vide")


@dataclass(frozen=True)
class FaceTarget:
    """Face choisie : repère d'appui au coin du rectangle englobant le plus proche du clic."""

    name: str
    frame: Frame
    extent: tuple[float, float]
    planar: bool

    def __post_init__(self) -> None:
        _check_name("FaceTarget", self.name)
        if len(self.extent) != 2 or not all(math.isfinite(v) and v >= 0 for v in self.extent):
            raise ValueError("FaceTarget.extent : deux étendues finies et positives attendues")
        if self.planar and not all(v > 0 for v in self.extent):
            raise ValueError("FaceTarget.extent : une face plane a une étendue non nulle")


@dataclass(frozen=True)
class EdgeTarget:
    """Arête choisie, avec sa face d'appui (normale sortante ``support``, ``inward``) ;
    ``axes`` est le repère de l'objet sélectionné (origine ignorée), dont la pièce reprend la
    rotation quand il est d'équerre avec l'arête (demande de jv)."""

    name: str
    start: Vec3
    end: Vec3
    support: Vec3
    inward: Vec3
    axes: Frame | None = None

    def __post_init__(self) -> None:
        _check_name("EdgeTarget", self.name)
        for field in ("start", "end", "support", "inward"):
            _check_vector("EdgeTarget", field, getattr(self, field))
        direction = self.end - self.start
        if norm(direction) <= CONTACT_TOLERANCE_MM:
            raise ValueError("EdgeTarget.end : extrémités confondues")
        support, inward = self._unit("support", self.support), self._unit("inward", self.inward)
        axis = unit(direction)
        if abs(dot(support, axis)) > ANGLE_TOLERANCE:
            raise ValueError("EdgeTarget.support : doit être perpendiculaire à l'arête")
        if abs(dot(inward, axis)) > ANGLE_TOLERANCE:
            raise ValueError("EdgeTarget.inward : doit être perpendiculaire à l'arête")
        if abs(dot(inward, support)) > ANGLE_TOLERANCE:
            raise ValueError("EdgeTarget.inward : doit être perpendiculaire à support")
        object.__setattr__(self, "support", support)
        object.__setattr__(self, "inward", inward)

    @staticmethod
    def _unit(field: str, vector: Vec3) -> Vec3:
        if abs(norm(vector) - 1.0) > ANGLE_TOLERANCE:
            raise ValueError(f"EdgeTarget.{field} : le vecteur doit être unitaire")
        return unit(vector)


@dataclass(frozen=True)
class VertexTarget:
    """Sommet choisi ; ``axes`` est le repère de l'objet sélectionné (son origine est ignorée)."""

    name: str
    point: Vec3
    axes: Frame

    def __post_init__(self) -> None:
        _check_name("VertexTarget", self.name)
        _check_vector("VertexTarget", "point", self.point)


Target = FaceTarget | EdgeTarget | VertexTarget


class Turn(Enum):
    """Rotation demandée par un bouton du panneau : un quart de tour autour d'un axe (Q1 de jv)."""

    X = "X"
    Y = "Y"
    Z = "Z"

    @property
    def matrix(self) -> Matrix3:
        """Matrice du quart de tour direct autour de l'axe du même nom."""
        return _QUARTER_TURNS[self]


_QUARTER_TURNS: Final[Mapping[Turn, Matrix3]] = MappingProxyType(
    {Turn.X: QUARTER_TURN_X, Turn.Y: QUARTER_TURN_Y, Turn.Z: QUARTER_TURN_Z}
)
