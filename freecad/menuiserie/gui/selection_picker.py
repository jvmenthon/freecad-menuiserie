# SPDX-License-Identifier: LGPL-2.1-or-later
"""Observateur de sélection posé seulement pendant qu'un panneau attend un clic dans la vue 3D
(ADR 0007, § 3 : rien de permanent) ; patron de méthode : les sous-classes disent seulement ce
qu'un élément cliqué désigne (:meth:`SelectionPicker.read`).

Un clic qui désigne quelque chose le transmet (``on_pick``) hors du rappel de FreeCAD, après avoir
vidé la sélection (la pièce n'est pas laissée en surbrillance) ; un clic qui ne désigne rien est
signalé (``on_ignored``). Rien n'est transmis une fois l'observateur retiré (panneau fermé entre-
temps).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore

__all__ = ["SelectionPicker"]

Picked = TypeVar("Picked")


class SelectionPicker(Generic[Picked]):
    """Observateur de sélection d'un document ; ``read`` donne la cible d'un élément cliqué."""

    def __init__(
        self,
        document: App.Document,
        on_pick: Callable[[Picked], None],
        on_ignored: Callable[[], None] | None = None,
    ) -> None:
        self._document_name: str = document.Name
        self._on_pick = on_pick
        self._on_ignored = on_ignored
        self._active = False

    def read(self, document: App.Document, top_name: str, sub: str, clicked: Any) -> Picked | None:
        """Cible de l'élément ``sub`` de l'objet ``top_name`` (``clicked`` : point cliqué en
        coordonnées globales, s'il est connu) ; ``None`` si l'élément ne désigne rien."""
        raise NotImplementedError

    @property
    def active(self) -> bool:
        """Vrai tant que l'observateur est posé."""
        return self._active

    def start(self) -> None:
        """Pose l'observateur (idempotent)."""
        if not self._active:
            Gui.Selection.addObserver(self)
            self._active = True

    def stop(self) -> None:
        """Retire l'observateur (idempotent)."""
        if self._active:
            self._active = False
            Gui.Selection.removeObserver(self)

    def addSelection(self, doc: str, obj: str, sub: str, pos: Any) -> None:
        """Rappel de FreeCAD : un élément a été sélectionné ; la suite est différée hors du
        rappel."""
        if not self._active or doc != self._document_name:
            return
        try:
            clicked = App.Vector(*pos) if pos and len(pos) == 3 else None
            picked = self.read(App.getDocument(self._document_name), obj, sub, clicked)
        except (RuntimeError, ValueError, Part.OCCError):  # élément périmé : clic ignoré
            picked = None
        if picked is None:
            QtCore.QTimer.singleShot(0, self._ignored)
        else:
            QtCore.QTimer.singleShot(0, lambda: self._deliver(picked))

    def _ignored(self) -> None:
        if self._active and self._on_ignored is not None:
            self._on_ignored()

    def _deliver(self, picked: Picked) -> None:
        if not self._active:  # panneau fermé entre-temps : la sélection n'est pas touchée
            return
        Gui.Selection.clearSelection()
        self._on_pick(picked)
