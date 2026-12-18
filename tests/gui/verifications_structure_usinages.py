# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérifications d'interface du panneau « Structure » : perçage rangé sous sa pièce (demande de
jv du 2026-12-18, revue du même jour).

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran) ; chaque vérification
renvoie la liste de ses problèmes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCADGui as Gui
from PySide import QtCore

from freecad.menuiserie import api
from freecad.menuiserie.core.structure.tree import NodeKind
from freecad.menuiserie.gui.structure_sync import StructureSync
from freecad.menuiserie.gui.structure_tree_widget import KEY_ROLE, KIND_ROLE, item_for
from tests.gui.verifications_panneau import ecarts
from tests.gui.verifications_structure import avec_panneau, noms_selectionnes, traiter
from tests.integration.bureau import Bureau


def _verifier_percage_sous_sa_piece(
    bureau: Bureau, _dock: Any, arbre: Any, synchro: StructureSync
) -> list[str]:
    percage = api.make_drilling(bureau.parts["P"])
    bureau.doc.recompute()
    synchro.refresh_now(force=True)
    traiter()
    ligne = item_for(arbre, percage.Name)
    if ligne is None:
        return ["ligne du perçage absente"]
    parent = ligne.parent()
    piece = bureau.shown("P").Name
    problemes = ecarts("genre", ligne.data(0, KIND_ROLE), NodeKind.MACHINING.value)
    problemes += ecarts(
        "sous sa pièce", None if parent is None else parent.data(0, KEY_ROLE), piece
    )
    problemes += ecarts("pièce repliée", None if parent is None else parent.isExpanded(), False)
    problemes += ecarts("glissable", bool(ligne.flags() & QtCore.Qt.ItemIsDragEnabled), False)
    if parent is not None:
        glisse = bool(parent.flags() & QtCore.Qt.ItemIsDragEnabled)
        problemes += ecarts("la pièce reste glissable", glisse, True)
    ligne.setSelected(True)
    traiter()
    problemes += ecarts("clic : perçage sélectionné", noms_selectionnes(), [percage.Name])
    arbre.itemDoubleClicked.emit(ligne, 0)
    traiter()
    problemes += ecarts("double-clic : panneau du perçage", bool(Gui.Control.activeDialog()), True)
    Gui.Control.closeDialog()
    traiter()
    return problemes


def verifier_structure_percage_sous_sa_piece() -> list[str]:
    return avec_panneau(_verifier_percage_sous_sa_piece)


VERIFICATIONS_STRUCTURE_USINAGES: tuple[Callable[[], list[str]], ...] = (
    verifier_structure_percage_sous_sa_piece,
)
