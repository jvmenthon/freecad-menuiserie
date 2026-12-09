# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages d'une pièce seule : perçages, découpes, cotes ancrées, séries (ADR 0083, U-a à U-c).

Python pur, sans FreeCAD et sans rien connaître de ``WoodPart`` : ce paquet prend les cotes de la
pièce (:class:`PartSize`) et la description d'un usinage (:class:`Drilling`, :class:`Cutout`) et
rend les solides du plan d'usinage (``PlanSolid`` : cylindres et cônes pour les perçages, contours
plans extrudés pour les découpes) dans le repère local de la pièce (X = longueur, Y = largeur, Z =
épaisseur). Il ne dépend que de ``core/geometry``, ``core/_polyhedron``, ``core/_extrusion`` et
``core/i18n``, pour être réutilisable dans un autre atelier.

C'est une façade : elle ré-exporte l'interface publique des sous-modules, sans logique.
"""

from __future__ import annotations

from freecad.menuiserie.core.machining._anchor import MAX_OFFSET_MM, Anchor, Anchored
from freecad.menuiserie.core.machining._cutout_params import (
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    GrooveParams,
    NotchParams,
    NotchSide,
)
from freecad.menuiserie.core.machining._cutouts import cutout_solids
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM, Drilling, drilling_solids
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    DIAMETER_TOO_LARGE,
    OFFSET_TOO_LARGE,
    OUTSIDE_PART,
    SERIES_UNSUPPORTED,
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
from freecad.menuiserie.core.machining._properties import (
    PROPERTY_CHOICES,
    PROPERTY_DEFAULTS,
    PROPERTY_FAMILIES,
    Description,
    description_from_values,
    description_solids,
    is_drilling_family,
    values_from_description,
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
from freecad.menuiserie.core.machining._shapes import (
    MAX_ANGLE_DEG,
    MAX_POINTS,
    MAX_SIDES,
    MAX_SIZE_MM,
    MIN_ANGLE_DEG,
    MIN_POINTS,
    MIN_RADIUS_MM,
    MIN_SIDES,
    MIN_SIZE_MM,
    SHAPES,
    ArcMode,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    ShapeStrategy,
    Vertex,
    shape,
    shape_section,
)
from freecad.menuiserie.core.machining._summary import ToolingKind, element_count, tooling_kind
from freecad.menuiserie.core.machining._text import FACE_NAMES, machining_text

__all__ = [
    "CONTOUR_INVALID",
    "COUNTERBORE_DEPTH_MM",
    "DEFAULT_COUNTERSINK_DEG",
    "DEFAULT_DIAMETER_MM",
    "DIAMETER_TOO_LARGE",
    "DRILL_POINT_DEG",
    "FACE_FRAMES",
    "FACE_NAMES",
    "HOLE_FAMILIES",
    "MAX_ANGLE_DEG",
    "MAX_COUNTERSINK_DEG",
    "MAX_DIAMETER_MM",
    "MAX_OFFSET_MM",
    "MAX_POINTS",
    "MAX_SERIES_ELEMENTS",
    "MAX_SIDES",
    "MAX_SIZE_MM",
    "MIN_ANGLE_DEG",
    "MIN_COUNTERSINK_DEG",
    "MIN_COUNTERSINK_GAP_MM",
    "MIN_DIAMETER_MM",
    "MIN_POINTS",
    "MIN_RADIUS_MM",
    "MIN_SIDES",
    "MIN_SIZE_MM",
    "MIN_WEB_MM",
    "OFFSET_TOO_LARGE",
    "OUTSIDE_PART",
    "OVERRUN_MM",
    "PROPERTY_CHOICES",
    "PROPERTY_DEFAULTS",
    "PROPERTY_FAMILIES",
    "SERIES_UNSUPPORTED",
    "SHAPES",
    "SYSTEM32_DEPTH_MM",
    "SYSTEM32_DIAMETER_MM",
    "SYSTEM32_FIRST_MM",
    "SYSTEM32_STEP_MM",
    "WIDENING_NEGATIVE",
    "Anchor",
    "Anchored",
    "ArcMode",
    "Corner",
    "CornerKind",
    "CornerParams",
    "Cutout",
    "CutoutFamily",
    "Description",
    "Drilling",
    "Face",
    "FaceFrame",
    "GrooveParams",
    "HoleFamily",
    "HoleParams",
    "HoleStrategy",
    "MachiningError",
    "NotchParams",
    "NotchSide",
    "PartSize",
    "Segment",
    "Series",
    "SeriesDirection",
    "SeriesKind",
    "ShapeAnchor",
    "ShapeKind",
    "ShapeParams",
    "ShapeStrategy",
    "Spacing",
    "ToolingKind",
    "Vertex",
    "cutout_solids",
    "description_from_values",
    "description_solids",
    "drilling_solids",
    "element_count",
    "face_frame",
    "hole_family",
    "is_drilling_family",
    "machining_text",
    "series_points",
    "shape",
    "shape_section",
    "system32",
    "tip_height",
    "tooling_kind",
    "values_from_description",
]
