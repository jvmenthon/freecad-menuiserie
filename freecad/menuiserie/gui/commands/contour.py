# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Contour » (spécification « Découpes et perçages » § 5 ter et § 7, ADR 0083, lot U-g) :
modifier le contour de la pièce sélectionnée en glissant ses points dans la vue 3D.

Même socle que « Percer », « Découper » et « Empreinte » (:class:`~.machining.MachiningCommand` :
sélection, transaction, refus de l'api), mais **une seule pièce** : la première de la sélection.
Elle porte un contour à quatre coins (la pièce entière : rien n'est enlevé) créé à l'ouverture, ou
son contour existant rouvert. Pas d'icône propre : celle de « Découper » (une nouvelle icône
demanderait trois propositions et le choix de jv). Le double-clic sur l'usinage Contour rouvre le
panneau (``ViewProviderPartMachining``).
"""

from __future__ import annotations

from typing import Final

import FreeCADGui as Gui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.gui.commands import hints
from freecad.menuiserie.gui.commands.machining import MachiningCommand
from freecad.menuiserie.gui.task_panels.contour import CREATE_TRANSACTION, show_panel

CONTOUR: Final = "Menuiserie_Contour"


class ContourCommand(MachiningCommand):
    """Ouvre le panneau « Contour » sur la première pièce sélectionnée."""

    NAME = CONTOUR
    ICON = "Menuiserie_Cutout.svg"
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_Contour", "Contour")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_Contour",
        "Modifie le contour de la pièce sélectionnée dans la vue 3D : glissez un point pour le "
        "déplacer, double-cliquez sur une arête pour ajouter un point, Suppr retire le point. "
        "Toutes les cotes du contour sont affichées ; la matière hors du contour est enlevée, "
        "dans la boîte de la pièce seulement.",
    )
    TRANSACTION = CREATE_TRANSACTION
    PREREQUISITE = hints.CONTOUR

    def open_panel(self, parts: list[DocumentObject]) -> None:
        """Panneau « Contour » de ``parts[0]`` (les autres pièces sélectionnées sont laissées)."""
        show_panel(parts[0])


def register() -> None:
    """Enregistre la commande auprès de FreeCAD."""
    Gui.addCommand(CONTOUR, ContourCommand())
