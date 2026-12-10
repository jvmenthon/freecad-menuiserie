# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Empreinte » (spécification « Découpes et perçages » § 5 bis et § 7, ADR 0083, lot
U-i) : découpe dans une pièce l'empreinte d'une ou de plusieurs pièces traversantes (passage d'un
montant, d'un tube, d'une traverse en biais), jeu compris.

Même socle que « Percer » et « Découper » (:class:`~.machining.MachiningCommand` : sélection,
transaction, refus de l'api). Avec deux pièces sélectionnées ou plus, la première est la pièce à
découper et les autres les pièces traversantes ; avec une seule, le panneau attend la pièce
traversante dans la vue 3D. Le double-clic sur une empreinte rouvre le panneau
(``ViewProviderPartMachining``).
"""

from __future__ import annotations

from typing import Final

import FreeCADGui as Gui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.commands import hints
from freecad.menuiserie.gui.commands.machining import MachiningCommand
from freecad.menuiserie.gui.task_panels.footprint import CREATE_TRANSACTION, show_panel

FOOTPRINT: Final = "Menuiserie_Footprint"


class FootprintCommand(MachiningCommand):
    """Ouvre le panneau « Empreinte » sur les pièces sélectionnées."""

    NAME = FOOTPRINT
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_Footprint", "Empreinte")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_Footprint",
        "Découpe dans la pièce sélectionnée l'empreinte d'une ou de plusieurs pièces traversantes "
        "(montant, tube, traverse), avec un jeu tout autour (0,5 mm par défaut). La découpe suit "
        "la pièce traversante si elle bouge ou change de cotes ; elle n'est pas touchée.",
    )
    TRANSACTION = CREATE_TRANSACTION
    PREREQUISITE = hints.FOOTPRINT

    def open_panel(self, parts: list[DocumentObject]) -> None:
        """Panneau « Empreinte » : ``parts[0]`` est découpée, les autres la traversent."""
        show_panel(parts)


def register() -> None:
    """Enregistre la commande auprès de FreeCAD."""
    Gui.addCommand(FOOTPRINT, FootprintCommand())
