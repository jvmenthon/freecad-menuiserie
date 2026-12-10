# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commandes « Percer » et « Découper » (spécification « Découpes et perçages » § 7, ADR 0083) :
un usinage sur chaque pièce de bois sélectionnée (brute ou usinée), réglé dans un même panneau
de tâche paramétré par le mode.

« Percer » : trou, trou lamé, trou fraisé et leurs séries ; « Découper » : lumière et formes,
encoche, découpe de bord, rainure arrêtée, coin. Chaque commande ouvre le panneau dans une
transaction que « OK » valide (une entrée d'annulation) et « Annuler » abandonne. Un refus de
l'api (pièce trop petite, 500 usinages déjà posés) n'en laisse aucune et s'affiche dans la barre
d'état et la vue rapport. ``IsActive`` n'examine que la sélection. Le double-clic sur un usinage
rouvre le panneau (``ViewProviderPartMachining``).
"""

from __future__ import annotations

from typing import ClassVar, Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Mode
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.commands import hints
from freecad.menuiserie.gui.commands.base import TransactionCommand, report_refusal
from freecad.menuiserie.gui.pick_edge import part_of
from freecad.menuiserie.gui.task_panels.machining import CREATE_TRANSACTIONS, show_panel

DRILL: Final = "Menuiserie_Drill"
CUTOUT: Final = "Menuiserie_Cutout"
COMMANDS: Final = (DRILL, CUTOUT)


def selected_parts() -> list[DocumentObject]:
    """Pièces de bois (brutes) sélectionnées, une pièce usinée ramenée à sa brute, chacune une
    fois, dans l'ordre de sélection."""
    parts: list[DocumentObject] = []
    for obj in Gui.Selection.getSelection():
        part = part_of(obj)
        if part is not None and part not in parts:
            parts.append(part)
    return parts


class MachiningCommand(TransactionCommand):
    """Base de « Percer », « Découper » et « Empreinte » : le mode choisit le panneau (Template
    Method sur ``TransactionCommand`` : une sous-classe peut redéfinir :meth:`open_panel`)."""

    MODE: ClassVar[Mode]  # sans objet pour une sous-classe qui redéfinit ``open_panel``
    PREREQUISITE = hints.MACHINING

    def IsActive(self) -> bool:
        """Active avec un document, aucun panneau ouvert et au moins une pièce de bois
        sélectionnée."""
        return (
            App.ActiveDocument is not None
            and not task_control.dialog_open()
            and bool(selected_parts())
        )

    def Activated(self) -> None:
        """Panneau ouvert sur les pièces sélectionnées, dans la transaction de la commande ; un
        refus de l'api est signalé et la transaction abandonnée."""
        parts = selected_parts()
        if not parts:
            return
        parts[0].Document.openTransaction(translated(self.TRANSACTION))
        try:
            self.open_panel(parts)
        except (TypeError, ValueError) as error:  # transaction déjà abandonnée par show_panel
            report_refusal(str(error))

    def open_panel(self, parts: list[DocumentObject]) -> None:
        """Panneau du mode de la commande, ouvert sur ``parts``."""
        show_panel(self.MODE, parts)


class DrillCommand(MachiningCommand):
    """Ouvre le panneau « Percer » sur les pièces sélectionnées."""

    NAME = DRILL
    MODE = Mode.DRILL
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_Drill", "Percer")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_Drill",
        "Perce les pièces sélectionnées : trou, trou lamé ou trou fraisé, sur n'importe quelle "
        "face, seul ou en série (ligne, grille, système 32). Les cotes se prennent depuis le "
        "début, le centre ou la fin de la face.",
    )
    TRANSACTION = CREATE_TRANSACTIONS[Mode.DRILL]


class CutoutCommand(MachiningCommand):
    """Ouvre le panneau « Découper » sur les pièces sélectionnées."""

    NAME = CUTOUT
    MODE = Mode.CUT
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_Cutout", "Découper")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_Cutout",
        "Découpe les pièces sélectionnées : lumière (rectangle, rond, oblong, triangle, polygone, "
        "arc, secteur, points), encoche, découpe de bord, rainure arrêtée ou coin arrondi ou "
        "coupé, seule ou en série.",
    )
    TRANSACTION = CREATE_TRANSACTIONS[Mode.CUT]


def register() -> None:
    """Enregistre « Percer » et « Découper » auprès de FreeCAD (« Empreinte » et « Contour »
    s'enregistrent dans leur propre module)."""
    Gui.addCommand(DRILL, DrillCommand())
    Gui.addCommand(CUTOUT, CutoutCommand())
