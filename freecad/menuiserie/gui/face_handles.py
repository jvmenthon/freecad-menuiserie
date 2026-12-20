# SPDX-License-Identifier: LGPL-2.1-or-later
"""Socle des poignées posées sur une face de pièce dans la vue 3D (contour, forme d'un usinage).

Module réutilisable, sans panneau :

- :class:`FacePort` relie les pixels de la vue 3D au plan d'une face de la pièce (le rayon de la
  souris coupé par le plan, le point de la face projeté en pixels) ; il réalise l'interface
  :class:`~freecad.menuiserie.core.machining.Screen` des contrôleurs purs ;
- :class:`FaceHandles` pose, de :meth:`~FaceHandles.start` à :meth:`~FaceHandles.stop`,
  l'incrustation Coin3D des poignées de l'atelier
  (:class:`~freecad.menuiserie.gui.drag.overlay.Overlay`, ADR 0021 et 0068) dans la vue du
  document de la pièce (ADR 0082) et un filtre d'évènements de l'application (ADR 0007 et 0018).
  Une sous-classe dit quoi dessiner (:meth:`~FaceHandles.drawing`), quels gestes consommer
  (:meth:`~FaceHandles.handle`) et comment annuler un geste (:meth:`~FaceHandles.cancel`).
"""

from __future__ import annotations

import contextlib
import traceback
from abc import ABC, abstractmethod
from typing import Any, Final

import FreeCAD as App
from PySide import QtCore, QtGui

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import PartSize, face_frame, ray_plane_hit
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.camera import document_view
from freecad.menuiserie.gui.double_click import is_viewport_3d
from freecad.menuiserie.gui.drag.drawing import Drawing
from freecad.menuiserie.gui.drag.overlay import Overlay
from freecad.menuiserie.gui.drag.view import ViewPort
from freecad.menuiserie.gui.view_pixels import local_point, view_point

__all__ = ["FaceHandles", "FacePort"]


class FacePort:
    """Plan de la face ``face`` de la pièce ``host`` vu dans ``view`` : réalise l'interface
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

    @property
    def view(self) -> Any:
        """Vue 3D de FreeCAD où la face est vue."""
        return self._port.view

    @property
    def axes(self) -> tuple[int, int]:
        """Axes de la pièce (0 longueur, 1 largeur, 2 épaisseur) portés par u et v de la face."""
        return self._frame.u, self._frame.v

    def scale(self) -> float:
        """Rapport de pixels de l'écran de la vue (étiquettes nettes sur un écran dense)."""
        return self._port.scale()

    def mm(self, pixels: float) -> float:
        """Longueur en mm, sur la face, de ``pixels`` pixels (au centre de la face)."""
        extents = self._frame.extent(self._size)
        return self._port.mm(self.to_global((extents[0] / 2, extents[1] / 2)), pixels)


def in_view(port: FacePort | None, viewport: QtCore.QObject) -> bool:
    """Vrai si ``viewport`` est la zone d'affichage de la vue de ``port`` (vrai sans vue connue) :
    un geste dans une autre vue 3D ne touche pas les poignées."""
    view = getattr(port, "view", None)
    if view is None:
        return True
    try:
        return bool(view.graphicsView().viewport() == viewport)
    except (AttributeError, RuntimeError):  # vue fermée
        return False


_KEYS: Final = (
    QtCore.QEvent.KeyPress,
    QtCore.QEvent.KeyRelease,
    QtCore.QEvent.ShortcutOverride,
)
_MOUSE: Final = (  # un second clic rapide arrive en double-clic
    QtCore.QEvent.MouseButtonPress,
    QtCore.QEvent.MouseButtonDblClick,
    QtCore.QEvent.MouseMove,
    QtCore.QEvent.MouseButtonRelease,
)


class _Filter(QtCore.QObject):  # type: ignore[misc]
    """Filtre d'application : rend à :meth:`FaceHandles.handle` chaque évènement."""

    def __init__(self, handles: FaceHandles) -> None:
        super().__init__()
        self._handles = handles

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Vrai (consommé) seulement pour un geste des poignées ; une erreur annule le geste et
        rend l'évènement."""
        try:
            return self._handles.handle(watched, event)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            with contextlib.suppress(Exception):  # rien ne remonte dans la boucle de Qt
                self._handles.cancel()
            return False


BLINKS: Final = 3  # nombre d'allumages des cotes libres
BLINK_MS: Final = 250


class FaceHandles(ABC):
    """Poignées sur une face de ``host``, dans la vue 3D de son document, tant qu'elles sont
    posées (:meth:`start` … :meth:`stop`) ; ``node_name`` nomme leur incrustation."""

    def __init__(self, host: DocumentObject, node_name: str) -> None:
        self._host = host
        self._node_name = node_name
        self._overlay: Overlay | None = None
        self._filter: _Filter | None = None
        self._port: FacePort | None = None
        self.lit = False  # clignotement des cotes libres : allumées ou non (lot C-c)

    def flash(self, blinks: int = BLINKS) -> None:
        """Les cotes libres clignotent brièvement (``blinks`` allumages) : retour au gris à la
        fin. Sans effet si les poignées ne sont pas posées."""
        self.lit = blinks > 0
        self.refresh()
        if blinks > 0:
            QtCore.QTimer.singleShot(BLINK_MS, lambda: self._blink(blinks))

    def _blink(self, blinks: int) -> None:
        """Éteint puis rallume les cotes libres ; ``blinks`` restants."""
        self.lit = False
        self.refresh()
        if blinks > 1:
            QtCore.QTimer.singleShot(BLINK_MS, lambda: self.flash(blinks - 1))

    def _view(self) -> Any:
        """Vue 3D du document de la pièce (ADR 0082 : le panneau est celui de ce document, qui
        n'est pas forcément le document actif) ; ``None`` sans vue."""
        try:
            name = self._host.Document.Name
        except (AttributeError, ReferenceError, RuntimeError):  # pièce supprimée
            return None
        return document_view(name)

    def pixel(self, viewport: QtCore.QObject, event: QtCore.QEvent) -> Point2:
        """Pixel de FreeCAD (origine en bas à gauche) sous l'évènement souris ``event`` de la
        zone d'affichage ``viewport``."""
        port = self._port
        x, y = view_point(viewport, *local_point(event), None if port is None else port.view)
        return float(x), float(y)

    def shown(self) -> bool:
        """Vrai si les poignées sont posées dans la vue 3D de la pièce."""
        return self._overlay is not None and self._overlay.shows()

    def start(self) -> None:
        """Pose l'incrustation et le filtre ; sans vue 3D du document, ne fait rien."""
        view = self._view()
        if self._filter is not None or not hasattr(view, "getSceneGraph"):
            return
        self._overlay = Overlay(ViewPort(view).scene_graph(), self._node_name)
        self._filter = _Filter(self)
        QtGui.QApplication.instance().installEventFilter(self._filter)
        self.refresh()

    def stop(self) -> None:
        """Retire le filtre et l'incrustation (sans effet s'ils ne sont pas posés)."""
        application = QtGui.QApplication.instance()
        try:  # le filtre d'application ne doit jamais survivre aux poignées
            if self._filter is not None and application is not None:
                application.removeEventFilter(self._filter)
        finally:
            self._filter = None
            try:
                if self._overlay is not None:
                    self._overlay.remove()
            finally:
                self._overlay = None
                self._port = None

    def refresh(self) -> None:
        """Poignées redessinées d'après l'état du contrôleur (rien si elles ne sont pas posées)."""
        view = self._view()
        if self._overlay is None or not hasattr(view, "getSceneGraph"):
            return
        self._port = self.port(view)
        self._overlay.draw(self.drawing(self._port))

    @abstractmethod
    def port(self, view: Any) -> FacePort:
        """Plan de la face des poignées dans ``view``."""

    @abstractmethod
    def drawing(self, port: FacePort) -> Drawing:
        """Dessin des poignées sur le plan ``port``."""

    def handle(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Évènement ``event`` de ``watched`` : vrai s'il est consommé par un geste. Les touches
        vont à :meth:`_key`, la souris de la vue des poignées à :meth:`_mouse` ; le reste revient
        aussitôt à Qt."""
        kind = event.type()
        if kind in _KEYS:
            return self._key(kind, event)
        port = self._port
        if (
            kind not in _MOUSE
            or port is None
            or not is_viewport_3d(watched)
            or not in_view(port, watched)
        ):
            if kind == QtCore.QEvent.MouseButtonRelease:
                self._released_elsewhere()
            return False
        return self._mouse(kind, event, port, self.pixel(watched, event))

    @abstractmethod
    def _released_elsewhere(self) -> None:
        """Bouton relâché hors de la vue des poignées."""

    @abstractmethod
    def _key(self, kind: QtCore.QEvent.Type, event: QtCore.QEvent) -> bool:
        """Touche (appui, relâchement, test de raccourci) : vrai si elle est consommée."""

    @abstractmethod
    def _mouse(
        self, kind: QtCore.QEvent.Type, event: QtCore.QEvent, port: FacePort, pixel: Point2
    ) -> bool:
        """Évènement souris de la vue des poignées, au pixel de FreeCAD ``pixel`` : vrai s'il
        est consommé par un geste."""

    @abstractmethod
    def cancel(self) -> None:
        """Geste en cours annulé (après une erreur dans :meth:`handle`)."""
