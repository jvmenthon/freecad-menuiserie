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

__all__ = ["FOOTPRINT", "ICON_SIZE", "SKETCH", "shape_icon"]

ICON_SIZE: Final = 32
SKETCH: Final = "sketch"  # vignettes des lots à venir : esquisse (U-f), empreinte (U-i)
FOOTPRINT: Final = "footprint"
_EDGE: Final = "#2a5f8f"
_FILL: Final = "#cfe3f5"
_ORANGE: Final = "#d9822b"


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


def _footprint(path: QtGui.QPainterPath) -> None:
    path.addRect(QtCore.QRectF(11, 5, 10, 22))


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
    FOOTPRINT: _footprint,
}


def shape_icon(kind: str) -> QtGui.QIcon:
    """Vignette de la forme ``kind`` (valeur de ``ShapeKind``, ``SKETCH`` ou ``FOOTPRINT``)."""
    pixmap = QtGui.QPixmap(ICON_SIZE, ICON_SIZE)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    path = QtGui.QPainterPath()
    _DRAWINGS[kind](path)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.setPen(QtGui.QPen(QtGui.QColor(_ORANGE if kind == FOOTPRINT else _EDGE), 1.5))
    painter.setBrush(QtGui.QColor(_FILL))
    painter.drawPath(path)
    painter.end()
    return QtGui.QIcon(pixmap)
