# SPDX-License-Identifier: LGPL-2.1-or-later
"""Source d'une pièce en bois en cours d'édition : la pièce attend la fermeture de l'esquisse
(Sketcher) ou de la fonction (PartDesign) pour se recalculer.

Pendant l'édition, FreeCAD recalcule le corps à chaque trait : il peut être momentanément vide,
ouvert ou à plusieurs solides. La pièce garde alors sa forme d'avant (``execute`` ne fait rien,
contrat ``SourceEditGate``) et elle est inscrite auprès de l'attente de son document
(:class:`EditEnd`, une par document, quel que soit le nombre de pièces ou de copies). À la fin de
l'édition, les pièces inscrites sont remises à recalculer et le document est recalculé une fois ;
l'observateur de l'interface n'est posé que le temps de l'édition (CONTRIBUTING, compatibilité,
point 2). Le registre des attentes est vide hors d'une édition (:func:`waiting_documents`).
"""

from __future__ import annotations

import traceback
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.shaped_sources import depends_on_edited

__all__ = ["EditEnd", "defer", "source_edited", "waiting_documents"]

# Attentes en cours, par nom de document : vidé à la fin de chaque édition.
_WAITING: dict[str, EditEnd] = {}


def edited_object(doc_name: str) -> DocumentObject | None:
    """Objet en édition dans le document ``doc_name`` (``None`` s'il n'y en a pas)."""
    try:
        editing = Gui.getDocument(doc_name).getInEdit()
    except (AttributeError, NameError, ReferenceError, RuntimeError):
        return None
    return getattr(editing, "Object", None) if editing is not None else None


def source_edited(part: DocumentObject) -> bool:
    """Vrai si l'objet en édition dans le document de ``part`` est sa source ou un objet dont elle
    dépend."""
    edited = edited_object(part.Document.Name)
    return edited is not None and depends_on_edited(part, edited)


def defer(part: DocumentObject) -> None:
    """Inscrit ``part`` pour être recalculée à la fin de l'édition en cours de son document."""
    name = part.Document.Name
    waiter = _WAITING.get(name)
    if waiter is None:
        waiter = _WAITING[name] = EditEnd(name)
        waiter.install()
    waiter.add(part.Name)


def waiting_documents() -> tuple[str, ...]:
    """Documents dont une édition est attendue (vérifications : vide hors d'une édition)."""
    return tuple(sorted(_WAITING))


class EditEnd:
    """Attente de la fin d'une édition dans un document : observateur de l'interface posé à la
    première pièce inscrite, retiré à la fin de l'édition ou à la fermeture du document."""

    def __init__(self, document: str) -> None:
        self._document = document
        self._parts: set[str] = set()
        self._installed = False

    def add(self, part: str) -> None:
        """Pièce à recalculer à la fin de l'édition."""
        self._parts.add(part)

    def install(self) -> None:
        """Pose l'observateur (une seule fois)."""
        if not self._installed:
            self._installed = True
            Gui.addDocumentObserver(self)

    def slotResetEdit(self, view_object: Any) -> None:
        """Fin d'une édition dans le document : les pièces inscrites sont remises à recalculer
        tout de suite (le recalcul que Sketcher lance à la fermeture les reprend, dans la même
        transaction : « Annuler » rend aussi leur forme d'avant), puis le reste est fait par
        minuterie, hors de la notification."""
        try:
            doc = view_object.Object.Document
            if doc.Name != self._document:
                return
            self._touch(doc)
            QtCore.QTimer.singleShot(0, self._finish)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    def _touch(self, doc: App.Document) -> list[DocumentObject]:
        found = [part for name in sorted(self._parts) if (part := doc.getObject(name)) is not None]
        for part in found:
            part.touch()
        return found

    def slotDeletedDocument(self, document: Any) -> None:
        """Document fermé pendant l'édition : l'attente est abandonnée."""
        try:
            if document.Document.Name == self._document:
                QtCore.QTimer.singleShot(0, self._remove)
        except Exception:  # pylint: disable=broad-exception-caught
            QtCore.QTimer.singleShot(0, self._remove)  # document déjà détruit

    def _finish(self) -> None:
        """Si l'édition en cours (le cas échéant) ne touche aucune pièce inscrite : observateur
        retiré, et document recalculé une fois si une pièce inscrite est encore à recalculer."""
        if not self._installed:
            return
        try:
            doc = App.listDocuments().get(self._document)
            edited = edited_object(self._document) if doc is not None else None
            if doc is not None and edited is not None and self._still_waiting(doc, edited):
                return  # une autre édition de la source a commencé : la suivante recalculera
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
        names = set(self._parts)
        self._remove()
        try:
            doc = App.listDocuments().get(self._document)
            if doc is None:
                return
            stale = [obj for obj in doc.Objects if obj.Name in names and "Touched" in obj.State]
            if stale:  # pas de recalcul à la fermeture (édition par script) : il est fait ici
                doc.recompute()
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    def _still_waiting(self, doc: App.Document, edited: DocumentObject) -> bool:
        parts = (doc.getObject(name) for name in self._parts)
        return any(part is not None and depends_on_edited(part, edited) for part in parts)

    def _remove(self) -> None:
        """Retire l'observateur et l'attente du registre."""
        if _WAITING.get(self._document) is self:
            del _WAITING[self._document]
        if not self._installed:
            return
        self._installed = False
        try:
            Gui.removeDocumentObserver(self)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
