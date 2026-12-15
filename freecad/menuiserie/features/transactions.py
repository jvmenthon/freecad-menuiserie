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
    """``own`` de :func:`in_transaction` pour un paramètre public ``transaction`` : vrai, ouverte
    ici (comme avant l'audit) ; faux, c'est celle de l'appelant. FreeCAD ouvre d'office une
    transaction implicite à la première modification d'un script : elle ne se distingue pas d'une
    transaction de macro, d'où le choix explicite laissé à l'appelant."""
    return transaction


@contextmanager
def in_transaction(doc: Document, title: str, *, own: bool | None = None) -> Iterator[None]:
    """Transaction ``title`` (déjà traduit) : ouverte ici, validée à la sortie normale, abandonnée
    (puis l'erreur relancée) sur toute ``BaseException``.

    ``own`` vrai : ouverte ici ; faux : c'est celle de l'appelant, qui la valide, rien n'est
    ouvert, validé ni abandonné ; ``None`` : ouverte ici seulement si ``doc`` n'a pas de
    transaction en cours (``HasPendingTransaction`` : une macro ou un script qui a déjà modifié
    le document garde la sienne)."""
    mine = (not doc.HasPendingTransaction) if own is None else own
    if not mine:
        yield
        return
    doc.openTransaction(title)
    try:
        yield
        doc.commitTransaction()
    except BaseException:  # y compris une validation qui échoue : rien ne reste ouvert
        abort_quietly(doc)
        raise
