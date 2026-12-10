# SPDX-License-Identifier: LGPL-2.1-or-later
"""Poignées du contour dans la vue 3D (spécification § 5 ter, lot U-g, maquette C de jv).

Module réutilisable : il ne connaît du contour que le contrôleur pur
(:class:`~freecad.menuiserie.core.machining.ContourEditor`, ``core/machining``) et ne dépend
d'aucun panneau. Il fait trois choses :

- **projeter** : :class:`FacePort` relie les pixels de la vue 3D au plan de la face de la pièce
  (le rayon de la souris coupé par le plan, le point de la face projeté en pixels) ;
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

import traceback
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import (
    HANDLE_PX,
    ContourEditor,
    ContourLayout,
    Dimension,
    PartSize,
    face_frame,
    ray_plane_hit,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.double_click import is_viewport_3d, view_point
from freecad.menuiserie.gui.drag.drawing import Dots, Drawing, Label, Stroke
from freecad.menuiserie.gui.drag.overlay import Overlay
from freecad.menuiserie.gui.drag.view import ViewPort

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


class FacePort:
    """Plan de la face du contour de la pièce ``host`` vu dans ``view`` : réalise l'interface
    :class:`~freecad.menuiserie.core.machining.Screen` du contrôleur."""

    def __init__(self, view: Any, host: DocumentObject, size: PartSize, face: Any) -> None:
        self._port = ViewPort(view)
        self._placement = host.getGlobalPlacement()
        self._frame = face_frame(face)
        self._size = size

    def local(self, at: Point2) -> Vec3:
        """Point (u, v) de la face dans le repère local de la pièce."""
        return self._frame.point(self._size, at[0], at[1])

    def to_global(self, at: Point2) -> Vec3:
        """Point (u, v) de la face en coordonnées globales."""
        local = self.local(at)
        point = self._placement.multVec(App.Vector(local.x, local.y, local.z))
        return Vec3(point.x, point.y, point.z)

    def to_screen(self, at: Point2) -> Point2:
        """Pixel de FreeCAD où le point ``at`` de la face s'affiche."""
        return self._port.project(self.to_global(at))

    def to_plane(self, pixel: Point2) -> Point2 | None:
        """Point (u, v) de la face sous le pixel ; ``None`` si la vue est de chant."""
        ray = self._port.ray(pixel)
        inverse = self._placement.inverse()
        origin = inverse.multVec(App.Vector(ray.origin.x, ray.origin.y, ray.origin.z))
        sense = inverse.Rotation.multVec(
            App.Vector(ray.direction.x, ray.direction.y, ray.direction.z)
        )
        return ray_plane_hit(
            Vec3(origin.x, origin.y, origin.z),
            Vec3(sense.x, sense.y, sense.z),
            self.local((0.0, 0.0)).z,
        )

    def mm(self, pixels: float) -> float:
        """Longueur en mm, sur la face, de ``pixels`` pixels (au centre de la face)."""
        extents = self._frame.extent(self._size)
        return self._port.mm(self.to_global((extents[0] / 2, extents[1] / 2)), pixels)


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


class _Filter(QtCore.QObject):  # type: ignore[misc]
    """Filtre d'application des gestes du contour : clic gauche sur un point ou une cote,
    glissement, relâchement, double-clic sur un côté, Suppr, Échap pendant un glissement."""

    def __init__(self, handles: ContourHandles) -> None:
        super().__init__()
        self._handles = handles

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Vrai (consommé) seulement pour un geste du contour ; une erreur annule le glissement
        et rend l'évènement."""
        try:
            return self._handles.handle(watched, event)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            self._handles.editor.escape()
            return False


class ContourHandles:
    """Poignées du contour de ``host`` dans la vue 3D active tant qu'elles sont posées
    (:meth:`start` … :meth:`stop`). ``editor`` rappelle :meth:`refresh` quand le contour change
    (le panneau le branche sur ``editor.changed``)."""

    def __init__(self, editor: ContourEditor, host: DocumentObject) -> None:
        self.editor = editor
        self._host = host
        self._overlay: Overlay | None = None
        self._filter: _Filter | None = None
        self._port: FacePort | None = None

    def _view(self) -> Any:
        """Vue 3D du document de la pièce (ADR 0082 : le panneau est celui de ce document, qui
        n'est pas forcément le document actif) ; ``None`` sans vue."""
        try:
            gui_document = Gui.getDocument(self._host.Document.Name)
        except (AttributeError, ReferenceError, RuntimeError, NameError):
            return None
        return None if gui_document is None else getattr(gui_document, "ActiveView", None)

    def shown(self) -> bool:
        """Vrai si les poignées sont posées dans la vue 3D de la pièce."""
        return self._overlay is not None and self._overlay.shows()

    def start(self) -> None:
        """Pose l'incrustation et le filtre ; sans vue 3D du document, ne fait rien."""
        view = self._view()
        if self._filter is not None or not hasattr(view, "getSceneGraph"):
            return
        self._overlay = Overlay(ViewPort(view).scene_graph(), NODE_NAME)
        self._filter = _Filter(self)
        QtGui.QApplication.instance().installEventFilter(self._filter)
        self.refresh()

    def stop(self) -> None:
        """Retire le filtre et l'incrustation (sans effet s'ils ne sont pas posés)."""
        application = QtGui.QApplication.instance()
        if self._filter is not None and application is not None:
            application.removeEventFilter(self._filter)
        self._filter = None
        if self._overlay is not None:
            self._overlay.remove()
        self._overlay = None
        self._port = None

    def refresh(self) -> None:
        """Contour, poignées et cotes redessinés d'après l'état du contrôleur."""
        view = self._view()
        if self._overlay is None or not hasattr(view, "getSceneGraph"):
            return
        editor = self.editor
        self._port = FacePort(view, self._host, editor.size, editor.cut.face)
        self._overlay.draw(contour_drawing(editor.layout(), self._port))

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
        if kind not in mouse or self._port is None or not is_viewport_3d(watched):
            return False
        position = event.position() if hasattr(event, "position") else event.pos()  # Qt 6, Qt 5
        pixel = view_point(watched, position.x(), position.y())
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
