# SPDX-License-Identifier: LGPL-2.1-or-later
"""Genre et nombre d'éléments d'un usinage, pour les résumés (débit, plan de pièce).

Module privé, pur. Le nombre est celui de la description (série comprise) : un élément de la
série entièrement hors de la face, écarté au calcul des solides, y est compté.
"""

from __future__ import annotations

from enum import Enum

from freecad.menuiserie.core.machining._contour_cut import ContourCut
from freecad.menuiserie.core.machining._cutout_params import Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._footprint import Footprint
from freecad.menuiserie.core.machining._sketch_cut import SketchCut

__all__ = ["ToolingKind", "element_count", "tooling_kind"]


class ToolingKind(str, Enum):
    """Genre d'usinage pour un résumé ; l'ordre est celui des résumés."""

    HOLE = "hole"  # trou simple, lamé ou fraisé
    OPENING = "opening"
    EDGE_CUT = "edge_cut"
    NOTCH = "notch"
    GROOVE = "groove"
    CORNER = "corner"
    FOOTPRINT = "footprint"  # empreinte d'une pièce traversante (lot U-i)
    SKETCH = "sketch"  # découpe d'après une esquisse (lot U-f)
    CONTOUR = "contour"  # contour modifiable de la pièce (lot U-g)


_BY_FAMILY = {
    CutoutFamily.OPENING: ToolingKind.OPENING,
    CutoutFamily.EDGE_CUT: ToolingKind.EDGE_CUT,
    CutoutFamily.NOTCH: ToolingKind.NOTCH,
    CutoutFamily.GROOVE: ToolingKind.GROOVE,
    CutoutFamily.CORNER: ToolingKind.CORNER,
}


def tooling_kind(
    description: Drilling | Cutout | Footprint | SketchCut | ContourCut,
) -> ToolingKind:
    """Genre de l'usinage décrit."""
    if isinstance(description, ContourCut):
        return ToolingKind.CONTOUR
    if isinstance(description, SketchCut):
        return ToolingKind.SKETCH
    if isinstance(description, Footprint):
        return ToolingKind.FOOTPRINT
    if isinstance(description, Drilling):
        return ToolingKind.HOLE
    return _BY_FAMILY[description.family]


def element_count(description: Drilling | Cutout | Footprint | SketchCut | ContourCut) -> int:
    """Nombre d'éléments : ceux de la série, les coins traités pour un coin, une empreinte par
    pièce traversante (au moins une)."""
    if isinstance(description, SketchCut | ContourCut):
        return 1
    if isinstance(description, Footprint):
        return max(1, len(description.through))
    if isinstance(description, Cutout) and description.family is CutoutFamily.CORNER:
        return len(description.corner.corners)
    columns, rows = description.series.counts
    return columns * rows
