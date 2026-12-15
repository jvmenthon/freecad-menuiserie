# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commandes de quincaillerie à deux pièces : coulisse de tiroir et charnières à cuvette.

Elles prolongent :class:`JointCommand` (module :mod:`freecad.menuiserie.gui.commands.joints`)
avec leurs particularités : la coulisse propose d'écarter les côtés qui se touchent, les
charnières lisent les rôles dans l'ordre de sélection (côté du caisson, puis porte).
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.feasible import feasible_joint
from freecad.menuiserie.gui import slide_room, task_control
from freecad.menuiserie.gui.commands import hints
from freecad.menuiserie.gui.commands.base import report_refusal
from freecad.menuiserie.gui.commands.joints import JointCommand, ordered_roles, selected_parts
from freecad.menuiserie.gui.task_panels.base import aborted_on_error
from freecad.menuiserie.gui.task_panels.joint import show_panel

DRAWER_SLIDE: Final = "Menuiserie_DrawerSlide"
HINGE: Final = "Menuiserie_Hinge"


class DrawerSlideCommand(JointCommand):
    """Coulisse de tiroir : côté de caisson et côté de tiroir face à face ; si les côtés se
    touchent, la coulisse est posée puis une fenêtre propose de réduire le tiroir ou d'élargir le
    meuble."""

    NAME = DRAWER_SLIDE
    FACTORY = api.make_drawer_slide
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_DrawerSlide", "Coulisse de tiroir")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_DrawerSlide",
        "Pose une coulisse à billes entre le côté de caisson (première pièce) et le côté de "
        "tiroir (seconde), face à face avec un jeu : longueur du commerce, hauteur et avant-trous "
        "au pas de 32 mm.",
    )
    TRANSACTION = QT_TRANSLATE_NOOP("Menuiserie", "Poser une coulisse de tiroir")
    PREREQUISITE = hints.SLIDE

    def Activated(self) -> None:
        """Coulisse posée dans sa transaction ; s'il manque du jeu, la fenêtre propose d'écarter
        les côtés (dans la même transaction), puis le panneau s'ouvre."""
        parts = selected_parts()
        if parts is None:
            return
        host, guest = ordered_roles(*parts)
        doc = App.ActiveDocument
        doc.openTransaction(translated(self.TRANSACTION))
        try:
            with aborted_on_error(task_control.booked_transaction(doc), doc):
                joint = api.make_drawer_slide(host, guest, check=feasible_joint)
                missing = api.slide_shortfall(joint)
                side = slide_room.choose(missing) if missing else None
                if side is not None:
                    for message in api.make_room_for_slide(joint, side):
                        App.Console.PrintWarning(f"{message}\n")
        except (TypeError, ValueError) as error:
            report_refusal(str(error))
            return
        show_panel(joint)


class HingeCommand(JointCommand):
    """Charnières à cuvette : côté de caisson (première pièce) et porte (seconde pièce)."""

    NAME = HINGE
    FACTORY = api.make_hinges
    MENU_TEXT = QT_TRANSLATE_NOOP("Menuiserie_Hinge", "Charnières à cuvette")
    TOOL_TIP = QT_TRANSLATE_NOOP(
        "Menuiserie_Hinge",
        "Pose des charnières à cuvette entre le côté de caisson (première pièce) et la porte "
        "(seconde) : cuvette Ø35 dans la porte, deux avant-trous de platine au pas de 32 mm "
        "dans le côté ; 2 charnières jusqu'à 900 mm de hauteur, 3 puis 4 au-delà.",
    )
    TRANSACTION = QT_TRANSLATE_NOOP("Menuiserie", "Poser des charnières à cuvette")
    PREREQUISITE = hints.HINGE

    @classmethod
    def roles(
        cls, first: DocumentObject, second: DocumentObject
    ) -> tuple[DocumentObject, DocumentObject]:
        """Le côté du caisson est la première pièce sélectionnée, la porte la seconde : la porte
        touche le côté par une face, ce qui ferait deviner les rôles à l'envers."""
        return first, second


def register() -> None:
    """Enregistre les commandes de quincaillerie à deux pièces auprès de FreeCAD."""
    Gui.addCommand(DRAWER_SLIDE, DrawerSlideCommand())
    Gui.addCommand(HINGE, HingeCommand())
