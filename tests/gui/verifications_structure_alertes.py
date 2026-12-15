# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérifications d'interface : alertes du panneau « Structure » (jv, 2026-12-01, maquette A).
Une pièce en bois dont le dessin a changé et un assemblage en erreur portent le triangle rouge
et leur message en infobulle ; les lignes qui les contiennent disent combien ; tout disparaît
quand c'est corrigé.

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran)."""

from __future__ import annotations

import gc
from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.core.structure.tree import NodeKind
from freecad.menuiserie.features.structure_source import row_key_of
from freecad.menuiserie.gui.structure_tree_widget import KEY_ROLE, KIND_ROLE
from tests.gui.aides_reparation import LARGEUR, laisser_passer, panneau
from tests.gui.verifications_panneau import annuler, avec_document, ecarts
from tests.gui.verifications_structure import panneau_structure, traiter
from tests.integration.aides_reparation import SPAN, build_caisson
from tests.integration.test_reference_encombrement import redraw

A_REPARER = "Le dessin de « T » a changé : ses assemblages sont à réparer."
REMEDE = "« Réparer les assemblages » replace les pièces voisines."


def _texte(bulle: str) -> str:
    """Texte affiché d'une infobulle (riche : balises retirées, entités décodées)."""
    return str(QtGui.QTextDocumentFragment.fromHtml(bulle).toPlainText()) if bulle else ""


def _lignes(arbre: Any) -> list[tuple[str, str, str, str]]:
    """(libellé, clé, genre, infobulle) de chaque ligne. Les enveloppes PySide des lignes sont
    libérées ici, arbre stable : jamais pendant le ``clear()`` d'un rafraîchissement suivant
    (SIGSEGV, voir ``verifications_structure_suppression._ramasser``)."""
    found = []
    iterator = QtGui.QTreeWidgetItemIterator(arbre)
    while iterator.value():
        item = iterator.value()
        found.append(
            (
                item.text(0),
                str(item.data(0, KEY_ROLE) or ""),
                str(item.data(0, KIND_ROLE) or ""),
                _texte(item.toolTip(0)),
            )
        )
        iterator += 1
    del item, iterator
    gc.collect()
    return found


def _bulles(arbre: Any) -> dict[str, str]:
    """Infobulle non vide de chaque ligne, par libellé."""
    return {texte: bulle for texte, _cle, _genre, bulle in _lignes(arbre) if bulle}


def _bulle_du_noeud(arbre: Any, genre: NodeKind) -> str:
    return next((b for _t, _c, g, b in _lignes(arbre) if g == genre.value), "")


def _bulle_de(arbre: Any, cle: str) -> str:
    return next((b for _t, c, _g, b in _lignes(arbre) if c == cle), "")


def _recalculer(doc: Any) -> None:
    """Recalcul, puis le panneau de réparation éventuel est fermé (« Annuler »)."""
    doc.recompute()
    laisser_passer(700)
    if panneau() is not None:
        annuler()
    traiter()
    laisser_passer(300)


def _alertes(doc: Any) -> list[str]:
    caisson = build_caisson(doc, shaped="T")
    dock, arbre, _synchro = panneau_structure()
    try:
        traiter()
        problemes = ecarts("aucune alerte au départ", _bulles(arbre), {})
        redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, LARGEUR)
        _recalculer(doc)
        bulle = _bulle_de(arbre, row_key_of(caisson.parts["T"]))
        problemes += ecarts("dessin changé signalé", bulle, A_REPARER)
        fond = caisson.parts["F"]
        fond.Placement.Base = fond.Placement.Base + App.Vector(0, 0, 900)
        _recalculer(doc)
        assemblages = {k: v for k, v in _bulles(arbre).items() if k.startswith("Tenon-mortaise")}
        problemes += [
            *ecarts("assemblages du fond en erreur", len(assemblages) >= 1, True),
            *ecarts("remède ajouté", all(REMEDE in v for v in assemblages.values()), True),
            *ecarts(
                "nœud replié : nombre",
                _bulle_du_noeud(arbre, NodeKind.JOINTS).endswith("à corriger."),
                True,
            ),
        ]
        fond.Placement.Base = fond.Placement.Base - App.Vector(0, 0, 900)
        redraw(caisson.sketches["T"], 0.0, 0.0, SPAN, LARGEUR)
        _recalculer(doc)
        return [*problemes, *ecarts("alertes retirées une fois corrigé", _bulles(arbre), {})]
    finally:
        Gui.Control.closeDialog()
        dock.hide()
        traiter()


def verifier_structure_alertes() -> list[str]:
    """Triangle rouge et infobulle sur les lignes cassées et sur celles qui les contiennent."""
    return avec_document("VerifStructureAlertes", _alertes)


VERIFICATIONS_STRUCTURE_ALERTES: tuple[Callable[[], list[str]], ...] = (verifier_structure_alertes,)
