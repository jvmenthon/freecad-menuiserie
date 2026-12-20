# SPDX-License-Identifier: LGPL-2.1-or-later
"""Disposition des poignées et des cotes de la forme d'un usinage (retour de jv du 2026-12-10,
maquette D) : ce que dessine la vue 3D, calculé d'après la boîte de la forme. Module privé,
pur (pixels et millimètres), utilisé par :class:`~._shape_editor.ShapeEditor`.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._contour_edit import Dimension, dimension_text
from freecad.menuiserie.core.machining._contour_editor import Screen
from freecad.menuiserie.core.machining._label_spread import Rect, spread_dimensions
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox
from freecad.menuiserie.core.machining._shape_rotation import STEM_PX, angle_text, stem

__all__ = ["DimKey", "ShapeLayout", "dim_value", "no_lock_span", "shape_layout"]

Values = dict[str, Any]
LabelSize = Callable[["DimKey", str], Point2]
SIZE_GAP_PX: Final = 30.0  # écart entre la boîte de la forme et ses cotes de taille
ANGLE_GAP_PX: Final = 30.0  # écart entre la poignée de rotation et sa cote d'angle


class DimKey(str, Enum):
    """Cote de la forme : quatre cotes de position (côté de la pièce) et deux de taille."""

    LEFT = "left"  # début de u
    RIGHT = "right"  # fin de u
    BOTTOM = "bottom"  # début de v
    TOP = "top"  # fin de v
    SIZE_U = "size_u"
    SIZE_V = "size_v"
    ANGLE = "angle"  # rotation de la forme (poignée au bout de sa tige)

    @property
    def axis(self) -> int:
        """Axe de la face (0 : u, 1 : v) de la cote (0 pour l'angle)."""
        return 0 if self in (DimKey.LEFT, DimKey.RIGHT, DimKey.SIZE_U, DimKey.ANGLE) else 1

    @property
    def at_end(self) -> bool:
        """Vrai pour une cote mesurée depuis la fin de l'axe (droite, haut)."""
        return self in (DimKey.RIGHT, DimKey.TOP)


# ordre de pose des étiquettes : les premières gardent leur place
_LABEL_ORDER: Final = (
    DimKey.SIZE_U,
    DimKey.SIZE_V,
    DimKey.ANGLE,
    DimKey.LEFT,
    DimKey.RIGHT,
    DimKey.BOTTOM,
    DimKey.TOP,
)
_LABEL_RANK: Final = {key: rank for rank, key in enumerate(_LABEL_ORDER)}


@dataclass(frozen=True)
class ShapeLayout:
    """Ce que les poignées dessinent : boîte de la forme, poignée du centre, poignées des côtés
    (vide si la taille ne se change pas), cotes de position, de taille et d'angle, la cote dont
    la position se mesure (trait plus épais) et la tige de rotation (pied, poignée ;
    ``None`` si la forme ne tourne pas)."""

    box: tuple[Point2, Point2]
    centre: Point2
    sides: tuple[tuple[DimKey, Point2], ...]
    dims: tuple[tuple[DimKey, Dimension], ...]
    references: frozenset[DimKey]
    stem: tuple[Point2, Point2] | None = None
    diameter: bool = False  # rond ou trou : une seule cote de taille, son diamètre
    # forme tournée : bouts, sur la forme, de chaque cote de taille (traits de rappel de la ligne)
    feet: tuple[tuple[DimKey, Point2, Point2], ...] = ()


def dim_value(box: ShapeBox, key: DimKey, from_center: bool) -> float:
    """Valeur affichée de la cote ``key`` de la forme ``box``."""
    if key is DimKey.ANGLE:
        return box.rotation or 0.0
    if key in (DimKey.SIZE_U, DimKey.SIZE_V):
        return box.own(key.axis)
    axis = key.axis
    point = (
        box.point(axis, key.at_end) + box.mid(axis) if from_center else box.edge(axis, key.at_end)
    )
    return box.extents[axis] - point if key.at_end else point


def stem_of(box: ShapeBox, screen: Screen | None, pixels: float) -> tuple[Point2, Point2] | None:
    """Tige de rotation (pied, bout) de la forme, longue de ``pixels`` à l'écran (en mm sans
    écran) ; ``None`` si la forme ne tourne pas."""
    if box.rotation is None:
        return None
    length = pixels if screen is None else screen.mm(pixels)
    return stem(box.centre, box.rotation, box.radius, length)


def references(values: Values) -> frozenset[DimKey]:
    """Cotes depuis le bord desquelles la position se mesure (aucune pour « Centre »)."""
    found = set()
    for axis, (start, end) in enumerate(((DimKey.LEFT, DimKey.RIGHT), (DimKey.BOTTOM, DimKey.TOP))):
        reference = values.get(f"{AXIS_PREFIX[axis]}Reference")
        if reference == Anchor.START.value:
            found.add(start)
        elif reference == Anchor.END.value:
            found.add(end)
    return frozenset(found)


def _position_dims(
    box: ShapeBox, from_center: bool, gap: float
) -> dict[DimKey, tuple[Point2, Point2]]:
    """Bouts de la ligne de chaque cote, les cotes de taille écartées de la forme de ``gap``."""
    (cu, cv), (eu, ev) = box.middle, box.extents
    u0, u1 = box.edge(0, False), box.edge(0, True)
    v0, v1 = box.edge(1, False), box.edge(1, True)
    ends = ((cu, box.point(0, True) + box.mid(0)), (cv, box.point(1, True) + box.mid(1)))
    inner = ends if from_center else ((u0, u1), (v0, v1))
    sizes = {
        DimKey.SIZE_U: ((u0, v1 + gap), (u1, v1 + gap)),
        DimKey.SIZE_V: ((u1 + gap, v0), (u1 + gap, v1)),
    }
    return {
        DimKey.LEFT: ((0.0, cv), (inner[0][0], cv)),
        DimKey.RIGHT: ((inner[0][1], cv), (eu, cv)),
        DimKey.BOTTOM: ((cu, 0.0), (cu, inner[1][0])),
        DimKey.TOP: ((cu, inner[1][1]), (cu, ev)),
        **(sizes if box.plain is None else _turned_sizes(box, box.plain, gap)),
    }


def _turned_sizes(
    box: ShapeBox, plain: tuple[Point2, Point2], gap: float
) -> dict[DimKey, tuple[Point2, Point2]]:
    """Lignes de cote de la longueur et de la largeur d'une forme tournée : parallèles à ses côtés
    tournés (le haut et la droite de la forme avant rotation, de boîte ``plain``), écartées d'eux de
    ``gap``."""
    (x0, y0), (x1, y1) = plain
    cos, sin = (
        math.cos(math.radians(box.rotation or 0.0)),
        math.sin(math.radians(box.rotation or 0.0)),
    )

    def place(x: float, y: float, away: Point2) -> Point2:
        """Point (``x``, ``y``) de la forme avant rotation, tourné, écarté vers ``away``."""
        return (
            box.centre[0] + cos * x - sin * y + gap * away[0],
            box.centre[1] + sin * x + cos * y + gap * away[1],
        )

    up, right = (-sin, cos), (cos, sin)  # haut et droite de la forme, après rotation
    return {
        DimKey.SIZE_U: (place(x0, y1, up), place(x1, y1, up)),
        DimKey.SIZE_V: (place(x1, y0, right), place(x1, y1, right)),
    }


def _feet(box: ShapeBox, plain: tuple[Point2, Point2]) -> tuple[tuple[DimKey, Point2, Point2], ...]:
    """Bouts, sur la forme tournée, des côtés que mesurent ses cotes de taille."""
    return tuple((key, *ends) for key, ends in _turned_sizes(box, plain, 0.0).items())


def shape_layout(
    box: ShapeBox,
    values: Values,
    from_center: bool,
    screen: Screen | None,
    label_size: LabelSize,
    bounds: Rect | None = None,
) -> ShapeLayout:
    """Dessin de la forme ``box`` et de ses cotes, les cotes de taille écartées de la forme de
    :data:`SIZE_GAP_PX` à l'écran ``screen`` (collées sans écran), les étiquettes écartées les
    unes des autres (``label_size`` : leur taille en pixels) et gardées dans la vue ``bounds``
    (pixels) quand il y a un écran."""
    gap = 0.0 if screen is None else screen.mm(SIZE_GAP_PX)
    (cu, cv) = box.middle
    u0, u1 = box.edge(0, False), box.edge(0, True)
    v0, v1 = box.edge(1, False), box.edge(1, True)
    dims = tuple(  # tailles absentes si elles se règlent dans le panneau seulement
        (key, Dimension(dimension_text(dim_value(box, key, from_center)), *ends))
        for key, ends in _position_dims(box, from_center, gap).items()
        if (box.sizes or key not in (DimKey.SIZE_U, DimKey.SIZE_V))
        and not (key is DimKey.SIZE_V and len(set(box.sizes)) == 1)  # rond, trou : un Ø
    )
    turn = stem_of(box, screen, STEM_PX)
    label = stem_of(box, screen, STEM_PX + ANGLE_GAP_PX)
    if turn is not None and label is not None:  # étiquette au-delà de la poignée
        text = angle_text(box.rotation or 0.0)
        dims = (*dims, (DimKey.ANGLE, Dimension(text, label[1], label[1])))
    sides: tuple[tuple[DimKey, Point2], ...] = ()
    if box.sizes and not box.turned:  # pas de poignée de taille sur une forme tournée
        sides = (
            (DimKey.LEFT, (u0, cv)),
            (DimKey.RIGHT, (u1, cv)),
            (DimKey.BOTTOM, (cu, v0)),
            (DimKey.TOP, (cu, v1)),
        )
    if screen is not None:  # étiquettes écartées : tailles et angle d'abord, puis positions
        handles = [box.middle, *(point for _key, point in sides), *(turn or ())]
        ordered = sorted(dims, key=lambda item: _LABEL_RANK[item[0]])
        dims = spread_dimensions(ordered, screen, label_size, handles, bounds)
    diameter = len(box.sizes) == 2 and len(set(box.sizes)) == 1
    feet = () if box.plain is None else _feet(box, box.plain)
    return ShapeLayout(
        ((u0, v0), (u1, v1)), box.middle, sides, dims, references(values), turn, diameter, feet
    )


def no_lock_span(_key: DimKey, _text: str) -> tuple[float, float]:
    """Cadenas inconnu (contrôleur sans vue) : aucune zone (début après la fin)."""
    return (1.0, -1.0)
