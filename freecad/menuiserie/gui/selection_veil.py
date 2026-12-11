# SPDX-License-Identifier: LGPL-2.1-or-later
"""Voile de sélection des pièces texturées sélectionnées entières (ADR 0086, jv 2026-12-11).

Observateur de sélection posé à l'activation de l'atelier et retiré à sa désactivation (ADR
0007) : à chaque changement, les pièces texturables sélectionnées entières (dans l'arbre ou par
une commande, sans face ni arête) reçoivent le voile de la couleur de sélection de FreeCAD, les
autres le perdent. Une face sélectionnée garde le rendu de FreeCAD (bois multiplié par la couleur
de sélection) : FreeCAD 26.3 remplace lui-même la couleur de la face. Une erreur est écrite dans
la vue rapport, jamais relancée dans la notification de FreeCAD.
"""

from __future__ import annotations

import traceback
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie.core.selection_veil import (
    DEFAULT_SELECTION_COLOR,
    VEIL_OPACITY,
    WholeSelection,
    rgb_of_packed,
    whole_objects,
)
from freecad.menuiserie.gui.part_appearance import PartAppearance, appearance_of_view

__all__ = ["SelectionVeil", "install", "uninstall", "veil"]

_VIEW_PARAMS: Final = "User parameter:BaseApp/Preferences/View"
_SELECTION_COLOR: Final = "SelectionColor"


def _selection_color() -> tuple[float, float, float]:
    """Couleur de sélection choisie dans les préférences de FreeCAD."""
    packed = App.ParamGet(_VIEW_PARAMS).GetUnsigned(_SELECTION_COLOR, DEFAULT_SELECTION_COLOR)
    return rgb_of_packed(int(packed))


def _appearance(key: WholeSelection) -> PartAppearance | None:
    """Apparence de l'objet ``(document, nom)`` s'il existe encore et est texturable."""
    doc = App.listDocuments().get(key[0])
    obj = doc.getObject(key[1]) if doc is not None else None
    vobj = getattr(obj, "ViewObject", None)
    return appearance_of_view(vobj) if vobj is not None else None


def _current_selection() -> set[WholeSelection]:
    """Objets sélectionnés entiers, tous documents confondus."""
    selection = Gui.Selection.getSelectionEx("*")
    return whole_objects(
        (sel.DocumentName, sel.ObjectName, tuple(sel.SubElementNames)) for sel in selection
    )


class SelectionVeil:
    """Observateur de sélection qui pose et retire le voile des pièces texturées."""

    def __init__(self) -> None:
        self._installed = False
        self._veiled: set[WholeSelection] = set()

    @property
    def installed(self) -> bool:
        """Vrai si l'observateur est posé."""
        return self._installed

    def install(self) -> None:
        """Pose l'observateur et voile la sélection en cours (sans effet s'il l'est déjà)."""
        if not self._installed:
            Gui.Selection.addObserver(self)
            self._installed = True
            self.refresh()

    def uninstall(self) -> None:
        """Retire l'observateur et tous les voiles posés (sans effet s'il ne l'est pas)."""
        if self._installed:
            self._installed = False
            Gui.Selection.removeObserver(self)
            self._apply(set())

    def refresh(self) -> None:
        """Voile les pièces sélectionnées entières, retire le voile des autres."""
        try:
            self._apply(_current_selection())
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())

    def _apply(self, wanted: set[WholeSelection]) -> None:
        for key in self._veiled - wanted:
            appearance = _appearance(key)
            if appearance is not None:
                appearance.unveil()
        color = _selection_color()
        veiled: set[WholeSelection] = set()
        for key in wanted:
            appearance = _appearance(key)
            if appearance is not None:
                appearance.veil(color, VEIL_OPACITY)
                veiled.add(key)
        self._veiled = veiled

    # Notifications de Gui.Selection : arguments imposés par FreeCAD.
    def addSelection(self, *_args: Any) -> None:
        """Objet ou sous-élément ajouté à la sélection."""
        self.refresh()

    def removeSelection(self, *_args: Any) -> None:
        """Objet ou sous-élément retiré de la sélection."""
        self.refresh()

    def setSelection(self, *_args: Any) -> None:
        """Sélection remplacée."""
        self.refresh()

    def clearSelection(self, *_args: Any) -> None:
        """Sélection vidée."""
        self.refresh()


_VEIL = SelectionVeil()


def veil() -> SelectionVeil:
    """Observateur de la session."""
    return _VEIL


def install() -> None:
    """Pose l'observateur (atelier activé)."""
    _VEIL.install()


def uninstall() -> None:
    """Retire l'observateur (atelier désactivé)."""
    _VEIL.uninstall()
