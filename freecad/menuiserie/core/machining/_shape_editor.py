# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôleur de la forme d'un perçage ou d'une découpe dans la vue 3D (retour de jv du
2026-12-10, maquette D).

Module privé, pur : sans Coin3D ni Qt, testable sans FreeCAD. La vue 3D n'est connue que par
l'interface :class:`~freecad.menuiserie.core.machining.Screen` (pixel ↔ plan de la face), comme
pour le contour. Il travaille sur le **dictionnaire des valeurs du panneau** (celui de
``_form_values``) et rend des valeurs modifiées au rappel ``apply`` :

- une poignée au centre (le point de pose de la forme) la **déplace**, aimantée au millimètre,
  aux bords et au milieu de la pièce ;
- une poignée au milieu de chaque côté de sa boîte **change sa taille**, le côté opposé restant
  en place (formes à cotes proportionnelles seulement, sans rotation) ;
- quatre **cotes de position** (gauche, droite, bas, haut) mesurées depuis le centre de la forme
  (:attr:`ShapeEditor.from_center`, par défaut) ou depuis son bord extérieur, et deux cotes de
  taille. Une cote cliquée se tape (:meth:`ShapeEditor.type_value`) ; une cote de position fixe
  alors le bord de la pièce depuis lequel la position se mesure (« Du début » ou « De la fin »).

Un geste refusé par le calcul ou par le document garde la dernière forme valide et son message.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._contour_edit import (
    SNAP_PX,
    Dimension,
    dimension_text,
    snapped,
)
from freecad.menuiserie.core.machining._contour_editor import GRAB_PX, LABEL_HALF_PX, Screen
from freecad.menuiserie.core.machining._cutout_params import Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._holes import HoleFamily, hole_family
from freecad.menuiserie.core.machining._shapes import ShapeKind, shape_section

__all__ = ["DimKey", "ShapeBox", "ShapeEditor", "ShapeLayout", "shape_box"]

Values = dict[str, Any]
Apply = Callable[[Values], None]
SIZE_GAP_PX: Final = 22.0  # écart entre la boîte de la forme et ses cotes de taille
_MIN_SIZE_MM: Final = 1.0
# Propriétés de taille d'une forme sur u et sur v, proportionnelles à sa boîte.
_SIZE_PROPERTIES: Final = {
    ShapeKind.RECTANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.OBLONG: ("ShapeLength", "ShapeWidth"),
    ShapeKind.TRIANGLE: ("ShapeLength", "ShapeWidth"),
    ShapeKind.ROUND: ("ShapeDiameter", "ShapeDiameter"),
}
_FAMILIES_WITH_SHAPE: Final = (CutoutFamily.OPENING, CutoutFamily.EDGE_CUT)


class DimKey(str, Enum):
    """Cote de la forme : quatre cotes de position (côté de la pièce) et deux de taille."""

    LEFT = "left"  # début de u
    RIGHT = "right"  # fin de u
    BOTTOM = "bottom"  # début de v
    TOP = "top"  # fin de v
    SIZE_U = "size_u"
    SIZE_V = "size_v"

    @property
    def axis(self) -> int:
        """Axe de la face (0 : u, 1 : v) de la cote."""
        return 0 if self in (DimKey.LEFT, DimKey.RIGHT, DimKey.SIZE_U) else 1

    @property
    def at_end(self) -> bool:
        """Vrai pour une cote mesurée depuis la fin de l'axe (droite, haut)."""
        return self in (DimKey.RIGHT, DimKey.TOP)


_POSITION_KEYS: Final = (DimKey.LEFT, DimKey.RIGHT, DimKey.BOTTOM, DimKey.TOP)
_PREFIX: Final = ("U", "V")


@dataclass(frozen=True)
class ShapeBox:
    """Forme posée sur la face : point de pose (centre), étendue de sa boîte autour de lui
    (``low`` ≤ 0 ≤ ``high`` sur u et v), étendue de la face et propriétés de taille (vide :
    taille non modifiable à la souris)."""

    centre: Point2
    low: Point2
    high: Point2
    extents: Point2
    sizes: tuple[str, ...]

    def edge(self, axis: int, at_end: bool) -> float:
        """Bord de la boîte sur ``axis`` : de fin si ``at_end``, de début sinon."""
        return self.centre[axis] + (self.high if at_end else self.low)[axis]

    def size(self, axis: int) -> float:
        """Taille de la boîte sur ``axis``."""
        return self.high[axis] - self.low[axis]


def _bounds(description: Drilling | Cutout) -> tuple[Point2, Point2, tuple[str, ...]] | None:
    """Boîte autour du point de pose et propriétés de taille ; ``None`` sans forme posée."""
    if isinstance(description, Drilling):
        half = hole_family(description.family).footprint(description.params) / 2
        sizes = ("Diameter", "Diameter") if description.family is HoleFamily.HOLE else ()
        return (-half, -half), (half, half), sizes
    if description.family not in _FAMILIES_WITH_SHAPE:
        return None
    low, high = shape_section(description.shape, description.params).bounds()
    turned = abs(description.params.rotation) > 1e-9
    sizes = () if turned else _SIZE_PROPERTIES.get(description.shape, ())
    return (low[0], low[1]), (high[0], high[1]), sizes


def shape_box(values: Values, size: PartSize) -> ShapeBox | None:
    """Boîte de la forme décrite par ``values`` sur la pièce de cotes ``size`` ; ``None`` si
    l'usinage n'a pas de forme posée (encoche, rainure, coin, esquisse) ou s'il est refusé."""
    try:
        description = description_of(values)
        if not isinstance(description, Drilling | Cutout):
            return None
        bounds = _bounds(description)
        if bounds is None:
            return None
        extents = face_frame(Face(values["Face"])).extent(size)
        centre = (description.u.resolve(extents[0]), description.v.resolve(extents[1]))
    except (ValueError, KeyError):  # MachiningError est une ValueError
        return None
    return ShapeBox(centre, bounds[0], bounds[1], extents, bounds[2])


def _with_centre(values: Values, box: ShapeBox, axis: int, centre: float) -> Values:
    """``values`` dont le point de pose sur ``axis`` est ``centre``, mesuré depuis la même
    référence qu'avant."""
    prefix, extent = _PREFIX[axis], box.extents[axis]
    reference = Anchor(values[f"{prefix}Reference"])
    if reference is Anchor.START:
        offset = centre
    elif reference is Anchor.END:
        offset = extent - centre
    else:
        offset = centre - extent / 2
    return {**values, f"{prefix}Offset": round(offset, 6)}


def _anchored(values: Values, box: ShapeBox, axis: int, centre: float, at_end: bool) -> Values:
    """``values`` dont le point de pose sur ``axis`` est ``centre``, mesuré depuis la fin de
    l'axe si ``at_end`` (« De la fin »), depuis le début sinon."""
    prefix = _PREFIX[axis]
    reference = Anchor.END if at_end else Anchor.START
    offset = box.extents[axis] - centre if at_end else centre
    return {**values, f"{prefix}Reference": reference.value, f"{prefix}Offset": round(offset, 6)}


def _resized(values: Values, box: ShapeBox, axis: int, new_size: float, keep: str) -> Values:
    """``values`` dont la forme mesure ``new_size`` sur ``axis`` ; ``keep`` : bord gardé en place
    (``"low"``, ``"high"``) ou ``"centre"``. Les autres cotes de la forme suivent leur
    proportion ; une forme ronde grandit sur les deux axes autour de son point de pose."""
    factor = max(new_size, _MIN_SIZE_MM) / box.size(axis)
    prop = box.sizes[axis]
    resized = {**values, prop: round(float(values[prop]) * factor, 6)}
    if keep == "centre":
        return resized
    if keep == "low":
        centre = box.edge(axis, False) - box.low[axis] * factor
    else:
        centre = box.edge(axis, True) - box.high[axis] * factor
    return _with_centre(resized, box, axis, centre)


@dataclass(frozen=True)
class ShapeLayout:
    """Ce que les poignées dessinent : boîte de la forme, poignée du centre, poignées des côtés
    (vide si la taille ne se change pas), cotes de position et de taille, et la cote dont la
    position se mesure (bleue ; les autres grises)."""

    box: tuple[Point2, Point2]
    centre: Point2
    sides: tuple[tuple[DimKey, Point2], ...]
    dims: tuple[tuple[DimKey, Dimension], ...]
    references: frozenset[DimKey]


@dataclass(frozen=True)
class _Drag:
    key: DimKey | None  # None : déplacement par le centre ; sinon le côté tiré
    origin: Values  # valeurs au début du geste, rétablies par Échap
    grab: Point2  # écart entre le centre et le curseur à la saisie (mm)


class ShapeEditor:
    """Forme en cours d'édition et gestes dans la vue 3D.

    ``apply`` écrit des valeurs (``ValueError`` : refusées) ; ``explain`` rend le texte (traduit)
    d'une erreur ; ``changed`` est rappelé après chaque changement ; ``edit`` après un clic sur
    une cote (la clé de la cote et sa valeur, pour un champ de saisie dans la vue)."""

    def __init__(
        self,
        values: Values,
        size: PartSize,
        apply: Apply,
        explain: Callable[[Exception], str] = str,
    ) -> None:
        self.values, self.size = dict(values), size
        self.from_center = True  # cotes de position depuis le centre (sinon depuis le bord)
        self.message = ""
        self.changed: Callable[[], None] = lambda: None
        self.edit: Callable[[DimKey, float], None] = lambda _key, _value: None
        self._apply, self._explain = apply, explain
        self._drag: _Drag | None = None

    # --- État -------------------------------------------------------------------------------

    @property
    def dragging(self) -> bool:
        """Vrai pendant un glissement."""
        return self._drag is not None

    def box(self) -> ShapeBox | None:
        """Boîte de la forme, ``None`` si l'usinage n'en a pas."""
        return shape_box(self.values, self.size)

    def reset(self, values: Values) -> None:
        """Valeurs saisies ailleurs (le panneau) : elles remplacent celles du contrôleur."""
        self.values = dict(values)
        self.changed()

    def set_from_center(self, from_center: bool) -> None:
        """Cotes de position depuis le centre (vrai) ou depuis le bord extérieur de la forme."""
        if from_center != self.from_center:
            self.from_center = from_center
            self.changed()

    def value(self, key: DimKey) -> float:
        """Valeur affichée de la cote ``key`` (0 sans forme)."""
        box = self.box()
        if box is None:
            return 0.0
        if key in (DimKey.SIZE_U, DimKey.SIZE_V):
            return box.size(key.axis)
        axis = key.axis
        point = box.centre[axis] if self.from_center else box.edge(axis, key.at_end)
        return box.extents[axis] - point if key.at_end else point

    def layout(self, screen: Screen | None = None) -> ShapeLayout | None:
        """Dessin de la forme et de ses cotes, les cotes de taille écartées de la forme de
        :data:`SIZE_GAP_PX` à l'écran ``screen`` (collées sans écran)."""
        gap = 0.0 if screen is None else screen.mm(SIZE_GAP_PX)
        box = self.box()
        if box is None:
            return None
        (cu, cv), (eu, ev) = box.centre, box.extents
        u0, u1 = box.edge(0, False), box.edge(0, True)
        v0, v1 = box.edge(1, False), box.edge(1, True)
        inner = ((cu, cu), (cv, cv)) if self.from_center else ((u0, u1), (v0, v1))
        position = {
            DimKey.LEFT: ((0.0, cv), (inner[0][0], cv)),
            DimKey.RIGHT: ((inner[0][1], cv), (eu, cv)),
            DimKey.BOTTOM: ((cu, 0.0), (cu, inner[1][0])),
            DimKey.TOP: ((cu, inner[1][1]), (cu, ev)),
            DimKey.SIZE_U: ((u0, v1 + gap), (u1, v1 + gap)),
            DimKey.SIZE_V: ((u1 + gap, v0), (u1 + gap, v1)),
        }
        dims = tuple(  # tailles absentes si elles se règlent dans le panneau seulement
            (key, Dimension(dimension_text(self.value(key)), *ends))
            for key, ends in position.items()
            if box.sizes or key not in (DimKey.SIZE_U, DimKey.SIZE_V)
        )
        sides: tuple[tuple[DimKey, Point2], ...] = ()
        if box.sizes:
            sides = (
                (DimKey.LEFT, (u0, cv)),
                (DimKey.RIGHT, (u1, cv)),
                (DimKey.BOTTOM, (cu, v0)),
                (DimKey.TOP, (cu, v1)),
            )
        return ShapeLayout(((u0, v0), (u1, v1)), box.centre, sides, dims, self._references())

    def _references(self) -> frozenset[DimKey]:
        """Cotes depuis le bord desquelles la position se mesure (aucune pour « Centre »)."""
        found = set()
        for axis, (start, end) in enumerate(
            ((DimKey.LEFT, DimKey.RIGHT), (DimKey.BOTTOM, DimKey.TOP))
        ):
            reference = self.values.get(f"{_PREFIX[axis]}Reference")
            if reference == Anchor.START.value:
                found.add(start)
            elif reference == Anchor.END.value:
                found.add(end)
        return frozenset(found)

    # --- Écriture ---------------------------------------------------------------------------

    def propose(self, values: Values) -> bool:
        """``values`` remplacent celles de la forme si le calcul et le document les acceptent ;
        sinon le message dit pourquoi. Vrai si elles ont changé."""
        try:
            description = description_of(values)
            if isinstance(description, Drilling | Cutout):
                _bounds(description)  # section de la forme : cotes hors bornes refusées ici
            self._apply(values)
        except ValueError as error:  # MachiningError en est une
            self.message = self._explain(error)
            self.changed()
            return False
        self.values, self.message = dict(values), ""
        self.changed()
        return True

    def type_value(self, key: DimKey, value: float) -> bool:
        """Cote ``key`` tapée : la taille de la forme (son point de pose reste), ou sa position,
        mesurée désormais depuis le bord de la pièce de cette cote. Vrai si la forme a changé."""
        box = self.box()
        if box is None or not math.isfinite(value) or value < 0:
            return False
        axis = key.axis
        if key in (DimKey.SIZE_U, DimKey.SIZE_V):
            if not box.sizes:
                return False
            return self.propose(_resized(self.values, box, axis, value, "centre"))
        point = box.extents[axis] - value if key.at_end else value
        if not self.from_center:  # la cote va jusqu'au bord de la forme, pas à son centre
            point -= (box.high if key.at_end else box.low)[axis]
        return self.propose(_anchored(self.values, box, axis, point, key.at_end))

    # --- Gestes -----------------------------------------------------------------------------

    def press(self, screen: Screen, pixel: Point2) -> bool:
        """Bouton enfoncé : saisit le centre ou un côté sous le curseur, ou ouvre la saisie de la
        cote sous le curseur. Vrai si le clic est consommé (sinon il revient à la vue)."""
        layout = self.layout(screen)
        if layout is None:
            return False
        targets: list[tuple[DimKey | None, Point2]] = [(None, layout.centre), *layout.sides]
        for key, point in targets:
            if math.dist(screen.to_screen(point), pixel) <= GRAB_PX:
                at = screen.to_plane(pixel)
                centre = layout.centre
                grab = (0.0, 0.0) if at is None else (centre[0] - at[0], centre[1] - at[1])
                self._drag = _Drag(key, dict(self.values), grab)
                return True
        hits = []  # étiquettes sous le curseur : la plus proche l'emporte
        for key, dimension in layout.dims:
            x, y = screen.to_screen(dimension.middle)
            if abs(pixel[0] - x) <= LABEL_HALF_PX[0] and abs(pixel[1] - y) <= LABEL_HALF_PX[1]:
                hits.append((math.dist((x, y), pixel), key))
        if not hits:
            return False
        key = min(hits, key=lambda hit: hit[0])[1]
        self.edit(key, self.value(key))
        return True

    def move(self, screen: Screen, pixel: Point2) -> bool:
        """Curseur déplacé : la forme suit (centre) ou change de taille (côté), au millimètre.
        Vrai si un glissement est en cours (évènement consommé)."""
        drag, box = self._drag, self.box()
        if drag is None:
            return False
        at = screen.to_plane(pixel)
        if at is None or box is None:
            return True
        if drag.key is None:
            # aimanté au millimètre, aux bords et au milieu de la pièce (jv, 2026-12-10)
            grabbed = (at[0] + drag.grab[0], at[1] + drag.grab[1])
            target = snapped(grabbed, box.extents, screen.mm(SNAP_PX))
            moved = _with_centre(self.values, box, 0, target[0])
            self.propose(_with_centre(moved, box, 1, target[1]))
            return True
        axis, at_end = drag.key.axis, drag.key.at_end
        edge = snapped(at, box.extents, screen.mm(SNAP_PX))[axis]
        fixed = box.edge(axis, not at_end)
        new_size = edge - fixed if at_end else fixed - edge
        if new_size >= _MIN_SIZE_MM:
            self.propose(_resized(self.values, box, axis, new_size, "low" if at_end else "high"))
        return True

    def release(self) -> bool:
        """Fin du geste au relâchement du bouton ; vrai si une forme était tirée."""
        if self._drag is None:
            return False
        self._drag = None
        return True

    def escape(self) -> bool:
        """Échap : la forme revient à son état d'avant le geste ; vrai si une forme était tirée."""
        if self._drag is None:
            return False
        origin, self._drag = self._drag.origin, None
        self.propose(origin)
        return True
