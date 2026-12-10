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
- une poignée ronde au bout d'une tige, au-dessus de la forme, la **fait tourner** autour de son
  point de pose, aimantée tous les 15° (au degré avec Maj), avec une cote d'angle (maquette E) ;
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
)
from freecad.menuiserie.core.machining._contour_editor import GRAB_PX, Screen
from freecad.menuiserie.core.machining._cutout_params import Cutout
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._form_values import description_of
from freecad.menuiserie.core.machining._label_spread import default_label_size, spread_dimensions
from freecad.menuiserie.core.machining._shape_box import (
    AXIS_PREFIX,
    MIN_SIZE_MM,
    ShapeBox,
    anchored,
    centre_targets,
    resized,
    shape_bounds,
    shape_box,
    snap,
    with_centre,
)
from freecad.menuiserie.core.machining._shape_rotation import (
    MAX_ROTATION_DEG,
    STEM_PX,
    angle_text,
    dragged_angle,
    grab_offset,
    stem,
    with_rotation,
)

__all__ = ["DimKey", "ShapeEditor", "ShapeLayout"]

Values = dict[str, Any]
Apply = Callable[[Values], None]
SIZE_GAP_PX: Final = 30.0  # écart entre la boîte de la forme et ses cotes de taille
LABEL_MARGIN_PX: Final = 3.0  # marge autour d'une étiquette pour la cliquer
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


@dataclass(frozen=True)
class _Drag:
    key: DimKey | None  # None : déplacement par le centre ; ANGLE : rotation ; sinon le côté
    origin: Values  # valeurs au début du geste, rétablies par Échap
    grab: Point2  # écart entre le centre et le curseur à la saisie (mm)
    turn: float = 0.0  # écart entre la tige et le curseur à la saisie (degrés)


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
        # taille à l'écran (pixels) de l'étiquette d'une cote, d'après sa clé et son texte
        self.label_size: Callable[[DimKey, str], Point2] = default_label_size
        self._apply, self._explain = apply, explain
        self._drag: _Drag | None = None
        # dernière disposition calculée pour l'écran, avec les valeurs et la case d'alors
        self._shown: tuple[Values, bool, ShapeLayout] | None = None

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
        if key is DimKey.ANGLE:
            return box.rotation or 0.0
        if key in (DimKey.SIZE_U, DimKey.SIZE_V):
            return box.size(key.axis)
        axis = key.axis
        point = box.point(axis, key.at_end) if self.from_center else box.edge(axis, key.at_end)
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
        ends = ((cu, box.point(0, True)), (cv, box.point(1, True)))
        inner = ends if self.from_center else ((u0, u1), (v0, v1))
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
            if (box.sizes or key not in (DimKey.SIZE_U, DimKey.SIZE_V))
            and not (key is DimKey.SIZE_V and len(set(box.sizes)) == 1)  # rond, trou : un Ø
        )
        turn = self._stem(box, screen, STEM_PX)
        label = self._stem(box, screen, STEM_PX + ANGLE_GAP_PX)
        if turn is not None and label is not None:  # étiquette au-delà de la poignée
            text = angle_text(box.rotation or 0.0)
            dims = (*dims, (DimKey.ANGLE, Dimension(text, label[1], label[1])))
        sides: tuple[tuple[DimKey, Point2], ...] = ()
        if box.sizes:
            sides = (
                (DimKey.LEFT, (u0, cv)),
                (DimKey.RIGHT, (u1, cv)),
                (DimKey.BOTTOM, (cu, v0)),
                (DimKey.TOP, (cu, v1)),
            )
        if screen is not None:  # étiquettes écartées : tailles et angle d'abord, puis positions
            handles = [box.centre, *(point for _key, point in sides), *(turn or ())]
            ordered = sorted(dims, key=lambda item: _LABEL_RANK[item[0]])
            dims = spread_dimensions(ordered, screen, self.label_size, handles)
        diameter = len(box.sizes) == 2 and len(set(box.sizes)) == 1
        layout = ShapeLayout(
            ((u0, v0), (u1, v1)), box.centre, sides, dims, self._references(), turn, diameter
        )
        if screen is not None:
            self._shown = (dict(self.values), self.from_center, layout)
        return layout

    def _last_shown(self) -> ShapeLayout | None:
        """Disposition calculée pour l'écran si la forme n'a pas changé depuis."""
        if self._shown is None:
            return None
        values, from_center, layout = self._shown
        return layout if values == self.values and from_center == self.from_center else None

    @staticmethod
    def _stem(box: ShapeBox, screen: Screen | None, pixels: float) -> tuple[Point2, Point2] | None:
        """Tige de rotation (pied, bout) de la forme, longue de ``pixels`` à l'écran (en mm sans
        écran) ; ``None`` si la forme ne tourne pas."""
        if box.rotation is None:
            return None
        length = pixels if screen is None else screen.mm(pixels)
        return stem(box.centre, box.rotation, box.radius, length)

    def _references(self) -> frozenset[DimKey]:
        """Cotes depuis le bord desquelles la position se mesure (aucune pour « Centre »)."""
        found = set()
        for axis, (start, end) in enumerate(
            ((DimKey.LEFT, DimKey.RIGHT), (DimKey.BOTTOM, DimKey.TOP))
        ):
            reference = self.values.get(f"{AXIS_PREFIX[axis]}Reference")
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
                shape_bounds(description)  # section de la forme : cotes hors bornes refusées ici
            self._apply(values)
        except (ValueError, ArithmeticError) as error:  # MachiningError est une ValueError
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
        if box is None or not math.isfinite(value):
            return False
        if key is DimKey.ANGLE:  # bornes du champ Rotation du panneau
            turns = box.rotation is not None and abs(value) <= MAX_ROTATION_DEG
            return turns and self.propose(with_rotation(self.values, value))
        if value < 0:
            return False
        axis = key.axis
        if key in (DimKey.SIZE_U, DimKey.SIZE_V):
            if not box.sizes:
                return False
            return self.propose(resized(self.values, box, axis, value, "centre"))
        point = box.extents[axis] - value if key.at_end else value
        if not self.from_center:  # la cote va jusqu'au bord de la forme, pas à son centre
            point -= (box.high if key.at_end else box.low)[axis]
        if key.at_end:  # série répartie : la cote de fin va au dernier élément
            point -= box.span[axis]
        return self.propose(anchored(self.values, box, axis, point, key.at_end))

    # --- Gestes -----------------------------------------------------------------------------

    def press(self, screen: Screen, pixel: Point2) -> bool:
        """Bouton enfoncé : saisit le centre ou un côté sous le curseur, ou ouvre la saisie de la
        cote sous le curseur. Vrai si le clic est consommé (sinon il revient à la vue)."""
        # les étiquettes se cliquent là où elles ont été dessinées, même si la vue a bougé depuis
        layout = self._last_shown() or self.layout(screen)
        if layout is None:
            return False
        hits = []  # étiquettes sous le curseur, avant les poignées : la plus proche l'emporte
        for key, dimension in layout.dims:
            x, y = screen.to_screen(dimension.label)
            width, height = self.label_size(key, dimension.text)
            half_w, half_h = width / 2 + LABEL_MARGIN_PX, height / 2 + LABEL_MARGIN_PX
            if abs(pixel[0] - x) <= half_w and abs(pixel[1] - y) <= half_h:
                hits.append((math.dist((x, y), pixel), key))
        if hits:
            key = min(hits, key=lambda hit: hit[0])[1]
            self.edit(key, self.value(key))
            return True
        targets: list[tuple[DimKey | None, Point2]] = [(None, layout.centre), *layout.sides]
        if layout.stem is not None:
            targets.append((DimKey.ANGLE, layout.stem[1]))
        for target, point in targets:
            if math.dist(screen.to_screen(point), pixel) <= GRAB_PX:
                at = screen.to_plane(pixel)
                centre = layout.centre
                grab = (0.0, 0.0) if at is None else (centre[0] - at[0], centre[1] - at[1])
                turn = 0.0
                if target is DimKey.ANGLE and at is not None:
                    turn = grab_offset(centre, at, self.value(DimKey.ANGLE))
                self._drag = _Drag(target, dict(self.values), grab, turn)
                return True
        return False

    def move(self, screen: Screen, pixel: Point2, fine: bool = False) -> bool:
        """Curseur déplacé : la forme suit (centre), change de taille (côté), au millimètre, ou
        tourne (poignée de la tige), tous les 15° ou au degré si ``fine`` (Maj). Vrai si un
        glissement est en cours (évènement consommé)."""
        drag, box = self._drag, self.box()
        if drag is None:
            return False
        at = screen.to_plane(pixel)
        if at is None or box is None:
            return True
        if drag.key is DimKey.ANGLE:
            angle = dragged_angle(box.centre, at, drag.turn, fine)
            if angle is not None and angle != box.rotation:
                self.propose(with_rotation(self.values, angle))
            return True
        tolerance = screen.mm(SNAP_PX)
        if drag.key is None:  # centre aimanté au milieu, bords de la forme aux bords de la pièce
            target = [
                snap(at[axis] + drag.grab[axis], centre_targets(box, axis), box, axis, tolerance)
                for axis in (0, 1)
            ]
            moved = with_centre(self.values, box, 0, target[0])
            self.propose(with_centre(moved, box, 1, target[1]))
            return True
        axis, at_end = drag.key.axis, drag.key.at_end
        extent = box.extents[axis]
        edge = snap(at[axis], (0.0, extent / 2, extent), box, axis, tolerance)
        fixed = box.edge(axis, not at_end)
        new_size = (edge - fixed if at_end else fixed - edge) - box.span[axis]
        if new_size >= MIN_SIZE_MM:
            self.propose(resized(self.values, box, axis, new_size, "low" if at_end else "high"))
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
