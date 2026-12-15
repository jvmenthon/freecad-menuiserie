# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fabrique unique des boîtes de message en texte brut (ADR 0069).

Qt par la couche ``PySide`` de FreeCAD. Un ``QMessageBox`` construit à la main garde le format
automatique de Qt : un libellé de document comme ``<b>…</b>`` y serait lu comme du HTML. Toute
boîte de l'atelier passe donc par :func:`plain_box` ; un test interdit ``QMessageBox(`` ailleurs.
"""

from __future__ import annotations

from typing import Any

from PySide import QtCore, QtGui

__all__ = ["plain_box", "plain_message"]


def plain_box(parent: Any, title: str, text: str, icon: Any = None) -> Any:
    """Boîte de message en texte brut, seule fabrique de ``QMessageBox`` de l'atelier : ``text``
    peut venir d'un fichier ou d'un document, Qt n'y interprète jamais de HTML (c'est le format
    automatique d'un ``QMessageBox`` construit à la main). L'appelant ajoute ses boutons, puis
    l'affiche (``exec`` ou ``show``). ``icon`` : une icône de ``QMessageBox`` (information par
    défaut)."""
    box = QtGui.QMessageBox(parent)
    box.setIcon(QtGui.QMessageBox.Icon.Information if icon is None else icon)
    box.setWindowTitle(title)
    box.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    box.setText(text)
    return box


def plain_message(parent: Any, title: str, text: str, *, error: bool) -> None:
    """Message à un bouton, en texte brut (voir :func:`plain_box`) ; avertissement si ``error``."""
    icon = QtGui.QMessageBox.Icon.Warning if error else QtGui.QMessageBox.Icon.Information
    plain_box(parent, title, text, icon).exec()
