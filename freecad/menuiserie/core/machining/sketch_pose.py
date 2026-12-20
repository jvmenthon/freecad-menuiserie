# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pose de l'esquisse d'une découpe « Sur cette pièce » (``SketchPlacement.PART``, ADR 0089).

Python pur. :func:`sketch_pose` donne la transformation esquisse → repère local de la pièce :
l'origine de l'esquisse est posée au point (u, v) des cotes ancrées de la face, ses axes X et Y
sur les axes u et v de la face, tournés de la rotation de la découpe (rotation propre : un dessin
vu de l'extérieur sur ``X-``, ``Y+`` ou ``Z-`` paraît en miroir, comme les autres formes dans le
repère (u, v) de la face). :func:`fit_to_face` fait l'inverse : position qui reproduit une esquisse
déjà posée, pour passer de « Comme dessinée » à « Sur cette pièce » sans que la découpe bouge.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._shape_rotation import normalized
from freecad.menuiserie.core.machining._sketch_cut import SketchCut, SketchPlacement, sketch_span

__all__ = ["SketchFit", "SketchPlacement", "SketchPose", "fit_to_face", "sketch_pose"]

_AXES: Final = range(3)
_DECIMALS: Final = 6  # arrondi d'une position ou d'un angle déduits (bruit de calcul)
_FLAT_MIN: Final = 1e-9  # longueur de X projeté sur la face en deçà de laquelle l'angle est 0


def _unit(axis: int) -> Vec3:
    """Vecteur unitaire de l'axe local ``axis``."""
    return Vec3(0.0, 0.0, 0.0).with_component(axis, 1.0)


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return Vec3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x)


@dataclass(frozen=True)
class SketchPose:
    """Repère de l'esquisse dans le repère local de la pièce (mode ``part``) : ``origin`` est
    l'image de l'origine de l'esquisse, ``x_axis``, ``y_axis`` et ``z_axis`` celles de ses axes
    (rotation propre : jamais de miroir)."""

    origin: Vec3
    x_axis: Vec3
    y_axis: Vec3
    z_axis: Vec3

    def apply(self, x: float, y: float) -> Vec3:
        """Point (``x``, ``y``) de l'esquisse (plan Z = 0) dans le repère local de la pièce."""
        return self.origin + self.x_axis.scaled(x) + self.y_axis.scaled(y)

    def rows(self) -> tuple[float, ...]:
        """Trois premières lignes (12 réels) de la matrice homogène 4 x 4 de la pose, par lignes :
        colonnes X, Y, Z de l'esquisse puis translation."""
        columns = (self.x_axis, self.y_axis, self.z_axis, self.origin)
        return tuple(column.component(row) for row in _AXES for column in columns)


def sketch_pose(size: PartSize, cut: SketchCut) -> SketchPose:
    """Pose de l'esquisse de ``cut`` (mode ``part``) sur la pièce de cotes ``size`` : l'origine
    est au point (u, v) des cotes ancrées de la face, dans le plan de départ de l'extrusion
    (:func:`sketch_span`) ; X et Y sont les axes u et v de la face tournés de ``cut.rotation``."""
    frame = face_frame(cut.face)
    extent_u, extent_v = frame.extent(size)
    origin = (
        Vec3(0.0, 0.0, 0.0)
        .with_component(frame.u, cut.u.resolve(extent_u))
        .with_component(frame.v, cut.v.resolve(extent_v))
        .with_component(frame.normal, sketch_span(size, cut).plane)
    )
    angle = math.radians(cut.rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    along_u, along_v = _unit(frame.u), _unit(frame.v)
    x_axis = along_u.scaled(cos) + along_v.scaled(sin)
    y_axis = along_u.scaled(-sin) + along_v.scaled(cos)
    return SketchPose(origin, x_axis, y_axis, _cross(x_axis, y_axis))


@dataclass(frozen=True)
class SketchFit:
    """Position (mode ``part``) qui reproduit une esquisse posée : cotes ancrées depuis le début
    (``u``, ``v``) et rotation en degrés. ``mirrored`` : l'esquisse regarde la face de l'autre côté
    (son dessin est en miroir dans le repère de la face) ; l'origine et la direction de X sont
    reproduites, pas le miroir."""

    u: Anchored
    v: Anchored
    rotation: float
    mirrored: bool


def fit_to_face(size: PartSize, face: Face, origin: Vec3, x_axis: Vec3, y_axis: Vec3) -> SketchFit:
    """Position qui pose, sur ``face`` de la pièce de cotes ``size``, l'esquisse dont l'origine et
    les axes X et Y (repère local de la pièce) sont donnés : passage de « Comme dessinée » à « Sur
    cette pièce » sans que la découpe bouge. Le décalage est mesuré depuis le début des axes u et
    v. ``MachiningError`` si l'origine est à plus de ``MAX_OFFSET_MM`` de la face."""
    frame = face_frame(face)
    flat_x = (x_axis.component(frame.u), x_axis.component(frame.v))
    flat_y = (y_axis.component(frame.u), y_axis.component(frame.v))
    turned = math.hypot(*flat_x) > _FLAT_MIN
    angle = normalized(math.degrees(math.atan2(flat_x[1], flat_x[0]))) if turned else 0.0
    return SketchFit(
        Anchored(Anchor.START, round(origin.component(frame.u), _DECIMALS) + 0.0),
        Anchored(Anchor.START, round(origin.component(frame.v), _DECIMALS) + 0.0),
        round(angle, _DECIMALS) + 0.0,
        flat_x[0] * flat_y[1] - flat_x[1] * flat_y[0] < 0,
    )
