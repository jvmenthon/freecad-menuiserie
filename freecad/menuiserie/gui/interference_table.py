# SPDX-License-Identifier: LGPL-2.1-or-later
"""Tableau du rapport de la vérification (ADR 0085, maquette B) : Nature, Pièces, Détail, Action.

Affiche les lignes de :func:`~freecad.menuiserie.core.interference.build_rows` sans rien décider :
la pastille de la nature (rouge, orange ou violette), le détail en infobulle complète et, en bout
de ligne, un lien par action proposée. Un contact rangé sous une ligne « non tenue » est en
retrait.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Sequence
from typing import Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference import Nature, ReportRow, RowAction
from freecad.menuiserie.features.i18n import translated

__all__ = ["ACTION_PREFIX", "ResultTable", "action_button", "plain_tip"]

ACTION_PREFIX: Final = "MenuiserieInterferenceAction_"
_COLUMNS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "Nature"),
    QT_TRANSLATE_NOOP("Menuiserie", "Pièces"),
    QT_TRANSLATE_NOOP("Menuiserie", "Détail"),
    QT_TRANSLATE_NOOP("Menuiserie", "Action"),
)
_ACTION_TEXT: Final = {
    RowAction.ASSEMBLE: QT_TRANSLATE_NOOP("Menuiserie", "Assembler…"),
    RowAction.IMPRINT: QT_TRANSLATE_NOOP("Menuiserie", "Empreinte…"),
    RowAction.GLUE: QT_TRANSLATE_NOOP("Menuiserie", "Coller"),
    RowAction.MOVE_CLOSER: QT_TRANSLATE_NOOP("Menuiserie", "Rapprocher…"),
    RowAction.REPAIR: QT_TRANSLATE_NOOP("Menuiserie", "Réparer les assemblages"),
}
_ACTION_TIP: Final = {
    RowAction.ASSEMBLE: QT_TRANSLATE_NOOP(
        "Menuiserie", "Choisir le type d'assemblage des deux pièces."
    ),
    RowAction.IMPRINT: QT_TRANSLATE_NOOP(
        "Menuiserie", "Creuser l'empreinte d'une pièce dans l'autre."
    ),
    RowAction.GLUE: QT_TRANSLATE_NOOP(
        "Menuiserie", "Coller les deux pièces : crée un assemblage Collage."
    ),
    RowAction.MOVE_CLOSER: QT_TRANSLATE_NOOP(
        "Menuiserie", "Déplacer ou agrandir une pièce jusqu'au contact."
    ),
    RowAction.REPAIR: QT_TRANSLATE_NOOP(
        "Menuiserie", "Ouvrir « Réparer les assemblages » : un assemblage défait relie ces pièces."
    ),
}
_DOT_COLORS: Final = {
    Nature.COLLISION: "#cc0000",
    Nature.COLLISION_DESPITE_JOINT: "#a40000",
    Nature.UNJOINED_CONTACT: "#f57900",
    Nature.NOT_HELD: "#75507b",
    Nature.FLOATING: "#75507b",
}
_DOT_PX: Final = 12
_INDENT: Final = "↳ "  # contact rangé sous une ligne « non tenue »
ActionHandler = Callable[[int, RowAction, QtGui.QWidget], None]  # (ligne, action, bouton)


def action_button(table: QtGui.QTableWidget, row: int, action: RowAction) -> QtGui.QWidget | None:
    """Bouton de l'action ``action`` de la ligne ``row`` du tableau, ``None`` s'il n'y est pas."""
    cell = table.cellWidget(row, len(_COLUMNS) - 1)
    return None if cell is None else cell.findChild(QtGui.QPushButton, ACTION_PREFIX + action.value)


def _dot(nature: Nature) -> QtGui.QIcon:
    pixmap = QtGui.QPixmap(_DOT_PX, _DOT_PX)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.setBrush(QtGui.QColor(_DOT_COLORS[nature]))
    painter.setPen(QtCore.Qt.NoPen)
    painter.drawEllipse(1, 1, _DOT_PX - 2, _DOT_PX - 2)
    painter.end()
    return QtGui.QIcon(pixmap)


def plain_tip(text: str) -> str:
    """Infobulle qui affiche ``text`` tel quel : un libellé de pièce comme ``<b>x</b>`` ne doit
    pas être lu comme du texte riche (Qt le ferait pour toute infobulle qui y ressemble). Le texte
    est échappé puis enveloppé d'une balise, pour que Qt le lise comme du texte riche sûr."""
    return f"<p style='white-space:pre-wrap'>{html.escape(text)}</p>"


def _cell(text: str, tip: str) -> QtGui.QTableWidgetItem:
    item = QtGui.QTableWidgetItem(text)
    item.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable)
    item.setToolTip(plain_tip(tip))
    return item


class ResultTable(QtGui.QTableWidget):  # type: ignore[misc]
    """Tableau en lecture seule des lignes du rapport, une ligne sélectionnable à la fois."""

    def __init__(self, parent: QtGui.QWidget | None = None) -> None:
        super().__init__(0, len(_COLUMNS), parent)
        self.setHorizontalHeaderLabels([translated(text) for text in _COLUMNS])
        self.verticalHeader().hide()
        self.setSelectionBehavior(QtGui.QAbstractItemView.SelectRows)
        self.setSelectionMode(QtGui.QAbstractItemView.SingleSelection)
        self.setEditTriggers(QtGui.QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        header = self.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QtGui.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtGui.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtGui.QHeaderView.Stretch)
        header.setSectionResizeMode(3, QtGui.QHeaderView.ResizeToContents)

    def fill(self, rows: Sequence[ReportRow], on_action: ActionHandler) -> None:
        """Remplace le contenu par ``rows`` ; ``on_action(ligne, action, bouton)`` est appelé au
        clic d'un lien d'action."""
        self.clearSelection()
        self.setRowCount(0)
        self.setRowCount(len(rows))
        for index, row in enumerate(rows):
            nature = (_INDENT if row.nested else "") + row.nature_text
            first = _cell(nature, row.description)
            first.setIcon(_dot(row.nature))
            self.setItem(index, 0, first)
            self.setItem(index, 1, _cell(row.parts_text, row.description))
            self.setItem(index, 2, _cell(row.detail, row.description))
            self.setCellWidget(index, 3, self._actions(index, row, on_action))

    @staticmethod
    def _actions(index: int, row: ReportRow, on_action: ActionHandler) -> QtGui.QWidget:
        cell = QtGui.QWidget()
        layout = QtGui.QHBoxLayout(cell)
        layout.setContentsMargins(4, 0, 4, 0)
        for action in row.actions:
            button = QtGui.QPushButton(translated(_ACTION_TEXT[action]), cell)
            button.setObjectName(ACTION_PREFIX + action.value)
            button.setFlat(True)
            button.setCursor(QtCore.Qt.PointingHandCursor)
            button.setToolTip(translated(_ACTION_TIP[action]))
            button.clicked.connect(
                lambda _checked=False, i=index, a=action, b=button: on_action(i, a, b)
            )
            layout.addWidget(button)
        layout.addStretch(1)
        return cell
