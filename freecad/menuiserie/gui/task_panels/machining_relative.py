# SPDX-License-Identifier: LGPL-2.1-or-later
"""Saisie d'une cote en pourcentage ou en fraction dans le panneau « Percer » et « Découper »
(spécification « Cotes relatives et contraintes » § 2, lot C-a de l'issue #317).

Le champ de cote est un ``Gui::QuantitySpinBox`` de FreeCAD : il lit « 120 », « 12 cm », une
expression (« = »), pas « 1/3 » ni « 50 % ». :class:`RelativeInput` regarde le texte tapé (Entrée
ou perte du focus) et, s'il s'écrit comme une part, le confie à :class:`RelativeSupport` au lieu du
champ ; toute autre saisie suit son chemin ordinaire (mm, unités, expression, aperçu en direct).
:class:`RelativeSupport` calcule les valeurs (cœur pur ``relative_plan``), les écrit comme une
saisie du panneau, puis pose l'expression native sur l'usinage de chaque pièce ; il rend aussi la
légende « = 1/3 de la longueur » du champ et les liens de la vue 3D (``RelativeHooks``).
"""

from __future__ import annotations

import weakref
from collections.abc import Callable
from typing import Any, Final, Protocol

from PySide import QtCore, QtGui

from freecad.menuiserie import api
from freecad.menuiserie.core.machining.panel_position import POSITION_OFFSETS, PanelPosition
from freecad.menuiserie.core.machining.relative import (
    POSITION_PROPERTIES,
    SIZE_PROPERTIES,
    Relative,
    RelativeHooks,
    RelativePlan,
    RelativeRead,
    SizeExpression,
    is_relative_syntax,
    read_relative,
    relative_caption,
    relative_plan,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.part_machining_frames import part_size
from freecad.menuiserie.features.part_machining_relative import refuse_referenced
from freecad.menuiserie.gui.task_panels.base import Widget
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["RelativeHost", "RelativeInput", "RelativeSupport", "caption_text", "relative_input"]

RELATIVE_PROPS: Final = (*POSITION_PROPERTIES, *SIZE_PROPERTIES)
_ENTER_KEYS: Final = (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter)


def caption_text(read: RelativeRead) -> str:
    """Légende traduite d'une cote relative : « = 1/3 de la longueur », « = 50 % de la largeur + 80
    mm »."""
    template, params = relative_caption(read)
    return translated(template, {**params, "of": translated(params["of"])})


class RelativeInput(QtCore.QObject):  # type: ignore[misc]
    """Filtre posé sur le champ de saisie d'un ``Gui::QuantitySpinBox`` : une part tapée
    (« 1/3 », « 50 % ») n'est pas lue par le champ mais envoyée à ``on_text(propriété, texte)``,
    après Entrée (la touche est consommée) ou au départ du focus ; le rappel est différé, hors de
    l'évènement du champ. Détruit avec le champ."""

    def __init__(self, field: Widget, prop: str, on_text: Callable[[str, str], None]) -> None:
        super().__init__(field)
        self._prop = prop
        self._on_text = weak_method(on_text)
        self._line = field.findChild(QtGui.QLineEdit)
        if self._line is not None:
            self._line.installEventFilter(self)

    def eventFilter(self, watched: Any, event: Any) -> bool:
        """Entrée sur une part : consommée ; départ du focus : la part est envoyée aussi."""
        kind = event.type()
        if self._line is None or kind not in (QtCore.QEvent.KeyPress, QtCore.QEvent.FocusOut):
            return False
        text = str(self._line.text())
        if not is_relative_syntax(text):
            return False
        if kind == QtCore.QEvent.FocusOut:
            self._send(text)
            return False
        if event.key() in _ENTER_KEYS:
            self._send(text)
            return True
        return False

    def _send(self, text: str) -> None:
        QtCore.QTimer.singleShot(0, lambda: self._on_text(self._prop, text))


def relative_input(field: Widget, prop: str, on_text: Callable[[str, str], None]) -> RelativeInput:
    """Filtre du champ ``field`` (un seul par champ : celui qui existe déjà est rendu)."""
    found = field.findChild(RelativeInput)
    return found if found is not None else RelativeInput(field, prop, on_text)


class RelativeHost(Protocol):
    """Ce que :class:`RelativeSupport` demande au panneau."""

    view: Any  # MachiningForm : values(), load(), show_message(), show_relative()

    def machinings(self) -> list[DocumentObject]:
        """Usinages du panneau qui existent encore."""

    def apply_values(self, values: dict[str, Any]) -> None:
        """Valeurs écrites comme une saisie (``ValueError`` si refusées, formulaire rétabli)."""

    def reload_values(self) -> None:
        """Valeurs relues du document, formulaire, légendes et vue 3D remis à jour."""


class RelativeSupport:
    """Cotes relatives du panneau ``host`` : saisie d'une part, légendes, liens de la vue 3D."""

    def __init__(self, host: RelativeHost) -> None:
        self._host: RelativeHost = weakref.proxy(host)  # le panneau possède ce support
        self.hooks = RelativeHooks(self.read, self.refusal, self.write, self.write_size)
        self.position: PanelPosition | None = None  # saisies des positions, comme les étiquettes

    def read(self, prop: str) -> RelativeRead | None:
        """Part qui pilote ``prop`` (usinage de la première pièce), ``None`` si elle n'y est pas."""
        found = self._host.machinings()
        return api.machining_relative(found[0], prop) if found else None

    def refusal(self, prop: str) -> str:
        """Message qui refuse une part sur ``prop`` (cote qui suit une autre pièce), vide sinon."""
        found = self._host.machinings()
        if not found:
            return ""
        try:
            refuse_referenced(found[0], prop)
        except ValueError as error:
            return str(error)
        return ""

    def captions(self) -> dict[str, str]:
        """Légende « = 1/3 de la longueur » de chaque cote relative de la première pièce."""
        reads = {prop: self.read(prop) for prop in RELATIVE_PROPS}
        return {prop: caption_text(read) for prop, read in reads.items() if read is not None}

    def write(self, prop: str, plan: RelativePlan | None) -> None:
        """Expression de ``plan`` posée sur ``prop`` de chaque usinage du panneau, ou retirée si
        ``plan`` est ``None`` (un nombre a été tapé). Un refus du document s'affiche."""
        host, refused = self._host, ""
        try:
            for obj in host.machinings():
                if plan is None:
                    api.clear_machining_relative(obj, prop, transaction=False)
                else:
                    api.apply_machining_relative(obj, plan, transaction=False)
        except ValueError as error:
            refused = str(error)
        host.reload_values()
        if refused:
            host.view.show_message(refused)

    def write_size(self, expression: SizeExpression | None, prop: str) -> None:
        """Expression de la taille calculée posée sur chaque usinage du panneau (début et fin
        fixés), ou retirée de ``prop`` si ``expression`` est ``None`` ; un refus s'affiche."""
        host, refused = self._host, ""
        try:
            for obj in host.machinings():
                if expression is None:
                    api.clear_machining_size_expression(obj, prop, transaction=False)
                else:
                    api.set_machining_size_expression(obj, expression, transaction=False)
        except ValueError as error:
            refused = str(error)
        host.reload_values()
        if refused:
            host.view.show_message(refused)

    def typed(self, prop: str, text: str) -> None:
        """Texte ``text`` tapé dans le champ de ``prop`` : la part qu'il écrit est donnée à la cote
        (valeurs écrites comme une saisie, puis expression posée). Refus (diamètre, rayon, angle,
        profondeur, cote qui suit une autre pièce, part hors de 0 à 100 %) : message, champ
        rétabli."""
        host = self._host
        found = host.machinings()
        if not found or found[0].Part is None:
            return
        if self._position_typed(prop, text):
            return
        try:
            with translated_errors():
                relative = read_relative(text)
            if relative is None:
                return
            refuse_referenced(found[0], prop)
            plan = self._plan(found[0], prop, relative)
            host.apply_values(plan.values)
            self.write(prop, plan)
        except ValueError as error:  # MachiningError et refus du document
            host.reload_values()
            host.view.show_message(str(error))

    def _position_typed(self, prop: str, text: str) -> bool:
        """Vrai si ``text`` tapé dans le champ de position ``prop`` est pris par la vue 3D : même
        chemin que l'étiquette (point posé, expression, cotes fixées et refus identiques) ; le
        champ est rétabli si la saisie est refusée."""
        if self.position is None or prop not in POSITION_OFFSETS:
            return False
        if self.position.text(POSITION_OFFSETS.index(prop), text) is None:
            return False
        self._host.view.show_positions()
        return True

    def _plan(self, machining: DocumentObject, prop: str, relative: Relative) -> RelativePlan:
        """Plan de la cote ``prop`` d'après les valeurs saisies dans le formulaire."""
        with translated_errors():
            values = self._host.view.values()
            return relative_plan(values, part_size(machining.Part), prop, relative)
