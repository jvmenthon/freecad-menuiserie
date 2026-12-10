# SPDX-License-Identifier: LGPL-2.1-or-later
"""Désigner les pièces traversantes d'une empreinte dans la vue 3D (spécification § 5 bis, lot
U-i, maquette F de jv) : l'étape ② du panneau « Empreinte » attend un clic sur une pièce.

- clic : cette pièce devient l'unique pièce traversante ;
- Ctrl + clic : elle s'ajoute aux autres pièces traversantes.

Seule une pièce de bois est désignée (sa brute, une pièce usinée est lue par sa brute) : un ensemble
ou tout autre objet est ignoré. Les refus (la pièce découpée elle-même, boucle) sont ceux de l'API.
L'observateur de sélection n'est posé que le temps du panneau (ADR 0007, § 3).
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
from PySide import QtCore, QtGui

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.gui.selection_picker import SelectionPicker
from freecad.menuiserie.gui.task_panels.machining_pick import picked_reference

__all__ = ["ThroughPicked", "ThroughPicker"]

ThroughPicked = tuple[DocumentObject, bool]  # pièce brute, Ctrl enfoncé (ajouter aux autres)


def _ctrl_pressed() -> bool:
    return bool(QtGui.QApplication.keyboardModifiers() & QtCore.Qt.KeyboardModifier.ControlModifier)


class ThroughPicker(SelectionPicker[ThroughPicked]):
    """Observateur de sélection du panneau « Empreinte » : ``on_pick`` reçoit la pièce cliquée et
    l'état de Ctrl, ``on_ignored`` un clic qui ne désigne pas une pièce de bois."""

    def read(
        self, document: App.Document, top_name: str, sub: str, clicked: Any
    ) -> ThroughPicked | None:
        """Pièce de bois de l'élément cliqué, ``None`` pour un ensemble ou tout autre objet."""
        picked = picked_reference(document, top_name, sub)
        if picked is None or is_furniture(picked[0]):
            return None
        return picked[0], _ctrl_pressed()
