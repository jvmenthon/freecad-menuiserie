# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pixels de la vue 3D sous le pointeur, appris des évènements Coin de FreeCAD.

FreeCAD convertit chaque mouvement de la souris en évènement Coin (``SoLocation2Event``), dans le
repère où il dessine la scène : c'est ce repère que sa sélection utilise, et celui où les
étiquettes des poignées sont dessinées. :class:`CoinPointer` écoute ces évènements pendant que des
poignées sont posées et les apparie au point Qt du même mouvement, vu juste avant par le filtre
d'évènements de l'atelier : :class:`~freecad.menuiserie.core.pixel_fit.PixelFit` en tire la
conversion d'un clic. Aucun calcul de rapport de pixels de l'écran n'intervient (sous Windows à
150 %, le widget de la vue peut annoncer 1 : trace de jv du 2026-12-14). Sans mouvement observé,
:func:`~freecad.menuiserie.gui.view_pixels.view_point` sert de repli.
"""

from __future__ import annotations

import contextlib
from typing import Any, Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.pixel_fit import PixelFit
from freecad.menuiserie.gui.view_pixels import local_point, qt_point, view_point

__all__ = ["CoinPointer", "global_point"]

Point = tuple[float, float]
_ERRORS: Final = (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError)


def global_point(event: QtCore.QEvent) -> Point | None:
    """Point de l'écran (Qt) d'un évènement souris ; ``None`` s'il n'en a pas."""
    with contextlib.suppress(*_ERRORS):
        qt6 = hasattr(event, "globalPosition")
        position = event.globalPosition() if qt6 else event.globalPos()
        return float(position.x()), float(position.y())
    return None


def _move_type() -> Any:
    from pivy import coin  # pylint: disable=import-outside-toplevel  # vue 3D seulement

    return coin.SoLocation2Event.getClassTypeId()


class CoinPointer:
    """Mouvements de la souris de ``view`` appris de :meth:`start` à :meth:`stop`."""

    def __init__(self, view: Any = None) -> None:
        self._view = view
        self._fit = PixelFit()
        self._callback: Any = None
        self._pending: Point | None = None

    def start(self, view: Any = None) -> None:
        """Écoute les mouvements Coin de ``view`` (sinon de la vue donnée à la création) ; sans
        effet sans vue ou déjà posé."""
        if self._callback is not None:
            return
        if view is not None:
            self._view = view
            self._fit.clear()
        with contextlib.suppress(*_ERRORS, ImportError):
            returned = self._view.addEventCallbackPivy(_move_type(), self._on_move)
            # sans objet rendu, la méthode liée sert au retrait (deux méthodes liées au même
            # objet sont égales, ce que removeEventCallbackPivy compare)
            self._callback = self._on_move if returned is None else returned

    def stop(self) -> None:
        """Cesse d'écouter et oublie ce qui a été appris."""
        callback, self._callback = self._callback, None
        if callback is not None:
            with contextlib.suppress(*_ERRORS, ImportError):  # vue fermée entre-temps
                self._view.removeEventCallbackPivy(_move_type(), callback)
        self._fit.clear()
        self._pending = None

    def expect(self, event: QtCore.QEvent | None, in_view: bool = True) -> None:
        """Mouvement Qt vu par le filtre, avant que FreeCAD ne le convertisse : son point, s'il
        est vu sur la zone d'affichage de la vue (``in_view``), est apparié au prochain évènement
        Coin ; le même mouvement relayé ensuite à d'autres objets (la vue graphique qui porte la
        zone) ne l'efface pas. ``None`` : plus rien n'est attendu (mouvement consommé par un
        geste, que FreeCAD ne verra pas)."""
        if event is None:
            self._pending = None
        elif in_view and event.type() == QtCore.QEvent.MouseMove:
            self._pending = global_point(event)

    def _on_move(self, callback: Any) -> None:
        """Évènement Coin d'un mouvement : apparié au dernier point Qt attendu."""
        point, self._pending = self._pending, None
        if point is None:
            return
        with contextlib.suppress(*_ERRORS):
            x, y = callback.getEvent().getPosition().getValue()
            self._fit.add(point, (float(x), float(y)))

    def pixel(self, viewport: QtGui.QWidget, event: QtCore.QEvent) -> Point:
        """Pixel de la vue sous l'évènement souris ``event`` de ``viewport`` : appris des
        mouvements de FreeCAD, sinon calculé (:func:`view_point`)."""
        point = global_point(event)
        learned = None if point is None else self._fit.pixel(point)
        if learned is not None:
            return learned
        x, y = view_point(viewport, *local_point(event), self._view)
        return float(x), float(y)

    def qt_point(self, viewport: QtGui.QWidget, pixel: Point) -> Point:
        """Point Qt de ``viewport`` sous le pixel ``pixel`` de la vue (pour y poser un widget)."""
        learned = self._fit.point(pixel)
        if learned is not None:
            with contextlib.suppress(*_ERRORS):
                local = viewport.mapFromGlobal(QtCore.QPoint(round(learned[0]), round(learned[1])))
                return float(local.x()), float(local.y())
        return qt_point(viewport, pixel, self._view)
