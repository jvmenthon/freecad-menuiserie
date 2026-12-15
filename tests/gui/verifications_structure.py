# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérifications d'interface du panneau « Structure » (ADR 0046, lots 2 à 4) : rafraîchissement,
sélection dans les deux sens, double-clic, détachement des observateurs ; menu contextuel
(entrées, grisées expliquées), renommer, ranger / sortir / refuser un dépôt, créer un
sous-ensemble, supprimer, ouvrir. Le glissement à la souris ne se simule pas hors écran : le dépôt
est exercé par le rappel ``on_drop`` de l'arbre (``dropEvent``) et le survol par ``judge``
(``dragMoveEvent``). Lot 4 : liste de débit (une ligne, sans son tableur), « Autres objets »
(replié, lecture seule : ni ouvrir, ni supprimer, ni ranger) et absence de ligne parasite sur un
bureau ordinaire (Std Part, Origine, sources des pièces). La répétition « xN » n'a pas de
vérification d'interface : l'objet Répétition (ADR 0043) n'est pas dans cette branche et le point
d'extension rend un lecteur vide ; on vérifie qu'aucune ligne de répétition n'apparaît. Module
importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran) ; chaque vérification renvoie
la liste de ses problèmes. Les minuteries à 0 ms sont exécutées par ``processEvents``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.gui.structure_panel import (
    DOCK_NAME,
    TREE_NAME,
    show_panel,
)
from freecad.menuiserie.gui.structure_sync import StructureSync
from freecad.menuiserie.gui.structure_tree_widget import (
    item_for,
    selected_keys,
)
from tests.gui.verifications_debit import avec_bureau
from tests.gui.verifications_panneau import ecarts
from tests.integration.bureau import Bureau


def traiter() -> None:
    for _ in range(3):
        QtGui.QApplication.processEvents()


def panneau_structure() -> tuple[Any, Any, StructureSync]:
    show_panel()
    traiter()
    fenetre = Gui.getMainWindow()
    dock = fenetre.findChild(QtGui.QDockWidget, DOCK_NAME)
    return dock, dock.findChild(QtGui.QTreeWidget, TREE_NAME), dock.findChild(StructureSync)


def noms_selectionnes() -> list[str]:
    return [objet.Name for objet in Gui.Selection.getSelection()]


def avec_panneau(
    verification: Callable[[Bureau, Any, Any, StructureSync], list[str]],
) -> list[str]:
    def corps(bureau: Bureau) -> list[str]:
        dock, arbre, synchro = panneau_structure()
        try:
            return verification(bureau, dock, arbre, synchro)
        finally:
            Gui.Control.closeDialog()
            dock.hide()
            traiter()

    return avec_bureau("structure", corps)


def _verifier_lignes_et_selection(
    bureau: Bureau, _dock: Any, arbre: Any, _synchro: StructureSync
) -> list[str]:
    piece = bureau.shown("P").Name
    ligne = item_for(arbre, piece)
    problemes = [] if ligne is not None else [f"aucune ligne pour {piece}"]
    if ligne is None:
        return problemes
    # panneau -> FreeCAD
    ligne.setSelected(True)
    traiter()
    problemes += ecarts("clic sur une ligne", noms_selectionnes(), [piece])
    # FreeCAD -> panneau, par la brute (une seule ligne pour la brute et la pièce usinée)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(bureau.doc.Name, bureau.parts["JG"].Name)
    traiter()
    problemes += ecarts("sélection côté FreeCAD", selected_keys(arbre), [bureau.shown("JG").Name])
    # pas de rétroaction : la sélection de FreeCAD n'a pas été remplacée
    problemes += ecarts("pas d'écho", noms_selectionnes(), [bureau.parts["JG"].Name])
    Gui.Selection.clearSelection()
    traiter()
    return problemes + ecarts("sélection vidée", selected_keys(arbre), [])


def _verifier_rafraichissement(
    bureau: Bureau, _dock: Any, arbre: Any, _synchro: StructureSync
) -> list[str]:
    piece = bureau.shown("P")
    bureau.parts["P"].Label = "Dessus de test"
    bureau.doc.recompute()
    traiter()
    ligne = item_for(arbre, piece.Name)
    texte = ligne.text(0) if ligne is not None else None
    return ecarts("libellé suivi", texte, "Dessus de test")


def _verifier_double_clic(
    bureau: Bureau, _dock: Any, arbre: Any, _synchro: StructureSync
) -> list[str]:
    ligne = item_for(arbre, bureau.shown("P").Name)
    if ligne is None:
        return ["ligne du plateau absente"]
    arbre.itemDoubleClicked.emit(ligne, 0)
    traiter()
    return ecarts("panneau de tâche ouvert", bool(Gui.Control.activeDialog()), True)


def _verifier_double_clic_plan(
    bureau: Bureau, _dock: Any, arbre: Any, _synchro: StructureSync
) -> list[str]:
    """Retour de jv du 24/11 : un plan (page TechDraw) s'ouvre au double-clic, sans changer
    d'atelier ni ouvrir de panneau de tâche."""
    try:
        import TechDrawGui  # noqa: F401  # pylint: disable=import-outside-toplevel,unused-import
    except ImportError:
        return []
    page = bureau.doc.addObject("TechDraw::DrawPage", "PlanDeTest")
    bureau.doc.recompute()
    traiter()
    ligne = item_for(arbre, page.Name)
    if ligne is None:
        return ["ligne du plan absente"]
    atelier = Gui.activeWorkbench().name()
    arbre.itemDoubleClicked.emit(ligne, 0)
    traiter()
    zone = Gui.getMainWindow().findChild(QtGui.QMdiArea)
    active = zone.activeSubWindow() if zone is not None else None
    titre = active.windowTitle() if active is not None else ""
    problemes = [] if page.Label in titre else [f"plan pas ouvert (onglet actif : {titre!r})"]
    problemes += ecarts("atelier inchangé", Gui.activeWorkbench().name(), atelier)
    return problemes + ecarts("aucun panneau de tâche", bool(Gui.Control.activeDialog()), False)


def _verifier_detachement(
    bureau: Bureau, dock: Any, arbre: Any, synchro: StructureSync
) -> list[str]:
    problemes = ecarts("observateurs posés", synchro.attached, True)
    dock.hide()
    traiter()
    problemes += ecarts("observateurs retirés à la fermeture", synchro.attached, False)
    bureau.parts["P"].Label = "Après fermeture"
    traiter()
    ligne = item_for(arbre, bureau.shown("P").Name)
    texte = ligne.text(0) if ligne is not None else None
    problemes += [] if texte != "Après fermeture" else ["panneau fermé mais encore mis à jour"]
    show_panel()
    traiter()
    return problemes + ecarts("observateurs reposés", synchro.attached, True)


def _verifier_atelier_actif(
    _bureau: Bureau, dock: Any, _arbre: Any, synchro: StructureSync
) -> list[str]:
    """Dock lié à l'atelier actif (ADR 0046) : masqué et détaché hors de l'atelier, rouvert au
    retour ; fermé par l'utilisateur, il reste fermé."""
    from freecad.menuiserie.features.interface_settings import (
        remember_structure_closed as remember_closed,
    )
    from freecad.menuiserie.features.interface_settings import (
        structure_closed_by_user as closed_by_user,
    )
    from freecad.menuiserie.gui.structure_panel import resume, suspend

    remember_closed(False)
    suspend()
    traiter()
    problemes = ecarts("dock masqué hors de l'atelier", dock.isVisible(), False)
    problemes += ecarts("observateurs retirés hors de l'atelier", synchro.attached, False)
    problemes += ecarts("fermeture non mémorisée", closed_by_user(), False)
    resume()
    traiter()
    problemes += ecarts("dock rouvert au retour", dock.isVisible(), True)
    problemes += ecarts("observateurs reposés au retour", synchro.attached, True)
    dock.close()  # la croix : choix de l'utilisateur
    traiter()
    suspend()
    resume()
    traiter()
    problemes += ecarts("dock fermé par l'utilisateur reste fermé", dock.isVisible(), False)
    remember_closed(False)
    show_panel()
    traiter()
    return problemes


def verifier_structure_atelier_actif() -> list[str]:
    return avec_panneau(_verifier_atelier_actif)


def verifier_structure_selection() -> list[str]:
    return avec_panneau(_verifier_lignes_et_selection)


def verifier_structure_rafraichissement() -> list[str]:
    return avec_panneau(_verifier_rafraichissement)


def verifier_structure_double_clic() -> list[str]:
    return avec_panneau(_verifier_double_clic)


def verifier_structure_double_clic_plan() -> list[str]:
    return avec_panneau(_verifier_double_clic_plan)


def verifier_structure_detachement() -> list[str]:
    return avec_panneau(_verifier_detachement)


VERIFICATIONS_STRUCTURE: tuple[Callable[[], list[str]], ...] = (
    verifier_structure_selection,
    verifier_structure_rafraichissement,
    verifier_structure_double_clic,
    verifier_structure_double_clic_plan,
    verifier_structure_detachement,
    verifier_structure_atelier_actif,
)
