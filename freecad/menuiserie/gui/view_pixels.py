# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pixels de FreeCAD d'une vue 3D : point Qt d'un clic converti dans le repère du rendu (origine en
bas à gauche), comme ``View3DInventorViewer::fromQPoint``.

Sous Windows, FreeCAD 26.3 rend la vue dans une fenêtre native posée dans le widget Qt, et ce
widget peut annoncer un rapport de pixels de 1 alors que le rendu est à 150 % (trace de jv du
2026-12-14) : la taille du rendu (``getSize``) rapportée à celle du widget fait foi.
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Iterator
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

__all__ = ["MAX_RATIO", "local_point", "qt_point", "render_ratio", "view_of", "view_point"]

View = Any
VIEW_3D: Final = "Gui::View3DInventor"
MAX_RATIO: Final = 8.0  # rapport de pixels plausible au plus (au-delà : celui du widget)
_ERRORS: Final = (ArithmeticError, AttributeError, RuntimeError, TypeError, ValueError)


def _candidates(view: View | None) -> Iterator[View]:
    """La vue donnée, la vue active, puis les vues 3D de tous les documents ouverts."""
    if view is not None:
        yield view
    with contextlib.suppress(*_ERRORS):
        yield Gui.activeView()
    with contextlib.suppress(*_ERRORS):
        for name in App.listDocuments():
            yield from Gui.getDocument(name).mdiViewsOfType(VIEW_3D)


def view_of(viewport: QtGui.QWidget, view: View | None = None) -> View | None:
    """Vue 3D dont ``viewport`` est la zone d'affichage (``view`` d'abord, puis la vue active et
    les vues de tous les documents) ; ``None`` si aucune."""
    for candidate in _candidates(view):
        with contextlib.suppress(*_ERRORS):
            if candidate.graphicsView().viewport() == viewport:
                return candidate
    return None


def local_point(event: Any) -> tuple[float, float]:
    """Point Qt d'un évènement souris dans le widget qui le reçoit (Qt 6, sinon Qt 5)."""
    position = event.position() if hasattr(event, "position") else event.pos()
    return float(position.x()), float(position.y())


def _plausible(ratio: float) -> bool:
    """Vrai pour un rapport de pixels fini, positif et au plus :data:`MAX_RATIO`."""
    return math.isfinite(ratio) and 0 < ratio <= MAX_RATIO


def render_ratio(viewport: QtGui.QWidget, view: View | None = None) -> tuple[float, float]:
    """Pixels de FreeCAD par point Qt de ``viewport``, en largeur et en hauteur : taille du rendu
    de sa vue 3D (``view`` si c'est elle, sinon cherchée parmi les vues ouvertes) sur celle du
    widget ; à défaut, le rapport de pixels du widget (1 s'il n'est pas plausible)."""
    found = view_of(viewport, view)
    with contextlib.suppress(*_ERRORS):
        if found is not None:
            width, height = (float(size) for size in found.getSize())
            ratios = width / viewport.width(), height / viewport.height()
            if all(_plausible(ratio) for ratio in ratios):
                return ratios
    with contextlib.suppress(*_ERRORS):
        ratio = float(viewport.devicePixelRatioF())
        if _plausible(ratio):
            return ratio, ratio
    return 1.0, 1.0


def view_point(
    viewport: QtGui.QWidget, x: float, y: float, view: View | None = None
) -> tuple[int, int]:
    """Point Qt ``(x, y)`` de la zone d'affichage en pixels de FreeCAD (origine en bas à gauche) ;
    ``view`` : la vue de ``viewport`` si elle est connue (:func:`render_ratio`)."""
    ratio_x, ratio_y = render_ratio(viewport, view)
    try:
        height = round(viewport.height() * ratio_y)
    except RuntimeError:  # widget détruit pendant l'évènement : point Qt tel quel
        return round(x), round(y)
    return round(x * ratio_x), height - round(y * ratio_y) - 1


def qt_point(
    viewport: QtGui.QWidget, pixel: tuple[float, float], view: View | None = None
) -> tuple[float, float]:
    """Point Qt de ``viewport`` sous le pixel de FreeCAD ``pixel`` : l'inverse de
    :func:`view_point` (pour poser un widget sur un point de la vue)."""
    ratio_x, ratio_y = render_ratio(viewport, view)
    try:
        height = round(viewport.height() * ratio_y)
    except RuntimeError:  # widget détruit : pixel tel quel
        return pixel
    return pixel[0] / ratio_x, (height - 1 - pixel[1]) / ratio_y
