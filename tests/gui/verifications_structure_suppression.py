# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérifications d'interface : « Supprimer » un ensemble depuis le panneau « Structure » (menu et
touche Suppr) le supprime avec toutes ses pièces, sans fenêtre, d'un seul Ctrl+Z (ADR 0075).

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran) ; chaque vérification
renvoie la liste de ses problèmes."""

from __future__ import annotations

import gc
from collections.abc import Callable
from typing import Any

import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie import api
from freecad.menuiserie.core.structure_menu import Action
from freecad.menuiserie.features.furniture import furniture_of
from freecad.menuiserie.features.furniture_container import is_std_part, is_workshop
from freecad.menuiserie.gui.structure_sync import StructureSync
from freecad.menuiserie.gui.structure_tree_widget import select_keys, selected_keys
from tests.gui.verifications_assemblages import choix_de_suppression
from tests.gui.verifications_panneau import ecarts
from tests.gui.verifications_structure import avec_panneau, traiter
from tests.gui.verifications_structure_lot3 import actions_de
from tests.integration.bureau import Bureau


def _ramasser() -> None:
    """Ramasse-miettes vidé à un moment sûr (arbre stable) : aucune enveloppe PySide d'une ligne
    détruite ne doit être libérée pendant le ``clear()`` d'un rafraîchissement suivant (SIGSEGV
    intermittent, voir ``formulaire_nomme``)."""
    traiter()
    gc.collect()


def _contenu(doc: Any) -> list[str]:
    """Objets de l'atelier et Std Parts du document, par nom."""
    return sorted(o.Name for o in doc.Objects if is_workshop(o) or is_std_part(o))


def _apres(bureau: Bureau, avant: list[str], questions: list[Any], quoi: str) -> list[str]:
    """Tout est parti sans question, une entrée d'annulation ; Ctrl+Z rend tout."""
    doc = bureau.doc
    problemes = [
        *ecarts(f"{quoi} : aucune fenêtre", questions, []),
        *ecarts(f"{quoi} : tout est supprimé", _contenu(doc), []),
        *ecarts(f"{quoi} : une entrée d'annulation", len(doc.UndoNames), 1),
    ]
    doc.undo()
    doc.recompute()
    traiter()
    problemes += [
        *ecarts(f"{quoi} : Ctrl+Z rend tout", _contenu(doc), avant),
        *ecarts(f"{quoi} : pièce reliée", furniture_of(bureau.parts["P"]), bureau.furniture),
    ]
    doc.redo()  # l'observateur du Std Part (atelier actif) ne doit rien réécrire
    doc.recompute()
    _ramasser()
    return problemes + ecarts(f"{quoi} : Ctrl+Y supprime à nouveau", _contenu(doc), [])


def _preparer(bureau: Bureau) -> list[str]:
    doc = bureau.doc
    doc.UndoMode = 1
    doc.recompute()
    doc.clearUndos()
    traiter()
    return _contenu(doc)


def _verifier_menu(bureau: Bureau, dock: Any, _arbre: Any, _synchro: StructureSync) -> list[str]:
    avant = _preparer(bureau)
    with choix_de_suppression(True) as questions:
        fait = actions_de(dock).run_action(Action.DELETE, [bureau.furniture.Name])
        traiter()
    return ecarts("menu : entrée active", fait, True) + _apres(bureau, avant, questions, "menu")


def _touche(arbre: Any, filtre: Any, genre: Any) -> bool:
    evenement = QtGui.QKeyEvent(genre, QtCore.Qt.Key_Delete, QtCore.Qt.NoModifier)
    return bool(filtre.eventFilter(arbre, evenement))


def _verifier_touche(bureau: Bureau, dock: Any, arbre: Any, _synchro: StructureSync) -> list[str]:
    avant = _preparer(bureau)
    cle = bureau.furniture.Name
    select_keys(arbre, [cle])  # sans garder de ligne : l'arbre est reconstruit par la suppression
    if selected_keys(arbre) != [cle]:
        return ["aucune ligne pour l'ensemble"]
    _ramasser()
    filtre = actions_de(dock)
    with choix_de_suppression(True) as questions:
        prise = [
            _touche(arbre, filtre, QtCore.QEvent.ShortcutOverride),
            _touche(arbre, filtre, QtCore.QEvent.KeyPress),
        ]
        traiter()
    Gui.Selection.clearSelection()
    problemes = ecarts("Suppr : prise par le panneau", prise, [True, True])
    return problemes + _apres(bureau, avant, questions, "Suppr")


def _verifier_melee(bureau: Bureau, dock: Any, _arbre: Any, _synchro: StructureSync) -> list[str]:
    """Ensemble et pièce libre choisis ensemble : l'ensemble par l'atelier, puis la pièce par la
    suppression de FreeCAD (deux entrées d'annulation)."""
    libre = api.make_wood_part(600, 300, 18, "chene", mark="Libre", doc=bureau.doc)
    nom = libre.Name
    _preparer(bureau)
    with choix_de_suppression(True) as questions:
        actions_de(dock).run_action(Action.DELETE, [bureau.furniture.Name, nom])
        traiter()
    doc = bureau.doc
    _ramasser()
    return [
        *ecarts("mêlée : aucune fenêtre", questions, []),
        *ecarts("mêlée : tout est supprimé", [_contenu(doc), doc.getObject(nom)], [[], None]),
        *ecarts("mêlée : deux entrées d'annulation", len(doc.UndoNames), 2),
    ]


def verifier_structure_supprimer_ensemble() -> list[str]:
    return avec_panneau(_verifier_menu)


def verifier_structure_touche_suppr() -> list[str]:
    return avec_panneau(_verifier_touche)


def verifier_structure_suppression_melee() -> list[str]:
    return avec_panneau(_verifier_melee)


VERIFICATIONS_STRUCTURE_SUPPRESSION: tuple[Callable[[], list[str]], ...] = (
    verifier_structure_supprimer_ensemble,
    verifier_structure_touche_suppr,
    verifier_structure_suppression_melee,
)
