# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérifications d'interface : une ligne choisie dans le panneau « Structure » est sélectionnée
dans l'arbre natif (onglet « Modèle »), dépliée sous son conteneur (Std Part de l'ensemble).

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.core.selection_path import container_chain, selection_target
from freecad.menuiserie.gui.structure_sync import StructureSync
from freecad.menuiserie.gui.structure_tree_widget import item_for
from tests.gui.verifications_panneau import ecarts
from tests.gui.verifications_structure import avec_panneau, traiter
from tests.integration.bureau import Bureau

NATIVE_TREE_CLASS = "Gui::TreeWidget"


def _arbres_natifs(panneau: Any) -> list[Any]:
    fenetre = Gui.getMainWindow()
    return [
        arbre
        for arbre in fenetre.findChildren(QtGui.QTreeWidget)
        if arbre is not panneau and arbre.metaObject().className() == NATIVE_TREE_CLASS
    ]


def _lignes_choisies(arbres: list[Any]) -> list[Any]:
    """Lignes sélectionnées des arbres natifs, après la mise à jour différée de FreeCAD."""
    for _ in range(20):
        traiter()
        lignes = [ligne for arbre in arbres for ligne in arbre.selectedItems()]
        if lignes:
            return lignes
        time.sleep(0.05)
    return []


def _ligne_montree_dans_l_arbre_natif(
    bureau: Bureau, _dock: Any, arbre: Any, _synchro: StructureSync
) -> list[str]:
    piece = bureau.shown("P")
    Gui.Selection.clearSelection()
    traiter()
    ligne = item_for(arbre, piece.Name)
    if ligne is None:
        return [f"aucune ligne pour {piece.Name}"]
    ligne.setSelected(True)
    traiter()
    chaine = container_chain(piece)
    haut, sous = selection_target(chaine)
    vu = [(s.Object.Name, tuple(s.SubElementNames)) for s in Gui.Selection.getSelectionEx("", 0)]
    problemes = [
        *ecarts("pièce rangée dans un conteneur", len(chaine) > 1, True),
        *ecarts("sélection par le chemin du conteneur", vu, [(haut, (sous,))]),
        *ecarts(
            "sélection résolue : la pièce",
            [o.Name for o in Gui.Selection.getSelection(bureau.doc.Name)],
            [piece.Name],
        ),
        *ecarts("ligne du panneau toujours choisie", ligne.isSelected(), True),
    ]
    natifs = _arbres_natifs(arbre)
    if not natifs:
        return [*problemes, "arbre natif introuvable"]
    choisies = _lignes_choisies(natifs)
    problemes += ecarts(
        "arbre natif : ligne de la pièce sélectionnée", [c.text(0) for c in choisies], [piece.Label]
    )
    parents = [c.parent() for c in choisies if c.parent() is not None]
    problemes += ecarts("arbre natif : parents dépliés", all(p.isExpanded() for p in parents), True)
    Gui.Selection.clearSelection()
    traiter()
    return problemes


def verifier_structure_ligne_montree_dans_l_arbre_natif() -> list[str]:
    return avec_panneau(_ligne_montree_dans_l_arbre_natif)


VERIFICATIONS_STRUCTURE_ARBRE_NATIF: tuple[Callable[[], list[str]], ...] = (
    verifier_structure_ligne_montree_dans_l_arbre_natif,
)
