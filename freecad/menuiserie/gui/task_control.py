# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneaux de tâche de FreeCAD, d'une version à l'autre (ADR 0082).

Jusqu'à FreeCAD 1.1, un seul panneau de tâche est ouvert pour toute l'application. Depuis
FreeCAD 26.3, chaque document a le sien : ``task_control.dialog_open()`` ne voit que celui du
document actif et ``Gui.Control.closeDialog()`` ferme celui du document actif, qui n'est pas
forcément celui du panneau. L'atelier garde la règle de 1.1, « un seul panneau à la fois » :
:func:`dialog_open` regarde tous les documents ouverts, et un panneau se ferme dans son propre
document (:func:`close_dialog`, :func:`show_dialog`, :func:`active_task_dialog`).

Module sans état, réutilisable par un autre atelier.
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
import FreeCADGui as Gui

__all__ = [
    "active_task_dialog",
    "booked_transaction",
    "close_dialog",
    "dialog_open",
    "open_transaction",
    "panel_key",
    "per_document_dialogs",
    "show_dialog",
    "transaction_open",
]

FIRST_PER_DOCUMENT = (26, 3)  # FreeCAD 26.3 : panneau de tâche par document


def per_document_dialogs(version: list[str] | None = None) -> bool:
    """Vrai si FreeCAD (ou ``version``, au format de ``App.Version()``) a un panneau de tâche
    par document. Une version illisible compte comme ancienne (appels sans argument, sûrs)."""
    numbers = version if version is not None else App.Version()
    try:
        major = int(numbers[0])
        minor = int(numbers[1]) if len(numbers) > 1 and numbers[1] else 0
        return (major, minor) >= FIRST_PER_DOCUMENT
    except (IndexError, ValueError):
        return False


def _gui_document(doc: Any) -> Any:
    """Document de l'interface de ``doc`` (``None`` s'il est fermé ou absent)."""
    if doc is None:
        return None
    try:
        return Gui.getDocument(doc.Name)
    except (AttributeError, NameError, ReferenceError, RuntimeError):
        return None


def dialog_open(doc: Any = None) -> bool:
    """Vrai si un panneau de tâche (de l'atelier ou d'un autre) est ouvert dans ``doc`` (le
    document actif sans ``doc``). Avant 26.3, un panneau ouvert vaut pour tous les documents."""
    if not per_document_dialogs():
        return bool(Gui.Control.activeDialog())
    if doc is None:
        return bool(Gui.Control.activeDialog())
    gui_doc = _gui_document(doc)
    return gui_doc is not None and bool(Gui.Control.activeDialog(gui_doc))


def panel_key(doc: Any = None) -> str:
    """Clé du panneau de ``doc`` (du document actif sans ``doc``) dans le registre des panneaux
    de l'atelier : le nom du document sous 26.3, la chaîne vide avant (un seul panneau)."""
    if not per_document_dialogs():
        return ""
    target = doc if doc is not None else App.ActiveDocument
    return str(getattr(target, "Name", "") or "")


def transaction_open(transaction: tuple[str, int] | None, doc: Any = None) -> bool:
    """Vrai si ``transaction`` (``(nom, identifiant)``) est encore ouverte dans ``doc``. Sous
    26.3, ``App.getActiveTransaction()`` ne voit que le document actif : la transaction réservée
    par ``doc`` est lue par son identifiant."""
    if transaction is None:
        return False
    if per_document_dialogs() and doc is not None:
        try:
            return bool(doc.getBookedTransactionID() == transaction[1])
        except (AttributeError, ReferenceError, RuntimeError):
            return False
    return bool(App.getActiveTransaction() == transaction)


def show_dialog(panel: Any, doc: Any) -> None:
    """Affiche ``panel`` dans le document ``doc`` ; erreur si ``doc`` n'a plus d'interface
    (FreeCAD 26.3 l'afficherait dans un autre document)."""
    if not per_document_dialogs():
        Gui.Control.showDialog(panel)
        return
    gui_doc = _gui_document(doc)
    if gui_doc is None:
        raise RuntimeError(f"document sans interface : {getattr(doc, 'Name', doc)!r}")
    Gui.Control.showDialog(panel, gui_doc)


def close_dialog(doc: Any = None) -> None:
    """Ferme le panneau de tâche du document ``doc`` (du document actif sans ``doc``). Sous
    FreeCAD 26.3, rien si ``doc`` est déjà fermé : son panneau est parti avec lui, et celui du
    document actif n'est pas le sien."""
    if not per_document_dialogs() or doc is None:
        Gui.Control.closeDialog()
        return
    gui_doc = _gui_document(doc)
    if gui_doc is not None:
        Gui.Control.closeDialog(gui_doc)


def active_task_dialog(doc: Any) -> Any:
    """Boîte de tâche C++ du panneau ouvert dans ``doc`` (``None`` sans panneau, ou sous
    FreeCAD 26.3 si ``doc`` n'a plus d'interface)."""
    if not per_document_dialogs():
        return Gui.Control.activeTaskDialog()
    gui_doc = _gui_document(doc)
    return None if gui_doc is None else Gui.Control.activeTaskDialog(gui_doc)


def booked_transaction(doc: Any = None, name: str = "") -> tuple[str, int] | None:
    """Transaction ouverte dans ``doc`` (``(nom, identifiant)``, ``None`` sans transaction) ;
    celle du document actif sans ``doc``. Sous 26.3, ``doc.openTransaction`` la réserve dans
    ``doc`` lui-même mais ``App.getActiveTransaction()`` ne lit que le document actif :
    l'identifiant est lu dans ``doc``, et le nom aussi si ``doc`` est actif (sinon ``name``)."""
    active: tuple[str, int] | None = App.getActiveTransaction()
    if not per_document_dialogs() or doc is None:
        return active
    try:
        tid = int(doc.getBookedTransactionID())
    except (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError):
        return None
    if tid <= 0:
        return None
    if active is not None and active[1] == tid:
        return (str(active[0]), tid)
    return (name, tid)


def open_transaction(doc: Any, name: str) -> tuple[str, int] | None:
    """Ouvre la transaction ``name`` dans ``doc`` et la rend (:func:`booked_transaction`)."""
    doc.openTransaction(name)
    return booked_transaction(doc, name)
