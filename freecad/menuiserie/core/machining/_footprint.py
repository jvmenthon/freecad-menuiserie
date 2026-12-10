# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte d'une ou de plusieurs pièces traversantes dans une pièce à découper (spécification
§ 5 bis point 3, lot U-i, ADR 0083).

Module privé, pur. Le chemin normal de l'empreinte lit la **forme réelle** de chaque pièce
traversante (côté FreeCAD, ``features/part_machining_footprint_shape``) ; ce module en donne les
bornes (:func:`footprint_limits`) et le **repli sur la boîte** de la pièce traversante, utilisé si
la forme réelle est illisible ou ne s'agrandit pas : l'**intersection** de la boîte de la pièce
traversante, grossie du jeu sur ses six faces, avec la boîte de la pièce à découper, dans le repère
local de cette dernière (la boîte y est posée par les ``Placement`` globaux des deux pièces : elle
suit une rotation ou une pièce en biais). Chaque découpe est un :class:`Polyhedron` convexe : la
boîte de la pièce à découper (limitée en profondeur si l'empreinte est borgne) coupée par les six
plans de la boîte grossie.

Deux pièces ne se touchent que si leurs boîtes **sans jeu** se recouvrent d'une épaisseur au moins
égale à :data:`~core.geometry.CONTACT_TOLERANCE_MM` : un simple contact, ou une pièce voisine
rendue contiguë par le jeu seul, ne découpe rien.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core._polyhedron import Plane, PlanSolid, Polyhedron, clipped_box
from freecad.menuiserie.core.geometry import Box, RigidTransform, Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM
from freecad.menuiserie.core.machining._errors import (
    DEPTH_NEGATIVE,
    MachiningError,
    require_finite,
)
from freecad.menuiserie.core.machining._faces import Face, FaceFrame, PartSize, face_frame
from freecad.menuiserie.core.machining._reference import PlacedBox

__all__ = [
    "DEFAULT_GAP_MM",
    "FOOTPRINT_FAMILY",
    "GAP_RANGE",
    "MAX_GAP_MM",
    "MAX_THROUGH_PARTS",
    "THROUGH_COUNT",
    "Footprint",
    "FootprintLimits",
    "FootprintPlan",
    "check_through_count",
    "facing_face",
    "footprint_limits",
    "footprint_plan",
    "through_centre",
]

FOOTPRINT_FAMILY: Final = "footprint"  # valeur de ``Family``, persistée : jamais renommée
DEFAULT_GAP_MM: Final = 0.5
MAX_GAP_MM: Final = 20.0
MAX_THROUGH_PARTS: Final = 20

GAP_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le jeu doit être compris entre 0 et {maximum} mm."
)
THROUGH_COUNT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une empreinte compte de 1 à {maximum} pièces traversantes."
)
_IDENTITY: Final = RigidTransform.identity()
_AXES: Final = range(3)


@dataclass(frozen=True)
class Footprint:
    """Empreinte : ``gap`` mm de jeu tout autour des pièces traversantes ; ``depth`` mm de
    profondeur depuis ``face`` (0 : débouchant, ``face`` sans effet) ; ``through`` : libellés des
    pièces traversantes (affichage des résumés et du plan de pièce seulement)."""

    face: Face = Face.Z_POS
    depth: float = 0.0
    gap: float = DEFAULT_GAP_MM
    through: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require_finite(self.depth, self.gap)
        if self.depth < 0:
            raise MachiningError(DEPTH_NEGATIVE, {})
        if not 0 <= self.gap <= MAX_GAP_MM:
            raise MachiningError(GAP_RANGE, {"maximum": f"{MAX_GAP_MM:g}"})


@dataclass(frozen=True)
class FootprintPlan:
    """Découpes de l'empreinte : un solide par pièce traversante qui touche la pièce, et le rang
    (dans la liste donnée) de celles qui ne la touchent pas."""

    solids: tuple[PlanSolid, ...]
    apart: tuple[int, ...]


def check_through_count(count: int) -> None:
    """``MachiningError`` si ``count`` n'est pas de 1 à :data:`MAX_THROUGH_PARTS`."""
    if not 1 <= count <= MAX_THROUGH_PARTS:
        raise MachiningError(THROUGH_COUNT, {"maximum": str(MAX_THROUGH_PARTS)})


def _planes(box: Box, gap: float, to_host: RigidTransform) -> tuple[Plane, ...]:
    """Les six plans de ``box`` grossie de ``gap``, dans le repère de la pièce à découper : chaque
    normale sort de la boîte, le demi-espace gardé (:class:`~core._polyhedron.Plane`) est donc
    l'intérieur."""
    planes = []
    for index in _AXES:
        for sign, bound in ((-1.0, box.lo(index) - gap), (1.0, box.hi(index) + gap)):
            centre = [box.center(axis) for axis in _AXES]
            centre[index] = bound
            normal = [0.0, 0.0, 0.0]
            normal[index] = sign
            planes.append(Plane(to_host.apply(Vec3.of(centre)), to_host.rotate(Vec3.of(normal))))
    return tuple(planes)


def _limits(size: PartSize, frame: FaceFrame, depth: float, overrun: float) -> Box:
    """Boîte de la pièce à découper, agrandie de ``overrun`` ; si ``depth`` est donnée et moindre
    que l'épaisseur traversée, limitée à cette profondeur depuis la face (la face dépasse de
    ``overrun``)."""
    ranges = [(-overrun, size.along(index) + overrun) for index in _AXES]
    through = size.along(frame.normal)
    if 0 < depth < through:
        ranges[frame.normal] = (
            (through - depth, through + overrun) if frame.outward > 0 else (-overrun, depth)
        )
    return Box.from_ranges(ranges)


@dataclass(frozen=True)
class FootprintLimits:
    """Bornes d'une empreinte dans le repère local de la pièce à découper : ``real`` la matière
    de la pièce (limitée à la couche de profondeur si l'empreinte est borgne), ``tool`` cette
    boîte agrandie de :data:`OVERRUN_MM` (l'outil dépasse de la pièce : coupe franche), et
    ``layered`` vrai si la profondeur limite la couche (sinon ``tool`` couvre toute la pièce)."""

    real: Box
    tool: Box
    layered: bool


def footprint_limits(size: PartSize, footprint: Footprint) -> FootprintLimits:
    """Bornes de ``footprint`` sur la pièce de cotes ``size`` (face et profondeur)."""
    frame = face_frame(footprint.face)
    layered = 0 < footprint.depth < size.along(frame.normal)
    return FootprintLimits(
        _limits(size, frame, footprint.depth, 0.0),
        _limits(size, frame, footprint.depth, OVERRUN_MM),
        layered,
    )


def footprint_plan(
    size: PartSize,
    footprint: Footprint,
    through: Sequence[PlacedBox],
    host: RigidTransform,
) -> FootprintPlan:
    """Découpes de ``footprint`` dans la pièce de cotes ``size`` posée par ``host`` (son
    ``Placement`` global) pour les pièces traversantes ``through`` (boîte et ``Placement``
    global de chacune). Une pièce qui ne la touche pas n'a pas de solide et figure dans
    ``apart``."""
    limits = footprint_limits(size, footprint)
    real, tool = limits.real, limits.tool
    solids: list[PlanSolid] = []
    apart: list[int] = []
    for rank, item in enumerate(through):
        to_host = host.inverse().compose(item.placement)
        if clipped_box(real, _IDENTITY, _planes(item.box, 0.0, to_host)) is None:
            apart.append(rank)
            continue
        solids.append(Polyhedron(tool, _IDENTITY, _planes(item.box, footprint.gap, to_host)))
    return FootprintPlan(tuple(solids), tuple(apart))


def through_centre(item: PlacedBox, host: RigidTransform) -> Vec3:
    """Centre de la pièce traversante ``item`` dans le repère local de la pièce à découper
    posée par ``host``."""
    to_host = host.inverse().compose(item.placement)
    return to_host.apply(Vec3.of([item.box.center(axis) for axis in _AXES]))


def facing_face(size: PartSize, point: Vec3) -> Face:
    """Face de la pièce de cotes ``size`` du côté de laquelle se trouve ``point`` (repère
    local) : celle de l'axe où il dépasse le plus de la boîte ; ``Z+`` (parement) s'il est
    dedans. Sert à choisir la face d'où se mesure la profondeur d'une empreinte borgne."""
    best, face = 0.0, Face.Z_POS
    for index, letter in enumerate("XYZ"):
        low, high = -point.component(index), point.component(index) - size.along(index)
        for excess, sign in ((low, "-"), (high, "+")):
            if excess > best and math.isfinite(excess):
                best, face = excess, Face(letter + sign)
    return face
