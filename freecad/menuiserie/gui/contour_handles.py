# SPDX-License-Identifier: LGPL-2.1-or-later
"""Poignées du contour dans la vue 3D (spécification § 5 ter, lot U-g, maquette C de jv).

Module réutilisable : il ne connaît du contour que le contrôleur pur
(:class:`~freecad.menuiserie.core.machining.ContourEditor`, ``core/machining``) et ne dépend
d'aucun panneau. Il fait trois choses :

- **projeter** : :class:`~freecad.menuiserie.gui.face_handles.FacePort` (socle commun aux
  poignées de la forme d'un usinage, :mod:`~freecad.menuiserie.gui.face_handles`) ;
- **dessiner** : :func:`contour_drawing` met le tracé, les poignées carrées (le point actif en
  orange) et **toutes** les cotes du contour (longueur de chaque côté, position ancrée du point
  actif) dans l'incrustation Coin3D des poignées de l'atelier
  (:class:`~freecad.menuiserie.gui.drag.overlay.Overlay`, ADR 0021 et 0068) ;
- **écouter** : :class:`ContourHandles` pose, tant que l'édition dure, un filtre d'évènements de
  l'application (comme le glissement des flèches et le double-clic, ADR 0007 et 0018) : glisser un
  point, double-clic sur un côté, Suppr, Échap. Tout autre évènement est rendu à FreeCAD.

Limite : la cote d'un côté ou d'un point se saisit dans le panneau (un clic sur la cote y donne le
focus au champ du point) ; l'édition directe dans la vue, sur la cote, serait trop fragile avec un
texte Coin3D qui n'est pas un widget.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.machining import (
    HANDLE_PX,
    ContourEditor,
    ContourLayout,
    Dimension,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.constraint_style import fully_constrained_color
from freecad.menuiserie.gui.drag.badge_place import BADGE_H_PX, badge_width_px, padlock_span_px
from freecad.menuiserie.gui.drag.drawing import (
    LOCKED_COLOR,
    Badge,
    BadgeState,
    Color,
    Dots,
    Drawing,
    Label,
    Stroke,
)
from freecad.menuiserie.gui.face_handles import FaceHandles, FacePort

__all__ = ["ContourHandles", "FacePort", "contour_drawing"]

NODE_NAME: Final = "MenuiserieContour"
OUTLINE_COLOR: Final = (0.40, 0.27, 0.10)
HANDLE_COLOR: Final = (0.12, 0.47, 0.71)  # contour bleu de la poignée
HANDLE_FILL: Final = (1.0, 1.0, 1.0)
ACTIVE_COLOR: Final = (0.95, 0.50, 0.0)  # point actif : orange
DIMENSION_COLOR: Final = (0.05, 0.27, 0.50)
GUIDE_COLOR: Final = (0.45, 0.45, 0.45)
OUTLINE_WIDTH: Final = 2.0
GUIDE_WIDTH: Final = 1.0
_TEXT_FIELDS: Final = (
    QtGui.QLineEdit,
    QtGui.QAbstractSpinBox,
    QtGui.QPlainTextEdit,
    QtGui.QTextEdit,
    QtGui.QComboBox,
)
Event = Any
_RELEASE: Final = QtCore.QEvent.MouseButtonRelease


def _label(dimension: Dimension, port: FacePort, color: Color = DIMENSION_COLOR) -> Label:
    return Label(color, dimension.text, port.to_global(dimension.middle))


@dataclass(frozen=True)
class Shown:
    """État des cotes dans la vue (lot C-c de l'issue #317) : cotes libres et fixées (rang du
    point, axe), clignotement, et couleur du tracé (celle du Sketcher quand tout est fixé)."""

    free: frozenset[tuple[int, int]] = frozenset()
    fixed: frozenset[tuple[int, int]] = frozenset()
    lit: bool = False
    outline: Color = OUTLINE_COLOR


def _badge(dimension: Dimension, port: FacePort, axis: int, state: BadgeState) -> Badge:
    """Étiquette de la cote du point actif sur ``axis`` (0 : u, 1 : v), peinte comme celles de
    la forme : cadenas fermé si la cote est fixée, grise en pointillé si elle est libre."""
    return Badge(
        port.to_global(dimension.middle), "", dimension.text, state, port.axes[axis], port.scale()
    )


def _badge_state(held: bool, free: bool, shown: Shown) -> BadgeState:
    """Fixée : cadenas ; libre : grise en pointillé, éclairée quand elle clignote."""
    if held:
        return BadgeState.FIXED
    if not free:
        return BadgeState.NORMAL
    return BadgeState.HOVER if shown.lit else BadgeState.FREE


def contour_drawing(layout: ContourLayout, port: FacePort, shown: Shown | None = None) -> Drawing:
    """Dessin de ``layout`` : tracé du contour, poignées carrées (bleues, le point actif orange),
    lignes de cote du point actif (grises), longueurs des côtés en texte et étiquettes des cotes
    du point actif. ``shown`` : cotes fixées (cadenas fermé ; un point dont u et v sont fixés a la
    poignée grise, non tirable) et libres (étiquette grise en pointillé ; leurs points
    clignotent en orange)."""
    glob, shown = port.to_global, shown or Shown()
    loose = {rank for rank, _axis in shown.free}
    held_points = {rank for rank, axis in shown.fixed if (rank, 1 - axis) in shown.fixed}
    labels = [_label(dim, port) for dim in layout.edges]
    badges = tuple(
        _badge(
            dim,
            port,
            axis,
            _badge_state(
                (layout.active, axis) in shown.fixed, (layout.active, axis) in shown.free, shown
            ),
        )
        for axis, dim in enumerate(layout.point_dims)
    )
    outline = tuple(glob(point) for point in (*layout.outline, layout.outline[0]))
    guides = tuple((glob(dim.start), glob(dim.end)) for dim in layout.point_dims)
    ordinary = [glob(p) for rank, p in enumerate(layout.points) if rank != layout.active]
    held = [glob(p) for rank, p in enumerate(layout.points) if rank in held_points]
    blinking = [glob(p) for rank, p in enumerate(layout.points) if rank in loose and shown.lit]
    active = glob(layout.points[layout.active])
    size = HANDLE_PX
    return Drawing(
        strokes=(
            Stroke(GUIDE_COLOR, GUIDE_WIDTH, guides),
            Stroke(shown.outline, OUTLINE_WIDTH, (outline,)),
        ),
        dots=(
            Dots(HANDLE_COLOR, size + 3, tuple(ordinary)),
            Dots(LOCKED_COLOR, size + 3, tuple(held)),
            Dots(ACTIVE_COLOR, size + 3, tuple(blinking)),
            Dots(HANDLE_FILL, size - 3, tuple(ordinary)),
            Dots(ACTIVE_COLOR, size + 3, (active,)),
        ),
        labels=tuple(labels),
        badges=badges,
    )


def _typing(widget: QtCore.QObject | None) -> bool:
    """Vrai si le focus est dans un champ de saisie : Suppr y efface un caractère."""
    return isinstance(widget, _TEXT_FIELDS)


class ContourHandles(FaceHandles):
    """Poignées du contour de ``host`` dans la vue 3D tant qu'elles sont posées
    (:meth:`start` … :meth:`stop`). ``editor`` rappelle :meth:`refresh` quand le contour change
    (le panneau le branche sur ``editor.changed``)."""

    def __init__(self, editor: ContourEditor, host: DocumentObject) -> None:
        super().__init__(host, NODE_NAME)
        self.editor = editor
        editor.label_size = self._label_size
        editor.lock_span = self._lock_span

    def _scale(self) -> float:
        return 1.0 if self._port is None else self._port.scale()

    def _label_size(self, text: str, padlock: bool) -> Point2:
        """Taille à l'écran (pixels) de l'étiquette d'une cote du point actif."""
        _name, width = badge_width_px("", text, False, padlock)
        return width * self._scale(), BADGE_H_PX * self._scale()

    def _lock_span(self, text: str) -> tuple[float, float]:
        """Début et fin (pixels, depuis le centre de l'étiquette) de son cadenas."""
        start, end = padlock_span_px("", text)
        return start * self._scale(), end * self._scale()

    def port(self, view: Any) -> FacePort:
        """Plan de la face du contour dans ``view``."""
        return FacePort(view, self._host, self.editor.size, self.editor.cut.face)

    def drawing(self, port: FacePort) -> Drawing:
        """Contour, poignées et cotes d'après l'état du contrôleur."""
        editor = self.editor
        color = fully_constrained_color() if editor.constraint().fully else OUTLINE_COLOR
        shown = Shown(editor.free_axes(), editor.fixed_axes(), self.lit, color)
        return contour_drawing(editor.layout(), port, shown)

    def cancel(self) -> None:
        """Glissement en cours annulé."""
        self.editor.escape()

    # --- Évènements -------------------------------------------------------------------------

    def _released_elsewhere(self) -> None:
        """Relâché hors de la vue : le contour ne garde aucun clic."""

    def _mouse(self, kind: QtCore.QEvent.Type, event: Event, port: FacePort, pixel: Point2) -> bool:
        """Glissement d'un point, clic sur une cote, double-clic sur un côté (insertion)."""
        editor = self.editor
        if kind == QtCore.QEvent.MouseMove:
            return editor.move(port, pixel)
        modifiers = event.modifiers() & (QtCore.Qt.AltModifier | QtCore.Qt.MetaModifier)
        if event.button() != QtCore.Qt.LeftButton or (modifiers and kind != _RELEASE):
            return False
        if kind == _RELEASE:
            return editor.release()
        if kind == QtCore.QEvent.MouseButtonDblClick:
            return editor.double_click(port, pixel)
        return editor.press(port, pixel)

    def _key(self, kind: QtCore.QEvent.Type, event: Event) -> bool:
        """Échap pendant un glissement l'annule ; Suppr retire le point actif (hors saisie dans
        un champ). Vrai (consommé) dans ces deux cas, y compris pour le relâchement de la touche
        et le test de raccourci."""
        key, pressed = event.key(), kind == QtCore.QEvent.KeyPress
        if key == QtCore.Qt.Key_Escape and self.editor.dragging:
            if pressed:
                self.editor.escape()
            return True
        if key == QtCore.Qt.Key_Delete and not _typing(QtGui.QApplication.focusWidget()):
            if pressed:
                self.editor.delete_active()
            return True
        return False
