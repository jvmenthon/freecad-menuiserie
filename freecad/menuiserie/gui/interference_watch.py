# SPDX-License-Identifier: LGPL-2.1-or-later
"""Observateur de documents du tableau de la vérification (ADR 0085, Q3) : recalcul d'un document
(revérification automatique), document actif changé, document fermé.

Il ne fait que prévenir le tableau, par trois fonctions ; il est posé tant que le tableau est
visible et retiré à sa fermeture (ADR 0007 : aucun observateur laissé en place). Une erreur est
écrite dans la vue rapport, jamais relancée dans la notification de FreeCAD.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Any

import FreeCAD as App

__all__ = ["DocumentWatch"]

DocumentCallback = Callable[[str], None]  # reçoit le nom du document


class DocumentWatch:
    """Observateur de documents de l'application, idempotent à la pose et au retrait."""

    def __init__(
        self, recomputed: DocumentCallback, activated: DocumentCallback, deleted: DocumentCallback
    ) -> None:
        self._recomputed = recomputed
        self._activated = activated
        self._deleted = deleted
        self._installed = False

    @property
    def installed(self) -> bool:
        """Vrai si l'observateur est posé."""
        return self._installed

    def install(self) -> None:
        """Pose l'observateur (sans effet s'il l'est déjà)."""
        if not self._installed:
            self._installed = True
            App.addDocumentObserver(self)

    def uninstall(self) -> None:
        """Retire l'observateur (sans effet s'il ne l'est pas)."""
        if self._installed:
            self._installed = False
            App.removeDocumentObserver(self)

    def slotRecomputedDocument(self, doc: Any) -> None:
        """Document recalculé : sa vérification est périmée."""
        self._call(self._recomputed, doc)

    def slotActivateDocument(self, doc: Any) -> None:
        """Document devenu actif : le tableau montre son rapport."""
        self._call(self._activated, doc)

    def slotDeletedDocument(self, doc: Any) -> None:
        """Document fermé : son rapport et sa mise en évidence disparaissent."""
        self._call(self._deleted, doc)

    @staticmethod
    def _call(action: DocumentCallback, doc: Any) -> None:
        try:
            action(str(doc.Name))
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
