# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages d'une pièce seule : perçages, cotes ancrées, séries (ADR 0079, lot U-a).

Python pur, sans FreeCAD et sans rien connaître de ``WoodPart`` : ce paquet prend les cotes de la
pièce (:class:`PartSize`) et la description d'un usinage (:class:`Drilling`) et rend les solides du
plan d'usinage (``PlanSolid``) dans le repère local de la pièce (X = longueur, Y = largeur, Z =
épaisseur). Il ne dépend que de ``core/geometry``, ``core/_polyhedron`` et ``core/i18n``, pour
être réutilisable dans un autre atelier.

C'est une façade : elle ré-exporte l'interface publique des sous-modules, sans logique.
"""

from __future__ import annotations

from freecad.menuiserie.core.machining._anchor import MAX_OFFSET_MM, Anchor, Anchored
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM, Drilling, drilling_solids
from freecad.menuiserie.core.machining._errors import (
    DIAMETER_TOO_LARGE,
    OFFSET_TOO_LARGE,
    OUTSIDE_PART,
    WIDENING_NEGATIVE,
    MachiningError,
)
from freecad.menuiserie.core.machining._faces import (
    FACE_FRAMES,
    Face,
    FaceFrame,
    PartSize,
    face_frame,
)
from freecad.menuiserie.core.machining._holes import (
    COUNTERBORE_DEPTH_MM,
    DEFAULT_COUNTERSINK_DEG,
    DEFAULT_DIAMETER_MM,
    DRILL_POINT_DEG,
    HOLE_FAMILIES,
    MAX_COUNTERSINK_DEG,
    MAX_DIAMETER_MM,
    MIN_COUNTERSINK_DEG,
    MIN_COUNTERSINK_GAP_MM,
    MIN_DIAMETER_MM,
    HoleFamily,
    HoleParams,
    HoleStrategy,
    Segment,
    hole_family,
    tip_height,
)
from freecad.menuiserie.core.machining._presets import (
    SYSTEM32_DEPTH_MM,
    SYSTEM32_DIAMETER_MM,
    SYSTEM32_FIRST_MM,
    SYSTEM32_STEP_MM,
    system32,
)
from freecad.menuiserie.core.machining._series import (
    MAX_SERIES_ELEMENTS,
    MIN_WEB_MM,
    Series,
    SeriesDirection,
    SeriesKind,
    Spacing,
    series_points,
)

__all__ = [
    "COUNTERBORE_DEPTH_MM",
    "DEFAULT_COUNTERSINK_DEG",
    "DEFAULT_DIAMETER_MM",
    "DIAMETER_TOO_LARGE",
    "DRILL_POINT_DEG",
    "FACE_FRAMES",
    "HOLE_FAMILIES",
    "MAX_COUNTERSINK_DEG",
    "MAX_DIAMETER_MM",
    "MAX_OFFSET_MM",
    "MAX_SERIES_ELEMENTS",
    "MIN_COUNTERSINK_DEG",
    "MIN_COUNTERSINK_GAP_MM",
    "MIN_DIAMETER_MM",
    "MIN_WEB_MM",
    "OFFSET_TOO_LARGE",
    "OUTSIDE_PART",
    "OVERRUN_MM",
    "SYSTEM32_DEPTH_MM",
    "SYSTEM32_DIAMETER_MM",
    "SYSTEM32_FIRST_MM",
    "SYSTEM32_STEP_MM",
    "WIDENING_NEGATIVE",
    "Anchor",
    "Anchored",
    "Drilling",
    "Face",
    "FaceFrame",
    "HoleFamily",
    "HoleParams",
    "HoleStrategy",
    "MachiningError",
    "PartSize",
    "Segment",
    "Series",
    "SeriesDirection",
    "SeriesKind",
    "Spacing",
    "drilling_solids",
    "face_frame",
    "hole_family",
    "series_points",
    "system32",
    "tip_height",
]
