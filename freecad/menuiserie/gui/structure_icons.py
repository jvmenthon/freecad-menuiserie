# SPDX-License-Identifier: LGPL-2.1-or-later
"""Icônes des lignes du panneau « Structure » (ADR 0046) : chargement sûr, mis en cache ; triangle
rouge d'alerte posé en coin de l'icône d'une ligne cassée (jv, 2026-12-01, maquette A)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from PySide import QtCore, QtGui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.structure.icons import ICON_BY_KIND, ICON_BY_SUBTYPE

__all__ = ["alert_icon", "load_icons", "reset_icons"]

_CACHE: dict[str, QtGui.QIcon] = {}  # cache explicite et réinitialisable (:func:`reset_icons`)
_ALERTS: dict[str, QtGui.QIcon] = {}  # icônes avec triangle, par nom de fichier
_SIZE = 32  # dessinée en grand, réduite par Qt (écrans à haute densité)
_RED = (200, 30, 30)
_DARK_RED = (140, 10, 10)


def reset_icons() -> None:
    """Vide les caches (les icônes sont relues au prochain remplissage)."""
    _CACHE.clear()
    _ALERTS.clear()


def load_icons() -> Mapping[str, QtGui.QIcon]:
    """Une icône par nom de fichier (genres de ligne et types précis), lue une seule fois (le
    panneau se remplit à chaque modification du document). Un fichier absent ou illisible donne
    l'icône vide (la ligne s'affiche sans icône, sans erreur)."""
    if not _CACHE:
        for name in {*ICON_BY_KIND.values(), *ICON_BY_SUBTYPE.values()}:
            path = Path(icon_path(name))
            _CACHE[name] = QtGui.QIcon(str(path)) if path.is_file() else QtGui.QIcon()
    return _CACHE


def alert_icon(name: str) -> QtGui.QIcon:
    """Icône ``name`` (nom de fichier, ``""`` : sans icône) avec un triangle rouge
    « attention » dans le coin bas droit, mise en cache."""
    if name not in _ALERTS:
        pixmap = QtGui.QPixmap(_SIZE, _SIZE)
        pixmap.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(pixmap)
        try:
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            base = load_icons().get(name) or _file_icon(name)
            if base is not None and not base.isNull():
                painter.drawPixmap(0, 0, base.pixmap(_SIZE, _SIZE))
            _draw_warning(
                painter, QtCore.QRectF(_SIZE * 0.36, _SIZE * 0.36, _SIZE * 0.64, _SIZE * 0.64)
            )
        finally:
            painter.end()
        _ALERTS[name] = QtGui.QIcon(pixmap)
    return _ALERTS[name]


def _file_icon(name: str) -> QtGui.QIcon | None:
    """Icône du fichier ``name`` hors des genres de ligne (type d'assemblage…), ``None`` s'il
    n'existe pas."""
    path = Path(icon_path(name)) if name else None
    return QtGui.QIcon(str(path)) if path is not None and path.is_file() else None


def _draw_warning(painter: QtGui.QPainter, box: QtCore.QRectF) -> None:
    """Triangle rouge à point d'exclamation blanc, dans ``box``."""
    left, top, width, height = box.left(), box.top(), box.width(), box.height()
    triangle = QtGui.QPolygonF(
        [
            QtCore.QPointF(left + width / 2, top),
            QtCore.QPointF(left + width, top + height),
            QtCore.QPointF(left, top + height),
        ]
    )
    painter.setPen(QtGui.QPen(QtGui.QColor(*_DARK_RED), 1.5))
    painter.setBrush(QtGui.QColor(*_RED))
    painter.drawPolygon(triangle)
    pen = QtGui.QPen(QtCore.Qt.white, width / 8)
    pen.setCapStyle(QtCore.Qt.RoundCap)
    painter.setPen(pen)
    middle = left + width / 2
    painter.drawLine(
        QtCore.QPointF(middle, top + height * 0.36), QtCore.QPointF(middle, top + height * 0.66)
    )
    painter.drawPoint(QtCore.QPointF(middle, top + height * 0.84))
