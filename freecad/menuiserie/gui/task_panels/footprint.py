# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche « Empreinte » (spécification « Découpes et perçages » § 5 bis et § 7, ADR 0083,
lot U-i, maquette F de jv) : l'empreinte d'une ou de plusieurs pièces traversantes dans la pièce à
découper, en trois étapes numérotées (pièce à découper, pièces traversantes, réglages).

Avec deux pièces sélectionnées ou plus, la première est la pièce à découper, les autres les pièces
traversantes : l'usinage est créé dès l'ouverture. Avec une seule, le panneau attend un clic sur la
pièce traversante dans la vue 3D (Ctrl + clic : en ajouter d'autres) et l'usinage est créé au
premier clic ; « OK » reste grisé tant qu'il n'y en a aucune. L'aperçu est l'objet réel, dans la
transaction ouverte par la commande (création) ou par :func:`start_editing` (double-clic) : « OK »
la valide en une seule entrée d'annulation, « Annuler » l'abandonne. Une saisie refusée s'affiche
dans le panneau et ne change rien. Toute écriture passe par l'API (``make_footprint``,
``set_footprint``).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import Final

from freecad.menuiserie import api
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import DEFAULT_GAP_MM
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_view import shown_object
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machining_titles import FOOTPRINT_TITLE, MODIFY_TITLE
from freecad.menuiserie.features.part_machining import is_footprint
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    EDIT_TITLE,
    DeletionWatcher,
    TransactionTaskPanel,
    Widget,
    set_ok_enabled,
)
from freecad.menuiserie.gui.task_panels.footprint_form import FootprintForm
from freecad.menuiserie.gui.task_panels.footprint_pick import ThroughPicked, ThroughPicker
from freecad.menuiserie.gui.wait_cursor import wait_cursor

__all__ = ["CREATE_TRANSACTION", "FootprintTaskPanel", "show_panel", "start_editing"]

CREATE_TRANSACTION: Final = FOOTPRINT_TITLE
_NOT_PICKED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Ce n'est pas une pièce de bois : cliquez la pièce traversante (un ensemble ne convient pas).",
)
_NO_THROUGH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Désignez au moins une pièce traversante dans la vue 3D."
)


class FootprintTaskPanel(TransactionTaskPanel):
    """Empreinte d'une pièce, créée dès qu'elle a une pièce traversante puis modifiée à chaque
    saisie ; transaction, fermeture et surveillance du document : :mod:`base`."""

    def __init__(
        self,
        parts: Sequence[DocumentObject] = (),
        machining: DocumentObject | None = None,
    ) -> None:
        document = machining.Document if machining is not None else parts[0].Document
        watcher = (
            None
            if machining is None
            else DeletionWatcher(machining, partial(task_control.close_dialog, machining.Document))
        )
        super().__init__(document, creating=machining is None, watcher=watcher)
        self._name: str | None = None  # usinage du panneau, relu dans le document à chaque usage
        self._failed = False
        self._picker: ThroughPicker | None = None
        self._gap, self._depth = DEFAULT_GAP_MM, 0.0
        if machining is None:
            self._host = parts[0]
            if len(parts) > 1:
                self._create(parts[1:])
        else:
            self._host = machining.Part
            self._name = machining.Name
            self._gap = float(machining.FootprintGap.Value)
            self._depth = float(machining.Depth.Value)
        self.view = FootprintForm(
            str(self._host.Label), self._gap, self._depth, self.on_values, self.remove_through
        )
        self.form: Widget = self.view.widget
        self._show_through()
        self.watch_widgets(self.form)  # formulaire détruit : plus aucune saisie n'est appliquée
        if machining is not None:
            label = quoted_value(machining.Label)
            self.form.setWindowTitle(translated(EDIT_TITLE, {"label": label}))

    # --- Objets ---------------------------------------------------------------------------

    def machining(self) -> DocumentObject | None:
        """Usinage du panneau s'il existe encore dans le document."""
        return None if self._name is None else self.doc.getObject(self._name)

    @wait_cursor()
    def _create(self, through: Sequence[DocumentObject]) -> None:
        """Usinage créé pour ``through`` aux réglages du panneau, dans la transaction de la
        commande ; un refus (``TypeError``, ``ValueError``) se propage."""
        created = api.make_footprint(self._host, through, self._gap, self._depth, transaction=False)
        self._name = created.Name

    def _through(self) -> list[DocumentObject]:
        obj = self.machining()
        return [] if obj is None else api.through_parts(obj)

    def transparent_objects(self) -> list[DocumentObject]:
        """Pièce à découper affichée en transparence (usinée si elle l'est) : on voit l'empreinte
        et la pièce traversante."""
        return [shown_object(self._host)]

    # --- Pièces traversantes ----------------------------------------------------------------

    def set_through(self, blanks: list[DocumentObject]) -> None:
        """Pièces traversantes remplacées par ``blanks`` (usinage créé au besoin) ; un refus
        (pièce découpée elle-même, boucle, nombre) s'affiche et ne change rien."""
        if self.closed:
            return
        try:
            obj = self.machining()
            if obj is None:
                self._create(blanks)
            else:
                api.set_footprint(obj, through_parts=blanks, transaction=False)
        except (TypeError, ValueError) as error:
            self.view.show_message(str(error))
            return
        self._failed = False
        self._after_change()

    def remove_through(self, rank: int) -> None:
        """Pastille ``rank`` : la pièce traversante est retirée."""
        blanks = self._through()
        if 0 <= rank < len(blanks):
            self.set_through(blanks[:rank] + blanks[rank + 1 :])

    def _picked(self, picked: ThroughPicked) -> None:
        """Clic sur une pièce : l'unique pièce traversante, ou une de plus avec Ctrl."""
        blank, extend = picked
        current = self._through()
        if extend:
            if blank not in current:
                self.set_through([*current, blank])
        else:
            self.set_through([blank])

    def _not_picked(self) -> None:
        """Clic sur autre chose qu'une pièce de bois : la désignation continue."""
        if not self.closed:
            self.view.show_message(translated(_NOT_PICKED))

    def _after_change(self) -> None:
        """Chaque pastille et « OK » remis à jour, message effacé."""
        self.view.show_message("")
        self._show_through()
        self.sync_styles()  # une pièce usinée a pu apparaître au recalcul

    def _show_through(self) -> None:
        self.view.show_through([str(blank.Label) for blank in self._through()])
        set_ok_enabled(self.form, self.machining() is not None and not self._failed)

    # --- Saisies --------------------------------------------------------------------------

    def on_values(self) -> None:
        """Jeu ou profondeur saisis : écrits dans l'usinage (aperçu) ; un refus s'affiche et grise
        « OK »."""
        if self.closed:
            return
        gap, depth = self.view.read()
        if (gap, depth) == (self._gap, self._depth):
            return
        obj = self.machining()
        try:
            if obj is not None:
                api.set_footprint(obj, gap=gap, depth=depth, transaction=False)
        except (TypeError, ValueError) as error:
            self._failed = True
            self.view.show_message(str(error))
            set_ok_enabled(self.form, False)
            return
        self._gap, self._depth = gap, depth
        self._failed = False
        self.view.show_message("")
        set_ok_enabled(self.form, obj is not None)
        self.sync_styles()

    # --- Affichage et fermeture ---------------------------------------------------------------

    def watch_document(self, edited: DocumentObject | None = None) -> None:
        """Panneau affiché : « OK » grisé sans pièce traversante, désignation dans la vue 3D."""
        super().watch_document(edited)
        set_ok_enabled(self.form, self.machining() is not None)
        self._picker = ThroughPicker(self.doc, self._picked, self._not_picked)
        self._picker.start()

    def _release_display(self) -> None:
        """Fermeture : plus d'observateur de sélection."""
        if self._picker is not None:
            self._picker.stop()
        self._picker = None

    def accept(self) -> bool:
        """« OK » : refusé sans pièce traversante ou tant qu'une saisie est refusée."""
        if self.machining() is None:
            self.view.show_message(translated(_NO_THROUGH))
            return False
        if self._failed:
            return False
        return super().accept()


def show_panel(parts: Sequence[DocumentObject]) -> None:
    """Ouvre le panneau dans la transaction déjà ouverte : ``parts[0]`` est la pièce à découper,
    les autres sont les pièces traversantes ; une exception (refus de l'API) abandonne la
    transaction avant d'être propagée."""
    base.show_panel(partial(FootprintTaskPanel, tuple(parts)))


def start_editing(machining: DocumentObject, edited: DocumentObject | None = None) -> bool:
    """Double-clic sur une empreinte : son panneau, dans la transaction « Modifier l'usinage » ;
    faux si un autre panneau est ouvert, si l'usinage n'est pas une empreinte ou n'a plus de
    pièce. ``edited`` : objet en mode
    édition si ce n'est pas ``machining`` (sa copie par une répétition)."""
    if machining.Part is None or not is_footprint(machining):
        return False
    return base.start_editing(
        machining.Document,
        MODIFY_TITLE,
        partial(FootprintTaskPanel, (), machining),
        edited or machining,
    )
