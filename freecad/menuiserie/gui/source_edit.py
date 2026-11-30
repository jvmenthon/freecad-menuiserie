# SPDX-License-Identifier: LGPL-2.1-or-later
"""Source d'une pièce en bois en cours d'édition : la pièce attend la fermeture de l'esquisse
(Sketcher) ou du corps (PartDesign) pour se recalculer.

Pendant l'édition, FreeCAD recalcule le corps à chaque trait : il peut être momentanément vide,
ouvert ou à plusieurs solides. La pièce garde alors sa forme d'avant (``execute`` ne fait rien) et
:class:`EditEnd` la recalcule quand l'édition se termine. L'observateur de l'interface n'est posé
que le temps de cette édition, puis retiré (CONTRIBUTING, compatibilité, point 2).
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.shaped_sources import source_holder

__all__ = ["EditEnd", "depends_on"]


def depends_on(part: DocumentObject, edited: DocumentObject) -> bool:
    """Vrai si ``edited`` est la source de la pièce en bois ``part``, le corps qui la range ou un
    objet dont elle dépend (esquisse d'un corps, fonction précédente)."""
    source = getattr(part, "Source", None)
    if source is None or edited.Document != part.Document:
        return False
    if edited in (source, source_holder(source)):
        return True
    return edited in source.OutListRecursive


class EditEnd:
    """Observateur de l'interface posé pendant l'édition d'une source : à la fin de l'édition, la
    pièce en bois est remise à recalculer et le document recalculé (hors de la notification, par
    minuterie), puis l'observateur est retiré. ``done`` est appelé au retrait."""

    def __init__(self, part: DocumentObject, done: Callable[[], None]) -> None:
        self._document = part.Document.Name
        self._part = part.Name
        self._done = done
        self._installed = False

    def install(self) -> None:
        """Pose l'observateur (une seule fois)."""
        if self._installed:
            return
        self._installed = True
        Gui.addDocumentObserver(self)

    def slotResetEdit(self, view_object: Any) -> None:
        """Fin d'une édition dans le document de la pièce : recalcul planifié."""
        try:
            if view_object.Object.Document.Name == self._document:
                QtCore.QTimer.singleShot(0, self._finish)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    def slotDeletedDocument(self, document: Any) -> None:
        """Document fermé pendant l'édition : l'observateur est retiré."""
        if getattr(getattr(document, "Document", None), "Name", None) == self._document:
            QtCore.QTimer.singleShot(0, self._remove)

    def _finish(self) -> None:
        """Retire l'observateur, remet la pièce à recalculer et recalcule le document, si plus
        rien n'y est en édition (sinon l'attente continue)."""
        if not self._installed:
            return
        try:
            doc = App.listDocuments().get(self._document)
            if doc is not None and Gui.getDocument(self._document).getInEdit() is not None:
                return  # une autre édition a commencé : la prochaine fin la recalculera
            self._remove()
            part = None if doc is None else doc.getObject(self._part)
            if part is not None:
                part.touch()
                doc.recompute()
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    def _remove(self) -> None:
        if not self._installed:
            return
        self._installed = False
        try:
            Gui.removeDocumentObserver(self)
        finally:
            self._done()
