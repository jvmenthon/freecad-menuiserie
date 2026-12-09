# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche « Percer » et « Découper » (spécification « Découpes et perçages » § 7,
ADR 0083, maquette A de jv) : un seul panneau, réglé par le mode, qui crée ou modifie des objets
« Usinage ».

Le panneau crée un usinage par pièce sélectionnée dès son ouverture (trou Ø 8 débouchant ou
lumière de 100 x 50 au centre du parement) puis le modifie à chaque saisie finie : l'aperçu est
l'objet réel, dans la transaction ouverte par la commande (création) ou par :func:`start_editing`
(double-clic sur un usinage). « OK » la valide en une seule entrée d'annulation, « Annuler »
l'abandonne et ne laisse rien. Une saisie refusée s'affiche dans le panneau, ne change rien et
grise « OK ». Toute écriture passe par l'API (``make_drilling``, ``make_cutout``,
``set_machining``). Les expressions des champs de cote sont liées à l'usinage de la première
pièce ; les autres reçoivent la valeur.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import Any, Final

import FreeCADGui as Gui

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Description,
    Drilling,
    Mode,
    default_values,
    description_of,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_view import shown_object
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.part_machining import is_drilling, read_values
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    EDIT_TITLE,
    DeletionWatcher,
    TransactionTaskPanel,
    Widget,
    set_ok_enabled,
)
from freecad.menuiserie.gui.task_panels.machining_form import MachiningForm

__all__ = [
    "CREATE_TRANSACTIONS",
    "EDIT_TRANSACTION",
    "MachiningTaskPanel",
    "show_panel",
    "start_editing",
]

CREATE_TRANSACTIONS: Final = {
    Mode.DRILL: QT_TRANSLATE_NOOP("Menuiserie", "Percer"),
    Mode.CUT: QT_TRANSLATE_NOOP("Menuiserie", "Découper"),
}
EDIT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier l'usinage")


class MachiningTaskPanel(TransactionTaskPanel):
    """Usinages d'une ou plusieurs pièces, créés ou modifiés à chaque saisie ; transaction,
    fermeture et surveillance du document : :mod:`base`."""

    def __init__(
        self,
        mode: Mode,
        parts: Sequence[DocumentObject] = (),
        machining: DocumentObject | None = None,
    ) -> None:
        document = machining.Document if machining is not None else parts[0].Document
        # Usinage modifié supprimé pendant la tâche (console, Édition > Supprimer) : fermeture.
        watcher = None if machining is None else DeletionWatcher(machining, Gui.Control.closeDialog)
        super().__init__(document, creating=machining is None, watcher=watcher)
        self.mode = mode
        self._names: list[str] = []  # usinages du panneau, relus dans le document à chaque usage
        self._applied: dict[str, Any] | None = None  # dernières valeurs écrites
        self._failed = False
        if machining is None:
            initial = default_values(mode)
            self._create(parts, initial)
        else:
            initial = read_values(machining)
            self._names = [machining.Name]
        self._applied = initial
        self.view = MachiningForm(mode, initial, self.on_values, self._bind)
        self.form: Widget = self.view.widget
        self.watch_widgets(self.form)  # formulaire détruit : plus aucune saisie n'est appliquée
        if machining is not None:
            label = quoted_value(machining.Label)
            self.form.setWindowTitle(translated(EDIT_TITLE, {"label": label}))

    # --- Objets ---------------------------------------------------------------------------

    def machinings(self) -> list[DocumentObject]:
        """Usinages du panneau qui existent encore dans le document."""
        found = (self.doc.getObject(name) for name in self._names)
        return [obj for obj in found if obj is not None]

    def _create(self, parts: Sequence[DocumentObject], values: dict[str, Any]) -> None:
        """Un usinage par pièce, aux valeurs de départ, dans la transaction de la commande ; un
        refus (``TypeError``, ``ValueError``) se propage et abandonne la transaction."""
        with translated_errors():
            description = description_of(values)
        for part in parts:
            if isinstance(description, Drilling):
                created = api.make_drilling(part, description, transaction=False)
            else:
                created = api.make_cutout(part, description, transaction=False)
            self._names.append(created.Name)

    def _bind(self, widget: Widget, prop: str) -> Any:
        """Liaison d'expression du champ ``widget`` à la propriété ``prop`` de l'usinage de la
        première pièce (rien si elle n'existe pas) ; la liaison est gardée en vie par la ligne."""
        found = self.machinings()
        if not found or prop not in found[0].PropertiesList:
            return None
        binding = Gui.ExpressionBinding(widget)
        binding.bind(found[0], prop)
        binding.setAutoApply(True)
        return binding

    def transparent_objects(self) -> list[DocumentObject]:
        """Pièces affichées en transparence (usinées si elles le sont) : on voit l'usinage."""
        return [shown_object(obj.Part) for obj in self.machinings() if obj.Part is not None]

    # --- Saisies --------------------------------------------------------------------------

    def on_values(self, values: dict[str, Any]) -> None:
        """Valeurs saisies : écrites dans les usinages (aperçu) ; un refus s'affiche et grise
        « OK »."""
        if self.closed or values == self._applied:
            return
        try:
            self._write(values)
        except (TypeError, ValueError) as error:
            self._failed = True
            self.view.show_message(str(error))
            set_ok_enabled(self.form, False)
            return
        self._failed = False
        self._applied = values
        self.view.show_message("")
        set_ok_enabled(self.form, True)
        self.sync_styles()  # une pièce usinée a pu apparaître au recalcul

    def _write(self, values: dict[str, Any]) -> None:
        """``values`` écrites dans chaque usinage du panneau, par l'API."""
        with translated_errors():
            description: Description = description_of(values)
        for obj in self.machinings():
            api.set_machining(obj, description, transaction=False)

    def accept(self) -> bool:
        """« OK » : refusé tant qu'une saisie est refusée (le bouton est grisé)."""
        if self._failed:
            return False
        return super().accept()


def show_panel(mode: Mode, parts: Sequence[DocumentObject]) -> None:
    """Ouvre le panneau dans la transaction déjà ouverte, sur les pièces ``parts`` ; une
    exception (refus de l'API) abandonne la transaction avant d'être propagée."""
    base.show_panel(partial(MachiningTaskPanel, mode, tuple(parts)))


def start_editing(machining: DocumentObject) -> bool:
    """Double-clic sur un usinage : son panneau, dans la transaction « Modifier l'usinage » ;
    faux si un autre panneau est ouvert ou si l'usinage n'a plus de pièce."""
    if machining.Part is None:
        return False
    mode = Mode.DRILL if is_drilling(machining) else Mode.CUT
    return base.start_editing(
        machining.Document,
        EDIT_TRANSACTION,
        partial(MachiningTaskPanel, mode, (), machining),
        machining,
    )
