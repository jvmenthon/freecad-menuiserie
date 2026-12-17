# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dock du tableau de la vérification des collisions et des contacts (ADR 0085, maquette B).

Un panneau ancré (``QDockWidget``) sous la vue 3D, **pas un panneau de tâche** : il ne grise aucune
commande et n'ouvre aucune transaction. Ce module ne garde que le dock et son cycle de vie
(:func:`show_panel`, :func:`suspend`, :func:`resume`) ; le contenu est
:class:`~freecad.menuiserie.gui.interference_panel.InterferencePanel`. Visible, le dock observe
les documents ; masqué, il n'observe rien (ADR 0007).
"""

from __future__ import annotations

from typing import Final

import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.interference_panel import (
    CANCEL_NAME,
    PROGRESS_NAME,
    RECHECK_NAME,
    SELECTION_NAME,
    SUMMARY_NAME,
    TABLE_NAME,
    InterferencePanel,
)

__all__ = [
    "CANCEL_NAME",
    "DOCK_NAME",
    "PROGRESS_NAME",
    "RECHECK_NAME",
    "SELECTION_NAME",
    "SUMMARY_NAME",
    "TABLE_NAME",
    "InterferencePanel",
    "panel",
    "resume",
    "show_panel",
    "suspend",
]

DOCK_NAME: Final = "MenuiserieInterferenceDock"
_SUSPENDED: Final = "menuiserieSuspended"  # propriété du dock : masqué par l'atelier quitté
_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérifier l'assemblage")


class _InterferenceDock(QtGui.QDockWidget):  # type: ignore[misc]
    """Dock du tableau : visible, il observe les documents ; masqué, il n'observe rien."""

    def __init__(self, window: QtGui.QMainWindow) -> None:
        super().__init__(translated(_TITLE), window)
        self.setObjectName(DOCK_NAME)
        self.content = InterferencePanel(self)
        self.setWidget(self.content)
        self.visibilityChanged.connect(self._visibility_changed)
        # Le retrait passe par un objet Python ordinaire : le contenu (enfant du dock) peut être
        # détruit avant que ``destroyed`` n'arrive.
        watch = self.content.watch
        self.destroyed.connect(watch.uninstall)
        QtCore.QCoreApplication.instance().aboutToQuit.connect(watch.uninstall)

    def _visibility_changed(self, visible: bool) -> None:
        if visible:
            self.content.attach()
        else:
            self.content.detach()


def _find_dock() -> QtGui.QDockWidget | None:
    window = Gui.getMainWindow()
    return None if window is None else window.findChild(QtGui.QDockWidget, DOCK_NAME)


def panel() -> InterferencePanel | None:
    """Le contenu du tableau, ``None`` s'il n'a jamais été ouvert."""
    dock = _find_dock()
    return None if dock is None else dock.content


def show_panel() -> InterferencePanel | None:
    """Ouvre le tableau sous la vue 3D (créé à la première ouverture) et le rend ; ``None`` sans
    fenêtre principale."""
    window = Gui.getMainWindow()
    if window is None:
        return None
    dock = _find_dock()
    if dock is None:
        dock = _InterferenceDock(window)
        window.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
    dock.show()
    dock.raise_()
    return dock.content


def suspend() -> None:
    """Atelier quitté (ADR 0007) : le tableau visible est masqué, donc ses observateurs retirés ;
    il est noté « suspendu » pour que :func:`resume` le rouvre."""
    dock = _find_dock()
    if dock is not None and dock.isVisible():
        dock.setProperty(_SUSPENDED, True)
        dock.hide()


def resume() -> None:
    """Atelier retrouvé : le tableau masqué par :func:`suspend` se rouvre."""
    dock = _find_dock()
    if dock is not None and dock.property(_SUSPENDED):
        dock.setProperty(_SUSPENDED, False)
        dock.show()
