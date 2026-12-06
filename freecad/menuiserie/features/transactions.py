# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gestionnaire de contexte unique des transactions du document (audit F1).

Une seule écriture du motif « ouvrir, valider ou abandonner » : toute sortie anormale
(``BaseException`` : ``KeyboardInterrupt``, ``SystemExit``, ``GeneratorExit`` compris) abandonne
la transaction ouverte ici, et une transaction déjà ouverte par l'appelant n'est jamais coupée
(``Document::openTransaction`` de FreeCAD valide d'office celle qui est en cours).
"""

from __future__ import annotations

import traceback
from collections.abc import Iterator
from contextlib import contextmanager

import FreeCAD as App

from freecad.menuiserie.features.freecad_types import Document

__all__ = ["abort_quietly", "in_transaction", "own_for"]


def abort_quietly(doc: Document) -> None:
    """Abandonne la transaction de ``doc`` ; un échec de l'abandon va dans la vue rapport (l'erreur
    d'origine, relancée par l'appelant, prime)."""
    try:
        doc.abortTransaction()
    except Exception:  # pylint: disable=broad-exception-caught
        App.Console.PrintError(traceback.format_exc())


def own_for(transaction: bool) -> bool | None:
    """``own`` de :func:`in_transaction` pour un paramètre public ``transaction`` : vrai,
    ouverte ici sauf si l'appelant en a déjà une en cours ; faux, c'est la sienne."""
    return None if transaction else False


@contextmanager
def in_transaction(doc: Document, title: str, *, own: bool | None = None) -> Iterator[None]:
    """Transaction ``title`` (déjà traduit) : ouverte ici, validée à la sortie normale, abandonnée
    (puis l'erreur relancée) sur toute ``BaseException``.

    ``own`` vrai : ouverte ici ; faux : c'est celle de l'appelant, qui la valide, rien n'est
    ouvert, validé ni abandonné ; ``None`` : ouverte ici seulement si l'application n'a aucune
    transaction active (``App.getActiveTransaction()``), une macro garde la sienne même encore
    vide (``Document.HasPendingTransaction`` ne la voit qu'après la première modification, et
    voit à tort une transaction implicite de script)."""
    mine = (App.getActiveTransaction() is None) if own is None else own
    if not mine:
        yield
        return
    doc.openTransaction(title)
    try:
        yield
    except BaseException:
        abort_quietly(doc)
        raise
    doc.commitTransaction()
