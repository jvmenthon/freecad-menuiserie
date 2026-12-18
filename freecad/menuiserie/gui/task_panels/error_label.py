# SPDX-License-Identifier: LGPL-2.1-or-later
"""Étiquette du message d'un refus, commune aux panneaux « Percer », « Découper » et « Empreinte » :
texte brut sur plusieurs lignes, en rouge, nommée ``messageLabel`` (vérifications d'interface)."""

from __future__ import annotations

from typing import Final

from PySide import QtCore, QtGui

__all__ = ["error_label"]

_ERROR_STYLE: Final = "color: #c0392b;"


def error_label() -> QtGui.QLabel:
    """Étiquette ``messageLabel`` vide, à ajouter au formulaire."""
    label = QtGui.QLabel()
    label.setObjectName("messageLabel")
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    label.setStyleSheet(_ERROR_STYLE)
    return label
