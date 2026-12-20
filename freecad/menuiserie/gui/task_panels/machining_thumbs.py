# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vignettes des formes du panneau « Découper » (maquette A) : un petit dessin par forme, tracé
avec Qt (pas de fichier d'icône : ce sont des signes de l'interface, pas des icônes de commande).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.machining import ShapeKind
from freecad.menuiserie.features.i18n import translated

__all__ = ["ICON_SIZE", "SKETCH", "place_thumb", "shape_icon", "thumb_button"]

ICON_SIZE: Final = 32
COLUMNS: Final = 4  # vignettes par ligne : tient dans la zone des tâches (~ 330 px)
SKETCH: Final = "sketch"  # vignette du lot à venir : esquisse (U-f)
_THUMB_HEIGHT: Final = ICON_SIZE + 22
_EDGE: Final = "#2a5f8f"
_FILL: Final = "#cfe3f5"


def _polygon(path: QtGui.QPainterPath, points: list[tuple[float, float]]) -> None:
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.closeSubpath()


def _rectangle(path: QtGui.QPainterPath) -> None:
    path.addRoundedRect(QtCore.QRectF(4, 8, 24, 16), 3, 3)


def _round(path: QtGui.QPainterPath) -> None:
    path.addEllipse(QtCore.QRectF(6, 6, 20, 20))


def _oblong(path: QtGui.QPainterPath) -> None:
    path.addRoundedRect(QtCore.QRectF(3, 11, 26, 10), 5, 5)


def _triangle(path: QtGui.QPainterPath) -> None:
    _polygon(path, [(16, 5), (28, 26), (4, 26)])


def _polygon_shape(path: QtGui.QPainterPath) -> None:
    angles = [math.radians(30 + 60 * index) for index in range(6)]
    _polygon(path, [(16 + 12 * math.cos(a), 16 - 12 * math.sin(a)) for a in angles])


def _arc(path: QtGui.QPainterPath) -> None:
    path.moveTo(4, 22)
    path.arcTo(QtCore.QRectF(4, 8, 24, 28), 180, -180)
    path.closeSubpath()


def _sector(path: QtGui.QPainterPath) -> None:
    path.moveTo(16, 24)
    path.arcTo(QtCore.QRectF(3, 11, 26, 26), 55, 70)
    path.closeSubpath()


def _points(path: QtGui.QPainterPath) -> None:
    _polygon(path, [(5, 25), (8, 8), (20, 12), (27, 6), (26, 25)])


def _sketch(path: QtGui.QPainterPath) -> None:
    path.moveTo(5, 25)
    path.cubicTo(8, 6, 16, 28, 21, 9)
    path.cubicTo(25, 24, 27, 22, 27, 25)
    path.closeSubpath()


_DRAWINGS: Final[dict[str, Callable[[QtGui.QPainterPath], None]]] = {
    ShapeKind.RECTANGLE.value: _rectangle,
    ShapeKind.ROUND.value: _round,
    ShapeKind.OBLONG.value: _oblong,
    ShapeKind.TRIANGLE.value: _triangle,
    ShapeKind.POLYGON.value: _polygon_shape,
    ShapeKind.ARC.value: _arc,
    ShapeKind.SECTOR.value: _sector,
    ShapeKind.POINTS.value: _points,
    SKETCH: _sketch,
}


def shape_icon(kind: str) -> QtGui.QIcon:
    """Vignette de la forme ``kind`` (valeur de ``ShapeKind`` ou ``SKETCH``)."""
    pixmap = QtGui.QPixmap(ICON_SIZE, ICON_SIZE)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    path = QtGui.QPainterPath()
    _DRAWINGS[kind](path)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.setPen(QtGui.QPen(QtGui.QColor(_EDGE), 1.5))
    painter.setBrush(QtGui.QColor(_FILL))
    painter.drawPath(path)
    painter.end()
    return QtGui.QIcon(pixmap)


def place_thumb(grid: QtGui.QGridLayout, button: QtGui.QWidget, index: int, shaped: int) -> None:
    """Vignette ``index`` dans la grille : les formes sur ``COLUMNS`` colonnes, puis les vignettes
    des lots à venir sur une dernière ligne, chacune sur la moitié de la largeur (pas de trou)."""
    if index < shaped:
        grid.addWidget(button, index // COLUMNS, index % COLUMNS)
        return
    half = COLUMNS // 2
    grid.addWidget(button, -(-shaped // COLUMNS), (index - shaped) * half, 1, half)


def thumb_button(kind: str, text: str) -> QtGui.QToolButton:
    """Vignette d'une forme : dessin et nom dessous, largeur donnée par la grille."""
    button = QtGui.QToolButton()
    button.setObjectName(f"shape_{kind}")
    button.setCheckable(True)
    button.setIcon(shape_icon(kind))
    button.setIconSize(QtCore.QSize(ICON_SIZE, ICON_SIZE))
    button.setText(translated(text))
    button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    button.setSizePolicy(QtGui.QSizePolicy.Policy.Expanding, QtGui.QSizePolicy.Policy.Fixed)
    button.setFixedHeight(_THUMB_HEIGHT)
    return button
