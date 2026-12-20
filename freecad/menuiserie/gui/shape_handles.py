# SPDX-License-Identifier: LGPL-2.1-or-later
"""Poignées et cotes de la forme d'un perçage ou d'une découpe dans la vue 3D (retour de jv du
2026-12-10, maquette D).

Module réutilisable : il ne connaît de la forme que le contrôleur pur
(:class:`~freecad.menuiserie.core.machining.ShapeEditor`) et ne dépend d'aucun panneau. Comme les
poignées du contour (:mod:`~freecad.menuiserie.gui.contour_handles`, dont il reprend la projection
:class:`~freecad.menuiserie.gui.face_handles.FacePort`), il **dessine** dans l'incrustation des
poignées de l'atelier (boîte de la forme, poignée ✥ du centre, poignées des côtés, poignée ronde
de rotation au bout d'une tige, quatre cotes de position, deux cotes de taille, une cote d'angle ;
lignes, flèches et traits de rappel à la couleur de l'axe mesuré, comme l'étiquette, plus épais
pour le bord de référence) et **écoute** les gestes par un filtre
d'évènements de l'application : glisser le centre, un côté ou la poignée de rotation (Maj : au
degré), Échap.

Un clic sur une cote ouvre un **champ de saisie dans la vue**, posé sur la cote : Entrée applique
la valeur (unités de FreeCAD acceptées, « 25 mm », « 1 cm » ; une part aussi, « 1/3 », « 50 % »),
Échap ou la perte du focus ferme.
"""

from __future__ import annotations

import contextlib
import math
from typing import Any, Final

from PySide import QtCore

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import (
    HANDLE_PX,
    Dimension,
    DimKey,
    Face,
    PartSize,
    ShapeEditor,
    ShapeLayout,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.constraint_style import fully_constrained_color
from freecad.menuiserie.gui.dimension_field import ValueField, parse_length
from freecad.menuiserie.gui.drag.badge_place import BADGE_H_PX, badge_width_px, padlock_span_px
from freecad.menuiserie.gui.drag.drawing import (
    AXIS_COLORS,
    LOCKED_COLOR,
    Badge,
    BadgeState,
    Dots,
    Drawing,
    Solid,
    Stroke,
)
from freecad.menuiserie.gui.face_handles import FaceHandles, FacePort
from freecad.menuiserie.gui.shape_state import BOX_COLOR, Shown, badge_state, show_lock_tip
from freecad.menuiserie.gui.view_pixels import qt_point

__all__ = ["ShapeHandles", "shape_drawing"]

NODE_NAME: Final = "MenuiserieShape"
HANDLE_FILL: Final = (1.0, 1.0, 1.0)
ROTATION_COLOR: Final = (0.12, 0.43, 0.70)  # tige et poignée de rotation : bleues (jv, 2026-12-10)
LINE_WIDTH: Final = 1.6
REFERENCE_WIDTH: Final = 3.0  # cote mesurée depuis son bord : plus épaisse
ARROW_PX: Final = 6.0  # longueur d'une pointe de flèche de cote, en points d'écran (maquette A)
ARROW_HALF_PX: Final = 2.0  # demi-largeur de sa base : pointe pleine et fine
BOX_WIDTH: Final = 2.0
CENTRE_PX: Final = HANDLE_PX + 7


def _badge(
    key: DimKey, dimension: Dimension, port: FacePort, name: str, state: BadgeState
) -> Badge:
    """Étiquette ``name`` d'une cote, peinte comme celles des poignées de pièce (ADR 0068) :
    lisible, à la couleur de l'axe de la pièce qu'elle mesure (cadenas si fixée)."""
    where = port.to_global(dimension.label)
    u_axis, v_axis = port.axes
    # l'angle tourne autour de la normale à la face : il en prend la couleur
    axis = 3 - u_axis - v_axis if key is DimKey.ANGLE else port.axes[key.axis]
    return Badge(where, name, dimension.text, state, axis, port.scale())


def _badge_name(key: DimKey, round_shape: bool) -> str:
    """Nom court d'une cote : Ø pour le diamètre d'un rond, ∠ pour l'angle, rien sinon."""
    if key is DimKey.ANGLE:
        return "∠"
    return "Ø" if key is DimKey.SIZE_U and round_shape else ""


def _arrow(
    tip: Point2, back: Point2, port: FacePort, scale: float
) -> tuple[Point2, Point2, Point2]:
    """Pointe de flèche pleine en ``tip``, tournée vers ``back`` (points de la face) : coin de
    sa base, pointe, autre coin (maquette A choisie par jv le 2026-12-14). ``scale`` : rapport
    de pixels de l'écran, lu une fois par dessin."""
    du, dv = back[0] - tip[0], back[1] - tip[1]
    length = math.hypot(du, dv)
    reach, half = port.mm(ARROW_PX * scale), port.mm(ARROW_HALF_PX * scale)
    # bouts confondus ou non finis, vue dégénérée : pas de flèche
    if not (length > 1e-9 and math.isfinite(reach + half)):
        return tip, tip, tip
    du, dv = du / length, dv / length
    base = (tip[0] + du * reach, tip[1] + dv * reach)
    return (
        (base[0] - dv * half, base[1] + du * half),
        tip,
        (base[0] + dv * half, base[1] - du * half),
    )


def _outside(dim: Dimension, port: FacePort, scale: float) -> float:
    """Longueur (mm) des traits qui portent les pointes à l'extérieur d'une cote trop courte pour
    ses deux pointes ; 0 si elles tiennent dedans."""
    reach = port.mm(ARROW_PX * scale)
    if not math.isfinite(reach) or math.dist(dim.start, dim.end) >= 2 * reach:
        return 0.0
    return 2 * reach


def _ends(dim: Dimension, port: FacePort, scale: float) -> tuple[tuple[Point2, Point2], ...]:
    """Pointe et point vers lequel elle se tourne, à chaque bout : vers l'autre bout, ou depuis
    l'extérieur si la cote est trop courte (:func:`_outside`)."""
    (u0, v0), (u1, v1) = dim.start, dim.end
    if _outside(dim, port, scale) == 0.0:
        return ((u0, v0), (u1, v1)), ((u1, v1), (u0, v0))
    return ((u0, v0), (2 * u0 - u1, 2 * v0 - v1)), ((u1, v1), (2 * u1 - u0, 2 * v1 - v0))


def _dimension_lines(
    key: DimKey, dim: Dimension, layout: ShapeLayout, port: FacePort, scale: float
) -> list[tuple[Point2, ...]]:
    """Traits d'une cote (points de la face) : ligne (prolongée au-dehors si ses pointes n'y
    tiennent pas), traits de rappel d'une cote de taille jusqu'à la forme, trait vers une
    étiquette écartée de sa ligne ; les pointes sont pleines (:func:`_dimension_heads`)."""
    lines: list[tuple[Point2, ...]] = [(dim.start, dim.end)]
    outside = _outside(dim, port, scale)
    length = math.dist(dim.start, dim.end)
    if outside > 0 and length > 1e-9:  # cote nulle : rien à prolonger
        du, dv = ((b - a) / length for a, b in zip(dim.start, dim.end, strict=True))
        lines += [
            (dim.start, (dim.start[0] - du * outside, dim.start[1] - dv * outside)),
            (dim.end, (dim.end[0] + du * outside, dim.end[1] + dv * outside)),
        ]
    _low, (u1, v1) = layout.box
    over = port.mm(ARROW_PX * 0.5 * scale)
    feet = {found: (start, end) for found, start, end in layout.feet}  # forme tournée
    if key in feet:  # traits de rappel jusqu'aux bouts du côté mesuré, pas de l'axe de la face
        lines += [(foot, end) for foot, end in zip(feet[key], (dim.start, dim.end), strict=True)]
    elif key is DimKey.SIZE_U:
        lines += [((u, v1), (u, dim.start[1] + over)) for u in (dim.start[0], dim.end[0])]
    elif key is DimKey.SIZE_V:
        lines += [((u1, v), (dim.start[0] + over, v)) for v in (dim.start[1], dim.end[1])]
    if dim.at is not None:
        lines.append((dim.middle, dim.at))
    return lines


def _dimension_heads(layout: ShapeLayout, port: FacePort) -> tuple[Solid, ...]:
    """Pointes pleines des cotes, aux deux bouts, à la couleur de l'axe mesuré."""
    groups: dict[int, list[tuple[Vec3, ...]]] = {}
    scale = port.scale()
    for key, dim in layout.dims:
        if key is DimKey.ANGLE:
            continue
        heads = groups.setdefault(port.axes[key.axis], [])
        for tip, back in _ends(dim, port, scale):
            head = _arrow(tip, back, port, scale)
            if head[0] != head[1]:  # flèche dégénérée : rien
                heads.append(tuple(port.to_global(p) for p in head))
    return tuple(
        Solid(AXIS_COLORS[axis], tuple(heads)) for axis, heads in sorted(groups.items()) if heads
    )


def _dimension_strokes(layout: ShapeLayout, port: FacePort) -> tuple[Stroke, ...]:
    """Cotes à la couleur de l'axe de la pièce qu'elles mesurent, comme leur étiquette (retour
    de jv du 2026-12-10 : « ajoute les flèches et les traits de la même couleur ») ; celle
    depuis le bord de laquelle la position se mesure est plus épaisse."""
    groups: dict[tuple[int, bool], list[tuple[Vec3, ...]]] = {}
    scale = port.scale()
    for key, dim in layout.dims:
        if key is DimKey.ANGLE:
            continue
        axis = port.axes[key.axis]
        group = groups.setdefault((axis, key in layout.references), [])
        group += [
            tuple(port.to_global(p) for p in line)
            for line in _dimension_lines(key, dim, layout, port, scale)
        ]
    return tuple(
        Stroke(AXIS_COLORS[axis], REFERENCE_WIDTH if bold else LINE_WIDTH, tuple(lines))
        for (axis, bold), lines in sorted(groups.items())
    )


def shape_drawing(layout: ShapeLayout, port: FacePort, shown: Shown | None = None) -> Drawing:
    """Dessin de ``layout`` : boîte de la forme, cotes (:func:`_dimension_strokes`), textes des
    cotes, poignée du centre et des côtés, tige de rotation. ``shown`` : cotes libres."""
    glob, shown = port.to_global, shown or Shown()
    (u0, v0), (u1, v1) = layout.box
    outline = tuple(glob(p) for p in ((u0, v0), (u1, v0), (u1, v1), (u0, v1), (u0, v0)))
    sides = tuple(glob(point) for _key, point in layout.sides)
    loose = tuple(glob(p) for key, p in layout.sides if key not in shown.locked)
    held = tuple(glob(p) for key, p in layout.sides if key in shown.locked)
    stems = () if layout.stem is None else ((glob(layout.stem[0]), glob(layout.stem[1])),)
    knobs = () if layout.stem is None else (glob(layout.stem[1]),)
    turn = LOCKED_COLOR if DimKey.ANGLE in shown.locked else ROTATION_COLOR
    centre = LOCKED_COLOR if None in shown.locked else BOX_COLOR  # poignée grisée : cote fixée
    return Drawing(
        strokes=(
            *_dimension_strokes(layout, port),
            Stroke(shown.box_color, BOX_WIDTH, (outline,)),
            Stroke(turn, BOX_WIDTH, stems),
        ),
        dots=(
            Dots(centre, CENTRE_PX, (glob(layout.centre),)),
            Dots(HANDLE_FILL, CENTRE_PX - 6, (glob(layout.centre),)),
            Dots(BOX_COLOR, HANDLE_PX + 3, loose),
            Dots(LOCKED_COLOR, HANDLE_PX + 3, held),
            Dots(HANDLE_FILL, HANDLE_PX - 3, sides),
            Dots(turn, CENTRE_PX, knobs),
            Dots(HANDLE_FILL, CENTRE_PX - 6, knobs),
        ),
        solids=_dimension_heads(layout, port),
        badges=tuple(
            _badge(key, dim, port, _badge_name(key, layout.diameter), badge_state(key, shown))
            for key, dim in layout.dims
        ),
    )


class ShapeHandles(FaceHandles):
    """Poignées de la forme de ``host`` dans la vue 3D de son document tant qu'elles sont posées
    (:meth:`start` … :meth:`stop`). ``editor`` rappelle :meth:`refresh` quand la forme change (le
    panneau le branche sur ``editor.changed``) ; sa saisie de cote ouvre :meth:`ask`."""

    def __init__(self, editor: ShapeEditor, host: DocumentObject, size: PartSize) -> None:
        super().__init__(host, NODE_NAME)
        self.editor = editor
        self._size = size
        self._field: ValueField | None = None
        self._pressed = False  # dernier clic gauche consommé par les poignées ou une cote
        editor.edit = self.ask
        editor.label_size = self._label_size
        editor.view_bounds = self._view_bounds
        editor.lock_span = self._lock_span
        self._padlocks: frozenset[DimKey] = frozenset()  # cadenas dessinés : l'étiquette s'élargit
        self._tip = False  # infobulle d'une poignée grisée affichée

    def stop(self) -> None:
        """Retire le filtre, le champ de saisie et l'incrustation."""
        self._pressed = False
        self._close_field()
        super().stop()

    def _label_size(self, key: DimKey, text: str) -> tuple[float, float]:
        """Taille à l'écran (pixels) de l'étiquette de la cote ``key`` : la mesure du dessin."""
        scale = 1.0 if self._port is None else self._port.scale()
        _name, width = badge_width_px(_badge_name(key, True), text, False, key in self._padlocks)
        return width * scale, BADGE_H_PX * scale

    def _lock_span(self, key: DimKey, text: str) -> tuple[float, float]:
        """Début et fin (pixels, depuis le centre de l'étiquette) du cadenas de la cote ``key``."""
        scale = 1.0 if self._port is None else self._port.scale()
        start, end = padlock_span_px(_badge_name(key, True), text)
        return start * scale, end * scale

    def _view_bounds(self) -> tuple[float, float, float, float] | None:
        """Vue 3D en pixels de FreeCAD (gauche, bas, droite, haut), ``None`` si elle est inconnue
        : les étiquettes de cote n'en sortent pas."""
        try:
            width, height = (float(size) for size in self._view().getSize())
        # Vue fermée ou en destruction : FreeCAD peut lever n'importe quelle erreur.
        except Exception:  # pylint: disable=broad-exception-caught
            return None
        return (0.0, 0.0, width, height) if min(width, height) > 0 else None

    def port(self, view: Any) -> FacePort:
        """Plan de la face usinée dans ``view``."""
        return FacePort(view, self._host, self._size, Face(self.editor.values["Face"]))

    def drawing(self, port: FacePort) -> Drawing:
        """Forme, poignées et cotes d'après le contrôleur (rien sans forme)."""
        shown = self._shown()  # avant la disposition : la largeur des étiquettes suit les cadenas
        layout = self.editor.layout(port)
        return Drawing() if layout is None else shape_drawing(layout, port, shown)

    def _shown(self) -> Shown:
        """Cotes libres et fixées de la forme (clés de leurs étiquettes), poignées grisées et
        couleur de la boîte."""
        editor = self.editor
        color = fully_constrained_color() if editor.constraint().fully else BOX_COLOR
        shown = Shown(
            editor.free_keys(),
            editor.fixed_keys(),
            editor.locked_handles(),
            self.lit,
            color,
            editor.computed_keys(),
        )
        self._padlocks = shown.padlocks
        return shown

    def cancel(self) -> None:
        """Glissement en cours annulé."""
        self._pressed = False
        self.editor.escape()

    # --- Saisie d'une cote ------------------------------------------------------------------

    def ask(self, key: DimKey, value: float) -> None:
        """Champ de saisie de la cote ``key`` posé sur elle dans la vue, prérempli de ``value``."""
        view, port = self._view(), self._port
        # disposition dessinée, sans la recalculer : après un zoom, la recalculer remplacerait
        # celle où les étiquettes sont dessinées et les clics suivants viseraient à côté
        layout = None if port is None else self.editor.shown_layout(port)
        if view is None or port is None or layout is None:
            return
        dimension = dict(layout.dims).get(key)
        if dimension is None:
            return
        middle = dimension.label
        viewport = view.graphicsView().viewport()
        x, y = qt_point(viewport, port.to_screen(middle), view)  # inverse du clic
        self._close_field()
        field = ValueField(viewport, lambda text: self._typed(key, text))
        field.setText(self.editor.relative_text(key) or f"{value:g}")
        field.move(round(x) - 48, round(y) - 12)
        field.show()
        field.selectAll()
        self._field = field
        # focus donné après le relâchement du clic : la vue, qui prend le focus au premier clic
        # après l'ouverture, fermait aussitôt le champ (retour de jv du 2026-12-10)
        QtCore.QTimer.singleShot(0, self._focus_field)

    def _focus_field(self) -> None:
        field = self._field
        if field is not None:
            with contextlib.suppress(RuntimeError):  # déjà détruit
                field.setFocus()

    def _typed(self, key: DimKey, text: str) -> None:
        try:
            if not self.editor.type_text(key, text):  # « 1/3 », « 50 % » : une part
                value = parse_length(text)
                if value is not None:
                    self.editor.type_value(key, value)
        finally:
            self._close_field()

    def _close_field(self) -> None:
        field, self._field = self._field, None
        if field is not None:
            with contextlib.suppress(RuntimeError):  # déjà détruit
                field.close_field()

    # --- Évènements -------------------------------------------------------------------------

    def _hover(self, port: FacePort, pixel: Point2, dragging: bool) -> None:
        """Infobulle de la poignée grisée sous le curseur : pourquoi elle ne se tire pas."""
        locked = None if dragging else self.editor.locked_at(port, pixel)
        self._tip = show_lock_tip(locked, self._tip)

    def _released_elsewhere(self) -> None:
        """Relâché ailleurs : aucun clic n'est gardé."""
        self._pressed = False

    def _key(self, kind: QtCore.QEvent.Type, event: QtCore.QEvent) -> bool:
        """Échap annule le geste en cours (et masque le raccourci tant qu'il dure)."""
        if event.key() != QtCore.Qt.Key_Escape or not self.editor.dragging:
            return False
        if kind == QtCore.QEvent.KeyPress:
            self.editor.escape()
        return True

    def _mouse(
        self, kind: QtCore.QEvent.Type, event: QtCore.QEvent, port: FacePort, pixel: Point2
    ) -> bool:
        """Évènement souris de la vue 3D : saisie, glissement ou relâchement d'une poignée (un
        second clic rapide arrive en double-clic : traité comme un clic)."""
        at = pixel
        if kind == QtCore.QEvent.MouseMove:
            fine = bool(event.modifiers() & QtCore.Qt.ShiftModifier)  # rotation au degré
            moved = self.editor.move(port, at, fine)
            self._hover(port, at, moved)
            return moved
        if event.button() != QtCore.Qt.LeftButton:
            return False
        if kind == QtCore.QEvent.MouseButtonRelease:
            pressed, self._pressed = self._pressed, False
            return self.editor.release() or pressed  # relâchement d'un clic consommé : gardé
        self._pressed = False  # un clic de navigation ne doit jamais garder son relâchement
        if event.modifiers() & (QtCore.Qt.AltModifier | QtCore.Qt.MetaModifier):
            return False
        self._pressed = self.editor.press(port, at)
        return self._pressed
