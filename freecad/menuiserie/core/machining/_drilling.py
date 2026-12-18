# SPDX-License-Identifier: LGPL-2.1-or-later
"""Description d'un perçage et solides du plan d'usinage (spécification § 4.1, 4.4, 5, 6).

Le calcul ne connaît de la pièce que ses cotes (:class:`~._faces.PartSize`) : il rend des
``PlanSolid`` dans le repère local, axe perpendiculaire à la face, entrant dans la matière. Chaque
solide dépasse de :data:`OVERRUN_MM` hors de la face d'entrée (et de la face de sortie quand le
trou débouche) pour des booléennes propres, comme les assemblages.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Final

from freecad.menuiserie.core._polyhedron import Cone, PlanSolid
from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM, Cylinder
from freecad.menuiserie.core.machining._anchor import Anchored
from freecad.menuiserie.core.machining._errors import OUTSIDE_PART, MachiningError
from freecad.menuiserie.core.machining._faces import Face, FaceFrame, PartSize, face_frame
from freecad.menuiserie.core.machining._holes import (
    HoleFamily,
    HoleParams,
    Segment,
    hole_family,
)
from freecad.menuiserie.core.machining._series import Series, series_points

__all__ = ["OVERRUN_MM", "Drilling", "drilling_solids"]

OVERRUN_MM: Final = CONTACT_TOLERANCE_MM  # 0,01 mm hors des faces d'entrée et de sortie


@dataclass(frozen=True)
class Drilling:
    """Un perçage (série comprise) : famille, face, cotes ancrées du premier élément sur u et v,
    paramètres et série (les paramètres de lamage et de fraisure sont ignorés pour la famille
    ``HOLE``). Valeurs par défaut : trou Ø 8 débouchant, centré sur la face ``Z+``."""

    family: HoleFamily = HoleFamily.HOLE
    face: Face = Face.Z_POS
    u: Anchored = field(default_factory=Anchored)
    v: Anchored = field(default_factory=Anchored)
    params: HoleParams = field(default_factory=HoleParams)
    series: Series = field(default_factory=Series)


def _lengthened(segment: Segment, through: float) -> Segment:
    """``segment`` prolongé de :data:`OVERRUN_MM` hors de la face où il débouche (entrée à la
    profondeur 0, sortie à ``through``), sans changer la pente d'un cône."""
    # ``segment.length`` > 0 : épaisseur > 0, profondeurs > 0, pointe > 0 et fraisure d'au moins
    # 0,1 mm de plus que le trou (voir ``_holes``), donc la division est sûre.
    slope = (segment.end_radius - segment.start_radius) / segment.length
    start, end = segment.start, segment.end
    start_radius, end_radius = segment.start_radius, segment.end_radius
    if start <= 0.0:
        start -= OVERRUN_MM
        start_radius -= slope * OVERRUN_MM
    if end >= through - OVERRUN_MM / 10:
        end += OVERRUN_MM
        end_radius += slope * OVERRUN_MM
    return Segment(start, end - start, start_radius, end_radius)


def _solid(
    frame: FaceFrame, size: PartSize, centre: tuple[float, float], part: Segment
) -> PlanSolid:
    """Cylindre ou cône du tronçon ``part`` pour un perçage centré en ``centre`` (u, v)."""
    base = frame.point(size, centre[0], centre[1], part.start)
    if part.start_radius == part.end_radius:
        return Cylinder(base, frame.inward, part.start_radius, part.length)
    return Cone(base, frame.inward, part.start_radius, part.end_radius, part.length)


def _inside_face(centre: tuple[float, float], radius: float, extents: tuple[float, float]) -> bool:
    """Vrai si le disque de rayon ``radius`` recouvre le rectangle de la face (au moins un peu)."""
    gaps = (max(-centre[axis], 0.0, centre[axis] - extents[axis]) for axis in (0, 1))
    return math.hypot(*gaps) < radius


def drilling_solids(part_size: PartSize, description: Drilling) -> tuple[PlanSolid, ...]:
    """Solides à retirer de la pièce de cotes ``part_size`` pour ``description``, dans son repère
    local.

    Un élément de la série entièrement hors de la face est écarté ; si tous le sont,
    ``MachiningError`` (usinage entièrement hors de la pièce) ; un élément en partie hors de la
    face est permis. ``MachiningError`` aussi pour toute borne dépassée (spécification § 10).
    """
    frame = face_frame(description.face)
    through = frame.through(part_size)
    strategy = hole_family(description.family)
    parts = tuple(
        _lengthened(part, through) for part in strategy.segments(description.params, through)
    )
    footprint = strategy.footprint(description.params)
    extents = frame.extent(part_size)
    points = series_points(description.series, (description.u, description.v), extents, footprint)
    kept = [point for point in points if _inside_face(point, footprint / 2, extents)]
    if not kept:
        raise MachiningError(OUTSIDE_PART, {})
    return tuple(_solid(frame, part_size, point, part) for point in kept for part in parts)
