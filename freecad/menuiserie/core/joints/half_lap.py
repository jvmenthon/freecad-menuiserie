# SPDX-License-Identifier: LGPL-2.1-or-later
"""Mi-bois : deux pièces de même épaisseur, à fleur, qui se chevauchent ; chacune est entaillée
sur une partie de l'épaisseur dans leur boîte commune (croix, T ou angle). Posée au contact (bout
contre chant), l'invitée est prolongée à travers l'hôte (ADR 0014)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import ClassVar, Final

from freecad.menuiserie.core._polyhedron import Polyhedron, clipped_box
from freecad.menuiserie.core.contact import Overlap
from freecad.menuiserie.core.geometry import (
    CONTACT_TOLERANCE_MM,
    MAX_OBLIQUE_DEG,
    Axis,
    Box,
    JointError,
    PlacedBlock,
    RigidTransform,
    Vec3,
    is_square,
    moved_axis,
    moved_box,
    relative_transform,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints._base import (
    JointKind,
    JointPlan,
    flag_param,
    length_param,
    mm_round,
    mm_text,
    square_relation,
    validate_params,
)
from freecad.menuiserie.core.joints._bridge import cut_plan, through_host
from freecad.menuiserie.core.joints._links import ContactLinks
from freecad.menuiserie.core.joints._overlap import oblique_overlap
from freecad.menuiserie.core.tolerances import PARALLEL_TOLERANCE

__all__ = ["HALF_LAP_TOO_OBLIQUE", "HalfLapParams", "HalfLapStrategy", "HalfLapValues"]

THICKNESS_AXIS: Final = 2  # épaisseur : axe Z local de chaque pièce
_IDENTITY: Final = RigidTransform.identity()

_ANGLE_SLACK_DEG: Final = 1e-6  # même marge que le contact en biais (core/_oblique_contact)
HALF_LAP_TOO_OBLIQUE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Mi-bois : les deux pièces se croisent à {angle}° de l'équerre ; {maximum}° au plus.",
)
NOT_CROSSING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Mi-bois : dessinez les deux pièces qui se croisent ; elles doivent se chevaucher, ou se "
    "toucher bout contre chant.",
)
NOT_FLUSH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Mi-bois : les deux pièces doivent avoir la même épaisseur et être à fleur."
)
TOO_DEEP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Mi-bois : entaille de {depth} mm pour des pièces de {thickness} mm ; elle doit être moins "
    "profonde que l'épaisseur.",
)


@dataclass(frozen=True)
class HalfLapParams:
    """Paramètres du mi-bois (mm) ; ``depth`` = 0 : moitié de l'épaisseur."""

    depth: float = length_param(0.0)
    flip_side: bool = flag_param(False)

    def __post_init__(self) -> None:
        validate_params(self)


@dataclass(frozen=True)
class HalfLapValues:
    """Valeurs effectives : profondeurs des deux entailles et enlèvements dans le repère de
    chaque pièce."""

    depth: float  # entaille de l'hôte
    guest_depth: float  # entaille de l'invitée : le reste de l'épaisseur
    host_cut: Box | Polyhedron  # repère de l'hôte
    guest_cut: Box | Polyhedron  # repère de l'invitée


class HalfLapStrategy(ContactLinks):
    """L'hôte perd le haut (+Z local) de la boîte commune sur ``depth``, l'invitée le bas sur
    le reste de l'épaisseur ; ``flip_side`` inverse haut et bas."""

    kind: ClassVar[JointKind] = JointKind.HALF_LAP

    def resolve(
        self, host: PlacedBlock, guest: PlacedBlock, params: HalfLapParams
    ) -> HalfLapValues:
        """Profondeurs effectives et entailles des deux pièces (repère de l'invitée posée)."""
        if not is_square(host, guest):
            return _oblique_values(host, guest, params)
        bridge = through_host(host, guest)
        lap = _lap(host, bridge.guest)
        thickness = host.dimensions.thickness
        depth = params.depth or mm_round(thickness / 2)
        if depth >= thickness:
            values = {"depth": mm_text(depth), "thickness": mm_text(thickness)}
            raise JointError(TOO_DEEP, values)
        level = depth if params.flip_side else thickness - depth
        host_range = (0.0, level) if params.flip_side else (level, thickness)
        # Bornes de l'invitée elle-même (à fleur à la tolérance près) : jamais de peau.
        guest_low, guest_high = lap.guest_box.lo(THICKNESS_AXIS), lap.guest_box.hi(THICKNESS_AXIS)
        guest_range = (level, guest_high) if params.flip_side else (guest_low, level)
        guest_cut = lap.common.with_range(THICKNESS_AXIS, *guest_range)
        return HalfLapValues(
            depth=depth,
            guest_depth=thickness - depth,
            host_cut=lap.common.with_range(THICKNESS_AXIS, *host_range),
            guest_cut=moved_box(moved_box(guest_cut, lap.to_host.inverse()), bridge.to_guest),
        )

    def plan(self, host: PlacedBlock, guest: PlacedBlock, params: HalfLapParams) -> JointPlan:
        """Une entaille dans chaque pièce ; l'invitée posée au contact est prolongée."""
        if not is_square(host, guest):
            values = _oblique_values(host, guest, params)
            return JointPlan(host_cuts=(values.host_cut,), guest_cuts=(values.guest_cut,))
        values = self.resolve(host, guest, params)
        return cut_plan(values.host_cut, values.guest_cut, through_host(host, guest))


@dataclass(frozen=True)
class _Lap:
    """Chevauchement vu de l'hôte : boîte commune, boîte de l'invitée, passage invitée → hôte."""

    common: Box
    guest_box: Box
    to_host: RigidTransform


def _lap(host: PlacedBlock, guest: PlacedBlock) -> _Lap:
    """Chevauchement de deux pièces d'épaisseurs parallèles et égales, à fleur ;
    :class:`JointError` sinon (``NOT_SQUARE`` si elles ne sont pas d'équerre)."""
    relation = square_relation(host, guest)
    if not isinstance(relation, Overlap):
        raise JointError(NOT_CROSSING, {})
    to_host = relative_transform(host, guest)
    guest_box = moved_box(guest.local_box(), to_host)
    parallel = moved_axis(to_host, Axis.Z_POS).index == THICKNESS_AXIS
    flush = (
        abs(guest_box.lo(THICKNESS_AXIS)) <= CONTACT_TOLERANCE_MM
        and abs(guest_box.hi(THICKNESS_AXIS) - host.dimensions.thickness) <= CONTACT_TOLERANCE_MM
    )
    if not (parallel and flush):
        raise JointError(NOT_FLUSH, {})
    return _Lap(relation.common, guest_box, to_host)


def _check_crossing_angle(to_host: RigidTransform) -> None:
    """``HALF_LAP_TOO_OBLIQUE`` si les longueurs des deux pièces s'écartent de l'équerre de plus de
    :data:`~.geometry.MAX_OBLIQUE_DEG` (spécification assemblages-en-biais-suite, S1) : à 90° les
    pièces se croisent d'équerre ; à 19° l'une de l'autre, l'écart est de 71°."""
    along = to_host.rotate(Vec3(1.0, 0.0, 0.0))
    between = math.degrees(math.acos(min(1.0, abs(along.x))))  # entre les deux longueurs, 0..90
    deviation = 90.0 - between
    if deviation > MAX_OBLIQUE_DEG + _ANGLE_SLACK_DEG:
        values = {"angle": f"{deviation:.1f}", "maximum": f"{MAX_OBLIQUE_DEG:g}"}
        raise JointError(HALF_LAP_TOO_OBLIQUE, values)


def _oblique_values(host: PlacedBlock, guest: PlacedBlock, params: HalfLapParams) -> HalfLapValues:
    """Mi-bois entre pièces tournées autour de l'épaisseur (ADR 0034) : la boîte commune est
    l'hôte coupé par les quatre faces latérales de l'invitée, partagée à ``level`` en épaisseur."""
    overlap = oblique_overlap(host, guest)
    to_host = overlap.to_host
    if abs(abs(to_host.rotate(Vec3(0.0, 0.0, 1.0)).z) - 1.0) > PARALLEL_TOLERANCE:
        raise JointError(NOT_FLUSH, {})
    zs = [
        to_host.apply(Vec3(x, y, z)).z
        for x in (0.0, 1.0)
        for y in (0.0, 1.0)
        for z in (0.0, guest.dimensions.thickness)
    ]
    thickness = host.dimensions.thickness
    flush = (
        abs(min(zs)) <= CONTACT_TOLERANCE_MM and abs(max(zs) - thickness) <= CONTACT_TOLERANCE_MM
    )
    if not flush:
        raise JointError(NOT_FLUSH, {})
    _check_crossing_angle(to_host)
    depth = params.depth or mm_round(thickness / 2)
    if depth >= thickness:
        values = {"depth": mm_text(depth), "thickness": mm_text(thickness)}
        raise JointError(TOO_DEEP, values)
    level = depth if params.flip_side else thickness - depth
    host_range = (0.0, level) if params.flip_side else (level, thickness)
    guest_range = (level, thickness) if params.flip_side else (0.0, level)
    sides = tuple(
        plane for plane in overlap.guest_faces() if abs(plane.normal.z) < PARALLEL_TOLERANCE
    )
    host_cut = clipped_box(
        overlap.host_box.with_range(THICKNESS_AXIS, *host_range), _IDENTITY, sides
    )
    guest_cut = clipped_box(
        overlap.host_box.with_range(THICKNESS_AXIS, *guest_range), _IDENTITY, sides
    )
    if host_cut is None or guest_cut is None:
        raise JointError(NOT_CROSSING, {})
    return HalfLapValues(
        depth=depth,
        guest_depth=thickness - depth,
        host_cut=host_cut,
        guest_cut=guest_cut.moved(to_host.inverse()),
    )
