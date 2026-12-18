# SPDX-License-Identifier: LGPL-2.1-or-later
"""Solides à retirer d'une pièce pour une découpe (spécification § 4.2, 4.4, 5, 6).

Le calcul ne connaît de la pièce que ses cotes (:class:`~._faces.PartSize`) : il rend des
``Extrusion`` (contour plan exact, segments et arcs, extrudé perpendiculairement à la face, vers la
matière) dans le repère local. Les familles non bornées (lumière, rainure) dépassent de
:data:`~._drilling.OVERRUN_MM` hors de la face d'entrée (et de la face de sortie quand elles
débouchent) pour des booléennes propres, comme les perçages ; les familles bornées (encoche,
découpe de bord, coin) restent dans la boîte de la pièce, face contre face, pour ne jamais
retirer un tenon rapporté.
"""

from __future__ import annotations

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core.geometry import Axis
from freecad.menuiserie.core.machining._cutout_families import cutout_family
from freecad.menuiserie.core.machining._cutout_params import Cutout
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM
from freecad.menuiserie.core.machining._errors import (
    DEPTH_TOO_LARGE,
    OUTSIDE_PART,
    MachiningError,
    mm_text,
)
from freecad.menuiserie.core.machining._faces import PartSize, face_frame

__all__ = ["cutout_solids"]


def _span(depth: float, through: float, bounded: bool) -> tuple[float, float]:
    """Profondeur de départ (négative : hors de la face) et longueur de l'outil. ``depth`` 0 ou
    épaisseur traversée : débouchant."""
    exits = depth == 0.0 or depth >= through - OVERRUN_MM / 10
    reach = through if exits else depth
    if bounded:
        return 0.0, reach
    return -OVERRUN_MM, reach + OVERRUN_MM + (OVERRUN_MM if exits else 0.0)


def cutout_solids(part_size: PartSize, description: Cutout) -> tuple[Extrusion, ...]:
    """Solides à retirer de la pièce de cotes ``part_size`` pour ``description``, dans son repère
    local.

    Un élément de la série entièrement hors de la face est écarté ; si tous le sont,
    ``MachiningError`` (usinage entièrement hors de la pièce) ; un élément en partie hors de la
    face est permis (non borné) ou limité à la pièce (borné). ``MachiningError`` aussi pour toute
    borne dépassée (spécification § 10).
    """
    frame = face_frame(description.face)
    through = frame.through(part_size)
    strategy = cutout_family(description.family)
    depth = 0.0 if strategy.through_only else description.depth
    if depth > through:
        raise MachiningError(
            DEPTH_TOO_LARGE, {"depth": mm_text(depth, through), "through": mm_text(through)}
        )
    placed = strategy.contours(description, frame.extent(part_size))
    if not placed:
        raise MachiningError(OUTSIDE_PART, {})
    start, length = _span(depth, through, strategy.bounded)
    u_axis = Axis.of(frame.u, 1).unit()
    v_axis = Axis.of(frame.v, 1).unit()
    return tuple(
        Extrusion(
            section,
            frame.point(part_size, at[0], at[1], start),
            u_axis,
            v_axis,
            frame.inward.unit(),
            length,
        )
        for section, at in placed
    )
