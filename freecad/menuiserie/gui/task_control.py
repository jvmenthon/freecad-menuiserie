# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneaux de tâche et transactions par document (FreeCAD ≥ 26.3, ADR 0082).

Depuis FreeCAD 26.3, chaque document a son panneau de tâche et réserve sa propre transaction :
``Gui.Control`` sans argument ne voit que le document actif, et ``App.getActiveTransaction()``
ne lit que la transaction du document actif. Un panneau de l'atelier s'ouvre, se lit et se
ferme dans son propre document (:func:`show_dialog`, :func:`dialog_open`, :func:`close_dialog`,
:func:`active_task_dialog`) et lit sa transaction par son identifiant
(:func:`booked_transaction`, :func:`transaction_open`).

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
    "show_dialog",
    "transaction_open",
]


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
    document actif sans ``doc``)."""
    if doc is None:
        return bool(Gui.Control.activeDialog())
    gui_doc = _gui_document(doc)
    return gui_doc is not None and bool(Gui.Control.activeDialog(gui_doc))


def panel_key(doc: Any = None) -> str:
    """Clé du panneau de ``doc`` (du document actif sans ``doc``) dans le registre des panneaux
    de l'atelier : le nom du document."""
    target = doc if doc is not None else App.ActiveDocument
    return str(getattr(target, "Name", "") or "")


def transaction_open(transaction: tuple[str, int] | None, doc: Any = None) -> bool:
    """Vrai si ``transaction`` (``(nom, identifiant)``) est encore ouverte dans ``doc`` (dans
    le document actif sans ``doc``). ``App.getActiveTransaction()`` ne voit que le document
    actif : la transaction réservée par ``doc`` est lue par son identifiant."""
    if transaction is None:
        return False
    if doc is not None:
        try:
            return bool(doc.getBookedTransactionID() == transaction[1])
        except (AttributeError, ReferenceError, RuntimeError):
            return False
    return bool(App.getActiveTransaction() == transaction)


def show_dialog(panel: Any, doc: Any) -> None:
    """Affiche ``panel`` dans le document ``doc`` ; erreur si ``doc`` n'a plus d'interface
    (FreeCAD l'afficherait dans le document actif)."""
    gui_doc = _gui_document(doc)
    if gui_doc is None:
        raise RuntimeError(f"document sans interface : {getattr(doc, 'Name', doc)!r}")
    Gui.Control.showDialog(panel, gui_doc)


def close_dialog(doc: Any = None) -> None:
    """Ferme le panneau de tâche du document ``doc`` (du document actif sans ``doc``). Rien si
    ``doc`` est déjà fermé : son panneau est parti avec lui, et celui du document actif n'est
    pas le sien."""
    if doc is None:
        Gui.Control.closeDialog()
        return
    gui_doc = _gui_document(doc)
    if gui_doc is not None:
        Gui.Control.closeDialog(gui_doc)


def active_task_dialog(doc: Any) -> Any:
    """Boîte de tâche C++ du panneau ouvert dans ``doc`` (``None`` sans panneau, ou si
    ``doc`` n'a plus d'interface)."""
    gui_doc = _gui_document(doc)
    return None if gui_doc is None else Gui.Control.activeTaskDialog(gui_doc)


def booked_transaction(doc: Any = None, name: str = "") -> tuple[str, int] | None:
    """Transaction ouverte dans ``doc`` (``(nom, identifiant)``, ``None`` sans transaction) ;
    celle du document actif sans ``doc``. ``doc.openTransaction`` la réserve dans ``doc``
    lui-même mais ``App.getActiveTransaction()`` ne lit que le document actif :
    l'identifiant est lu dans ``doc``, et le nom aussi si ``doc`` est actif (sinon ``name``)."""
    active: tuple[str, int] | None = App.getActiveTransaction()
    if doc is None:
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
