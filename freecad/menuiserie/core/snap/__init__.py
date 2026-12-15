# SPDX-License-Identifier: LGPL-2.1-or-later
"""Accrochage ponctuel d'une nouvelle pièce contre des faces, arêtes ou sommets (J6a, ADR 0011).

Ce module est une façade : il ré-exporte l'API publique des sous-modules. ``features/`` convertit
les formes en cibles (:class:`FaceTarget`, :class:`EdgeTarget`, :class:`VertexTarget`, repères
tangents par :func:`tangent_frame`), appelle :func:`snap`, puis écrit le ``Placement``. Aucun
import de FreeCAD ni de Qt.
"""

from __future__ import annotations

from freecad.menuiserie.core.snap._frames import tangent_frame, turned_in_place
from freecad.menuiserie.core.snap._limit import Axis, DimensionsHits, limit_dimensions
from freecad.menuiserie.core.snap._model import (
    FreeTest,
    Orientation,
    SnapNotice,
    SnapNoticeKind,
    SnapResult,
)
from freecad.menuiserie.core.snap._orientation import (
    all_orientations,
    initial_orientation,
    source_orientation,
    support_rotation,
)
from freecad.menuiserie.core.snap._perpendicular import (
    along_edge,
    face_section,
    footprint,
    owner_aligned_frame,
    perpendicular_orientation,
)
from freecad.menuiserie.core.snap._solve import MAX_TARGETS, snap
from freecad.menuiserie.core.targets import (
    EdgeTarget,
    FaceTarget,
    Frame,
    Target,
    Turn,
    VertexTarget,
)

__all__ = [
    "MAX_TARGETS",
    "Axis",
    "DimensionsHits",
    "EdgeTarget",
    "FaceTarget",
    "Frame",
    "FreeTest",
    "Orientation",
    "SnapNotice",
    "SnapNoticeKind",
    "SnapResult",
    "Target",
    "Turn",
    "VertexTarget",
    "all_orientations",
    "along_edge",
    "face_section",
    "footprint",
    "initial_orientation",
    "limit_dimensions",
    "owner_aligned_frame",
    "perpendicular_orientation",
    "snap",
    "source_orientation",
    "support_rotation",
    "tangent_frame",
    "turned_in_place",
]
