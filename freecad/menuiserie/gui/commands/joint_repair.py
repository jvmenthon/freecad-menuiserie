# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Réparer les assemblages » (ADR 0074, spécification « Réparer les assemblages », § 7) :
ouvre le panneau de réparation sur la sélection, ou sur tout le document si aucune pièce en bois
n'est sélectionnée.

Grisée tant qu'aucune pièce en bois n'a un dessin modifié ; l'infobulle dit pourquoi (ADR 0052). Le
panneau ouvre sa propre transaction (une entrée d'annulation) ; ``IsActive`` ne lit que
``DrawnBounds`` et ``SourceBounds``, jamais la source des pièces.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair import settle_references
from freecad.menuiserie.features.joint_repair_check import DrawingKey, modified_parts, scope_of
from freecad.menuiserie.features.joint_repair_text import REPAIR_TRANSACTION
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.commands import hints
from freecad.menuiserie.gui.commands.base import TransactionCommand, report_refusal
from freecad.menuiserie.gui.joint_repair_watch import refusal_callback
from freecad.menuiserie.gui.task_panels.joint_repair import open_panel

COMMAND_NAME: Final = "Menuiserie_RepairJoints"


def parts_to_repair() -> list[DocumentObject]:
    """Pièces en bois modifiées de la sélection, ou du document actif si la sélection n'en
    contient aucune ; vide sans document."""
    doc = App.ActiveDocument
    if doc is None:
        return []
    return modified_parts(scope_of(Gui.Selection.getSelection(), doc))


class RepairJointsCommand(TransactionCommand):
    """Ouvre le panneau « Réparer les assemblages ». ``refused`` est l'ensemble des dessins
    refusés de l'atelier (le même que celui de l'observateur)."""

    NAME = COMMAND_NAME
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_RepairJoints", "Réparer les assemblages")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_RepairJoints",
        "Replace les pièces assemblées autour d'une pièce en bois dont le dessin a changé : les "
        "pièces voisines sont déplacées ou allongées, les actions sont montrées avant d'être "
        "écrites.",
    )
    TRANSACTION = REPAIR_TRANSACTION
    PREREQUISITE = hints.REPAIR_JOINTS

    def __init__(self, refused: set[DrawingKey]) -> None:
        self._refused = refused

    def IsActive(self) -> bool:
        """Active avec un document, aucun panneau ouvert et une pièce en bois modifiée."""
        return not task_control.dialog_open() and bool(parts_to_repair())

    def Activated(self) -> None:
        """Références initialisées ou recalées (sans panneau), puis panneau ouvert sur les pièces
        modifiées ; « Annuler » est mémorisé dans les refus de l'atelier pour que ce même dessin ne
        soit pas reproposé. Un refus traduit (ensemble non relié, règle à choisir) est montré comme
        celui des autres commandes."""
        doc = App.ActiveDocument
        if doc is None:
            return
        try:
            settle_references(doc)
            parts = parts_to_repair()
            if parts:
                open_panel(parts, refusal_callback(self._refused))
        except ValueError as error:
            report_refusal(str(error))


def register(refused: set[DrawingKey]) -> None:
    """Enregistre la commande auprès de FreeCAD ; ``refused`` : refus mémorisés de l'atelier."""
    Gui.addCommand(COMMAND_NAME, RepairJointsCommand(refused))
