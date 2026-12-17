# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Vérifier l'assemblage » : collisions, contacts sans assemblage et pièces non tenues
(ADR 0085).

Portée : les éléments sélectionnés s'il y en a (leurs pièces sont vérifiées contre tout le
document), sinon tout le document actif. La commande ouvre le tableau ancré
(``gui/interference_dock``) et y lance la vérification ; elle n'écrit rien dans le document et
n'ouvre aucune transaction.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.interference_dock import show_panel

COMMAND_NAME: Final = "Menuiserie_CheckInterferences"


class CheckInterferencesCommand:
    """Vérifie la sélection, ou tout le document, et montre le rapport dans le tableau ancré."""

    NAME = COMMAND_NAME
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_CheckInterferences", "Vérifier l'assemblage")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_CheckInterferences",
        "Cherche les pièces qui se traversent, celles qui se touchent sans assemblage et celles "
        "que rien ne tient. S'il y a une sélection, ses pièces sont vérifiées contre tout le "
        "document ; sinon tout le document. Le résultat reste affiché sous la vue 3D pendant "
        "que vous corrigez.",
    )

    def GetResources(self) -> dict[str, str]:
        """Icône, libellé et infobulle (traduits par FreeCAD, contexte = nom de la commande)."""
        return {
            "Pixmap": icon_path(f"{self.NAME}.svg"),
            "MenuText": self.MENU_TEXT,
            "ToolTip": self.TOOL_TIP,
        }

    def IsActive(self) -> bool:
        """Active avec un document ouvert, tant qu'aucun panneau de tâche n'est ouvert (le
        tableau ancré, lui, ne grise rien)."""
        return App.ActiveDocument is not None and not task_control.dialog_open()

    def Activated(self) -> None:
        """Ouvre le tableau et lance la vérification du document actif (la sélection, si elle
        n'est pas vide, en est la portée)."""
        doc = App.ActiveDocument
        panel = show_panel()
        if doc is None or panel is None:
            return
        panel.check(doc, Gui.Selection.getSelection(doc.Name) or None)


def register() -> None:
    """Enregistre la commande auprès de FreeCAD."""
    Gui.addCommand(COMMAND_NAME, CheckInterferencesCommand())
