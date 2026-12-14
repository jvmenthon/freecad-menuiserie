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
from freecad.menuiserie.gui.double_click import is_viewport_3d
from freecad.menuiserie.gui.drag.drawing import Dots, Drawing, Label, Stroke
from freecad.menuiserie.gui.face_handles import FaceHandles, FacePort, in_view
from freecad.menuiserie.gui.view_pixels import view_point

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


def _label(dimension: Dimension, port: FacePort) -> Label:
    return Label(DIMENSION_COLOR, dimension.text, port.to_global(dimension.middle))


def contour_drawing(layout: ContourLayout, port: FacePort) -> Drawing:
    """Dessin de ``layout`` : tracé du contour, poignées carrées (bleues, le point actif orange),
    lignes de cote du point actif (grises) et toutes les cotes en texte."""
    glob = port.to_global
    outline = tuple(glob(point) for point in (*layout.outline, layout.outline[0]))
    guides = tuple((glob(dim.start), glob(dim.end)) for dim in layout.point_dims)
    ordinary = [glob(p) for rank, p in enumerate(layout.points) if rank != layout.active]
    active = glob(layout.points[layout.active])
    size = HANDLE_PX
    return Drawing(
        strokes=(
            Stroke(GUIDE_COLOR, GUIDE_WIDTH, guides),
            Stroke(OUTLINE_COLOR, OUTLINE_WIDTH, (outline,)),
        ),
        dots=(
            Dots(HANDLE_COLOR, size + 3, tuple(ordinary)),
            Dots(HANDLE_FILL, size - 3, tuple(ordinary)),
            Dots(ACTIVE_COLOR, size + 3, (active,)),
        ),
        labels=tuple(_label(dim, port) for dim in (*layout.edges, *layout.point_dims)),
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

    def port(self, view: Any) -> FacePort:
        """Plan de la face du contour dans ``view``."""
        return FacePort(view, self._host, self.editor.size, self.editor.cut.face)

    def drawing(self, port: FacePort) -> Drawing:
        """Contour, poignées et cotes d'après l'état du contrôleur."""
        return contour_drawing(self.editor.layout(), port)

    def cancel(self) -> None:
        """Glissement en cours annulé."""
        self.editor.escape()

    # --- Évènements -------------------------------------------------------------------------

    def handle(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Évènement ``event`` de ``watched`` : vrai s'il est consommé par un geste du contour."""
        kind = event.type()
        if kind in (
            QtCore.QEvent.KeyPress,
            QtCore.QEvent.KeyRelease,
            QtCore.QEvent.ShortcutOverride,
        ):
            return self._key(kind, event)
        mouse = (
            QtCore.QEvent.MouseButtonPress,
            QtCore.QEvent.MouseMove,
            QtCore.QEvent.MouseButtonRelease,
            QtCore.QEvent.MouseButtonDblClick,
        )
        if (
            kind not in mouse
            or self._port is None
            or not is_viewport_3d(watched)
            or not in_view(self._port, watched)
        ):
            return False
        position = event.position() if hasattr(event, "position") else event.pos()  # Qt 6, Qt 5
        pixel = view_point(watched, position.x(), position.y(), getattr(self._port, "view", None))
        return self._mouse(kind, event, (float(pixel[0]), float(pixel[1])))

    def _mouse(self, kind: QtCore.QEvent.Type, event: Event, pixel: Point2) -> bool:
        editor, port = self.editor, self._port
        if port is None:
            return False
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
