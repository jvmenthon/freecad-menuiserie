# SPDX-License-Identifier: LGPL-2.1-or-later
"""Voile de sélection des pièces texturées sélectionnées entières (ADR 0086, jv 2026-12-11).

Observateur de sélection posé à l'activation de l'atelier et retiré à sa désactivation (ADR
0007) : à chaque changement, les pièces texturables sélectionnées entières (dans l'arbre ou par
une commande, sans face ni arête) reçoivent le voile de la couleur de sélection de FreeCAD, les
autres le perdent. Une face sélectionnée garde le rendu de FreeCAD (bois multiplié par la couleur
de sélection) : FreeCAD 26.3 remplace lui-même la couleur de la face.

Les notifications d'une même rafale (sélection de plusieurs objets dans l'arbre) sont regroupées
en une seule mise à jour, faite au prochain tour de la boucle d'événements. Une erreur sur un
objet (objet supprimé, proxy d'un autre atelier) est écrite dans la vue rapport et n'empêche pas
de traiter les autres ; elle n'est jamais relancée dans la notification de FreeCAD.

Limites : un voile est porté par les nœuds Coin de la pièce. Si FreeCAD les reconstruit sans
changement de sélection (fermeture du document, ViewProvider rattaché de nouveau), le voile
disparaît jusqu'au prochain changement de sélection ; un objet fermé ou supprimé est simplement
oublié au changement suivant.
"""

from __future__ import annotations

import traceback
from typing import Any, Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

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
    """Apparence de l'objet ``(document, nom)`` s'il existe encore et est texturable.

    Peut lever si l'objet est en cours de suppression ou si son proxy (autre atelier) échoue :
    l'appelant isole chaque objet.
    """
    doc = App.listDocuments().get(key[0])
    obj = doc.getObject(key[1]) if doc is not None else None
    vobj = getattr(obj, "ViewObject", None)
    return appearance_of_view(vobj) if vobj is not None else None


def _report(key: WholeSelection) -> None:
    App.Console.PrintError(f"Voile de sélection de {key[0]}.{key[1]} :\n")
    App.Console.PrintError(traceback.format_exc())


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
        self._pending = False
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
            self._update()

    def uninstall(self) -> None:
        """Retire l'observateur et tous les voiles posés (sans effet s'il ne l'est pas)."""
        if self._installed:
            self._installed = False
            try:
                Gui.Selection.removeObserver(self)
            finally:
                self._apply(set())

    def refresh(self) -> None:
        """Demande une mise à jour des voiles au prochain tour de la boucle d'événements.

        Les demandes d'une même rafale de notifications n'en font qu'une.
        """
        if self._installed and not self._pending:
            self._pending = True
            QtCore.QTimer.singleShot(0, self._update)

    def _update(self) -> None:
        """Voile les pièces sélectionnées entières, retire le voile des autres."""
        self._pending = False
        if not self._installed:
            return
        try:
            wanted = _current_selection()
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            return
        self._apply(wanted)

    def _apply(self, wanted: set[WholeSelection]) -> None:
        """Retire le voile hors de ``wanted`` et le pose dans ``wanted``, objet par objet."""
        for key in self._veiled - wanted:
            try:
                appearance = _appearance(key)
                if appearance is not None:
                    appearance.unveil()
            except Exception:  # pylint: disable=broad-exception-caught
                _report(key)
        veiled: set[WholeSelection] = set()
        if wanted:
            try:
                color = _selection_color()
            except Exception:  # pylint: disable=broad-exception-caught
                App.Console.PrintError(traceback.format_exc())
                color = rgb_of_packed(DEFAULT_SELECTION_COLOR)
            for key in wanted:
                try:
                    appearance = _appearance(key)
                    if appearance is not None:
                        appearance.veil(color, VEIL_OPACITY)
                        veiled.add(key)
                except Exception:  # pylint: disable=broad-exception-caught
                    _report(key)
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


_VEIL = SelectionVeil()  # état de la session, remis à zéro par uninstall()


def veil() -> SelectionVeil:
    """Observateur de la session."""
    return _VEIL


def install() -> None:
    """Pose l'observateur (atelier activé)."""
    _VEIL.install()


def uninstall() -> None:
    """Retire l'observateur (atelier désactivé)."""
    _VEIL.uninstall()
