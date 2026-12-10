# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche « Réparer les assemblages » (ADR 0074, maquette A choisie par jv,
liste des actions à cocher de la maquette B).

Le panneau montre la pièce modifiée (écart et côté, ses copies), la règle à choisir quand des
pièces sont retenues de part et d'autre (deux boutons radio, **aucun coché** : « OK » reste inactif
tant que le choix n'est pas fait), les actions proposées, et les conflits en rouge avec une liste
de solutions (« Laisser défait » par défaut). L'aperçu est écrit en direct dans la transaction du
panneau (pièces touchées teintes et transparentes, comme ADR 0060) ; il est refait de zéro, la
transaction abandonnée puis rouverte, quand la règle, une solution ou une case d'action change :
chaque action a sa case (maquette B, jv 2026-12-02), une action décochée n'est pas écrite et ce
qu'elle devait réparer apparaît parmi les conflits. « OK » valide l'aperçu en une seule entrée
d'annulation ; « Laisser en l'état » accepte le dessin sans rien déplacer (transaction « Accepter
le dessin ») ; « Annuler » n'écrit rien et le dessin refusé est transmis à ``on_refused`` pour ne
pas être reproposé. La solution « Modifier son dessin » ferme le panneau.

Un refus d'écriture (ensemble qui ne peut pas être relié) ou une erreur imprévue s'affiche dans le
panneau, sans exception dans la boucle d'évènements ; « OK » est alors inactif. Noms d'objets Qt
pour les vérifications : ``RepairJointsTaskPanel``, ``modifiedTitle``, ``repairPolicyTitle``,
``keepOutside``, ``keepInside``, ``actionsList``, ``conflictsTitle``, ``conflictText_<n>``,
``conflictSolution_<n>``, ``repairNotes``, ``repairError``, ``acceptDrawingButton``.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable, Sequence
from functools import partial
from typing import Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.furniture_bindings import report
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair import accept_drawing, apply_repair, plan_repair
from freecad.menuiserie.features.joint_repair_model import (
    RepairConflict,
    RepairOutcome,
    RepairPlan,
    SolutionKind,
)
from freecad.menuiserie.features.joint_repair_skip import ActionKey, action_key, toggled_skips
from freecad.menuiserie.features.joint_repair_summary import modified_lines
from freecad.menuiserie.features.joint_repair_text import (
    ACCEPT_TRANSACTION,
    REPAIR_TRANSACTION,
)
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    TransactionTaskPanel,
    Widget,
    close_transaction,
    connect,
    set_ok_enabled,
    weak_callback,
)
from freecad.menuiserie.gui.task_panels.furniture_widgets import message_label, show_message
from freecad.menuiserie.gui.task_panels.joint_repair_widgets import (
    ConflictRow,
    PolicyRadios,
    actions_list,
    bold_label,
    fill_actions,
    section_title,
)
from freecad.menuiserie.gui.task_panels.repeat_preview import shown_parts
from freecad.menuiserie.kit.resolve import LoopPolicy

__all__ = ["RepairTaskPanel", "open_panel"]

FORM_NAME: Final = "RepairJointsTaskPanel"
ICON: Final = "Menuiserie_RepairJoints.svg"
RefusedCallback = Callable[[Sequence[DocumentObject]], None]
_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réparer les assemblages")
_MODIFIED_ONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Pièce modifiée")
_MODIFIED_MANY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Pièces modifiées")
_ACTIONS: Final = QT_TRANSLATE_NOOP("Menuiserie", "Actions")
_CONFLICT_ONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Conflit")
_CONFLICT_MANY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Conflits")
_LEAVE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Laisser en l'état")
_LEAVE_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Accepte le dessin tel quel : rien n'est déplacé, les assemblages défaits restent en erreur.",
)
_CHOICE_HINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Une pièce est tenue des deux côtés : choisissez une règle pour activer « OK ».",
)
_FAILED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réparation abandonnée : {error}")


class RepairTaskPanel(TransactionTaskPanel):
    """Réparation des assemblages de ``parts`` : ``plan`` est celui du document tel qu'il est à
    l'ouverture. Dans la transaction ouverte par :func:`open_panel` ; fermeture et surveillance du
    document : :mod:`base`. ``on_refused`` reçoit les pièces modifiées quand l'utilisateur
    annule."""

    def __init__(
        self,
        doc: Document,
        parts: Sequence[DocumentObject],
        plan: RepairPlan,
        on_refused: RefusedCallback | None = None,
    ) -> None:
        super().__init__(doc, creating=True)
        self._parts = list(parts)
        self._origin = plan
        self._on_refused = on_refused
        self._policy: LoopPolicy | None = None
        self._outcome: RepairOutcome | None = None
        self._dirty = False  # l'aperçu a écrit dans la transaction
        self._blocked = True
        self._touched: list[str] = []
        self._chosen: dict[str, SolutionKind] = {}
        self._rows: list[ConflictRow] = []
        self._skipped: set[ActionKey] = set()  # actions décochées
        self._keys: list[ActionKey] = []  # clé de chaque ligne de la liste des actions
        self._needs_policy = plan.choice_required
        self._build_form(plan)
        self._preview()

    # --- Formulaire -----------------------------------------------------------------------

    def _build_form(self, plan: RepairPlan) -> None:
        self.form = QtGui.QWidget()
        self.form.setObjectName(FORM_NAME)
        self.form.setWindowIcon(QtGui.QIcon(icon_path(ICON)))
        self.form.setWindowTitle(translated(_TITLE))
        column = QtGui.QVBoxLayout(self.form)
        lines = modified_lines(plan)
        title = _MODIFIED_ONE if len(lines) <= 1 else _MODIFIED_MANY
        column.addWidget(section_title("modifiedTitle", title))
        for number, line in enumerate(lines):
            text = message_label(f"modifiedText_{number}")
            text.setText(line.text)
            column.addWidget(text)
            column.addWidget(_copies_label(number, line.copies))
        self._radios = PolicyRadios(column, self._policy_chosen)
        self._radios.set_visible(self._needs_policy)
        self._actions_title = section_title("actionsTitle", _ACTIONS)
        self._actions = actions_list(self.actions_toggled)
        column.addWidget(self._actions_title)
        column.addWidget(self._actions)
        self._conflicts_title = bold_label("conflictsTitle", "", conflict=True)
        self._conflicts_box = QtGui.QWidget()
        self._conflicts_layout = QtGui.QVBoxLayout(self._conflicts_box)
        self._conflicts_layout.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self._conflicts_title)
        column.addWidget(self._conflicts_box)
        self._notes = message_label("repairNotes", hint=True)
        self._error = message_label("repairError", error=True)
        self._hint = message_label("repairHint", hint=True)
        for label in (self._notes, self._error, self._hint):
            column.addWidget(label)
        column.addStretch(1)
        column.addWidget(self._leave_button())

    def _leave_button(self) -> Widget:
        button = QtGui.QPushButton(translated(_LEAVE))
        button.setObjectName("acceptDrawingButton")
        button.setToolTip(translated(_LEAVE_TIP))
        connect(button, "clicked()", weak_callback(self._leave_as_is))
        return button

    # --- Aperçu ---------------------------------------------------------------------------

    def _preview(self) -> None:
        """Aperçu refait de zéro : toute erreur est écrite dans le panneau et dans la vue rapport
        (rappel d'un signal Qt : rien ne doit en sortir)."""
        if self.closed:
            return
        try:
            self._rebuild()
        except Exception as error:  # pylint: disable=broad-exception-caught
            App.Console.PrintLog(traceback.format_exc())
            self._restart()
            self._outcome = None
            self._show(self._origin, translated(_FAILED, {"error": str(error)}))

    def _rebuild(self) -> None:
        """Transaction vide, plan du document d'origine, puis écriture de l'aperçu si aucune règle
        n'est à choisir."""
        self._restart()
        plan = self._origin if self._policy is None else plan_repair(self._parts, self._policy)
        self._outcome = None
        error = ""
        if not plan.choice_required:
            try:
                self._dirty = True
                self._outcome = apply_repair(
                    plan, self._choices(), transaction_open=True, skipped=self._skipped
                )
            except ValueError as refusal:  # ensemble non relié, règle encore à choisir
                error = str(refusal)
                self._restart()
        self._show(plan, error)

    def _restart(self) -> None:
        """Transaction abandonnée (l'aperçu disparaît, le document retrouve son état d'origine)
        puis rouverte, vide ; sans effet si rien n'a été écrit ou une fois le panneau fermé."""
        if self.closed or not self._dirty:
            return
        close_transaction(self._transaction, abort=True, doc=self.doc)
        self.doc.openTransaction(translated(REPAIR_TRANSACTION))
        self._transaction = task_control.booked_transaction(
            self.doc, translated(REPAIR_TRANSACTION)
        )
        self._dirty = False
        self.reapply_styles()

    def _choices(self) -> dict[str, SolutionKind]:
        """Solution choisie par conflit (``subject``), « Laisser défait » omise."""
        return {key: kind for key, kind in self._chosen.items() if kind is not SolutionKind.LEAVE}

    # --- Affichage ------------------------------------------------------------------------

    def _show(self, plan: RepairPlan, error: str) -> None:
        outcome = self._outcome
        actions = plan.actions if outcome is None else outcome.actions
        notes = plan.notes if outcome is None else outcome.notes
        self._keys = [action_key(action) for action in actions]
        applied = [key not in self._skipped for key in self._keys]
        fill_actions(self._actions, zip((action.text for action in actions), applied, strict=True))
        self._actions_title.setVisible(bool(actions))
        self._actions.setVisible(bool(actions))
        self._show_conflicts(plan.conflicts if outcome is None else outcome.conflicts)
        show_message(self._notes, "\n".join(notes))
        show_message(self._error, error)
        waiting = self._needs_policy and self._policy is None
        show_message(self._hint, translated(_CHOICE_HINT) if waiting else "")
        kept = [action.part for action, on in zip(actions, applied, strict=True) if on]
        self._touched = kept + [p.Name for p in plan.modified]
        self._blocked = outcome is None
        self._sync_display()

    def _show_conflicts(self, current: Sequence[RepairConflict]) -> None:
        """Lignes des conflits du document d'origine, puis de ceux que l'aperçu fait apparaître ;
        un conflit réglé par une solution garde sa ligne (pour revenir en arrière)."""
        known = {item.subject for item in self._origin.conflicts}
        shown = [*self._origin.conflicts, *(c for c in current if c.subject not in known)]
        while len(self._rows) < len(shown):
            self._rows.append(
                ConflictRow(self._conflicts_layout, len(self._rows), self._solution_changed)
            )
        for row, conflict in zip(self._rows, shown, strict=False):
            row.show_conflict(conflict, self._chosen.get(conflict.subject, SolutionKind.LEAVE))
        for row in self._rows[len(shown) :]:
            row.hide()
        title = _CONFLICT_ONE if len(shown) == 1 else _CONFLICT_MANY
        self._conflicts_title.setText(translated(title))
        self._conflicts_title.setVisible(bool(shown))
        self._conflicts_box.setVisible(bool(shown))

    def _sync_display(self) -> None:
        """Pièces touchées teintes, bouton « OK » selon le choix fait."""
        self.sync_styles()
        set_ok_enabled(self.form, not self._blocked)

    def tinted_objects(self) -> list[DocumentObject]:
        """Pièces touchées par la réparation, en surbrillance (transparentes et teintes)."""
        found = (self.doc.getObject(name) for name in dict.fromkeys(self._touched))
        return shown_parts([obj for obj in found if obj is not None])

    # --- Choix de l'utilisateur -----------------------------------------------------------

    def actions_toggled(self) -> None:
        """Une case de la liste des actions a changé : actions décochées relues, puis aperçu refait
        hors du signal (la liste est vidée et remplie de nouveau)."""
        if self.closed:
            return
        try:
            rows = [(key, self._checked(row, key)) for row, key in enumerate(self._keys)]
            self._skipped = toggled_skips(self._skipped, rows)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintLog(traceback.format_exc())  # aperçu refait tel quel
        QtCore.QTimer.singleShot(0, weak_callback(self._preview))

    def _checked(self, row: int, key: ActionKey) -> bool:
        """État coché de la ligne ``row`` (son état d'avant si elle n'existe plus)."""
        item = self._actions.item(row)
        return key not in self._skipped if item is None else item.checkState() == QtCore.Qt.Checked

    def _policy_chosen(self, policy: LoopPolicy) -> None:
        self._policy = policy
        self._preview()

    def _solution_changed(self) -> None:
        for row in self._rows:
            if row.conflict is not None:
                self._chosen[row.conflict.subject] = row.chosen
        editing = next(
            (r.conflict for r in self._rows if r.chosen is SolutionKind.EDIT_DRAWING), None
        )
        if editing is not None:
            self._edit_drawing(editing)
            return
        self._preview()

    def _edit_drawing(self, conflict: RepairConflict) -> None:
        """« Modifier son dessin » : la pièce fautive est sélectionnée et le panneau fermé (rien
        n'est écrit) ; la fermeture est différée hors du signal de la liste déroulante."""
        targets = [self.doc.getObject(name) for name in conflict.parts]
        found = next((obj for obj in targets if obj is not None), None)
        if found is not None:
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(found)
        QtCore.QTimer.singleShot(0, partial(_cancel, self))

    # --- Cycle de vie (FreeCAD) -----------------------------------------------------------

    def watch_document(self, edited: DocumentObject | None = None) -> None:
        """Panneau affiché : surveillance du document, puis état du bouton « OK » (le formulaire
        n'a pas de vue des tâches avant)."""
        super().watch_document(edited)
        set_ok_enabled(self.form, not self._blocked)

    # --- Fermeture ------------------------------------------------------------------------

    def accept(self) -> bool:
        """« OK » : l'aperçu devient une seule entrée d'annulation ; la règle de boucle encore à
        choisir, ou un refus, laisse le panneau ouvert."""
        if self._blocked:
            return False
        return super().accept()

    def _after_accept(self) -> None:
        """Remarques et conflits restants dans la vue rapport."""
        outcome = self._outcome
        if outcome is not None:
            report([*outcome.notes, *(conflict.text for conflict in outcome.conflicts)])

    def reject(self) -> bool:
        """« Annuler » (et « Modifier son dessin », qui ferme le panneau de la même façon) : rien
        n'est écrit ; ce dessin n'est pas reproposé. La mémoire sert aussi à « Modifier son
        dessin » : l'abandon de l'aperçu recalcule les pièces et redemanderait aussitôt la
        proposition ; le dessin modifié ensuite a une autre clé et est proposé."""
        modified = list(self._origin.modified)
        done = super().reject()
        if self._on_refused is not None:
            self._on_refused(modified)
        return done

    def _leave_as_is(self) -> None:
        """« Laisser en l'état » : transaction « Accepter le dessin » à la place de l'aperçu, les
        pièces modifiées prennent leur dessin pour référence, sans rien déplacer."""
        if self.closed:
            return
        try:
            close_transaction(self._transaction, abort=True, doc=self.doc)
            self.doc.openTransaction(translated(ACCEPT_TRANSACTION))
            self._transaction = task_control.booked_transaction(
                self.doc, translated(ACCEPT_TRANSACTION)
            )
            accept_drawing(self._parts, transaction_open=True)
            self._dirty = False
            self._outcome = None
            self._blocked = False
            self.reapply_styles()
            super().accept()
        except Exception as error:  # pylint: disable=broad-exception-caught
            App.Console.PrintLog(traceback.format_exc())
            show_message(self._error, translated(_FAILED, {"error": str(error)}))


def _copies_label(number: int, text: str) -> Widget:
    label = message_label(f"modifiedCopies_{number}", hint=True)
    label.setContentsMargins(8, 0, 0, 0)
    show_message(label, text)
    return label


def _cancel(panel: RepairTaskPanel) -> None:
    """« Annuler » du panneau ``panel`` s'il est encore affiché (``closeDialog`` seul ne solderait
    pas sa transaction)."""
    if not panel.closed and task_control.dialog_open(panel.doc):
        panel.reject()


def open_panel(parts: Sequence[DocumentObject], on_refused: RefusedCallback | None = None) -> bool:
    """Ouvre le panneau sur ``parts`` dans la transaction « Réparer les assemblages » ; faux (et
    rien d'ouvert) si un autre panneau est affiché ou si rien n'est à réparer. Une exception
    abandonne la transaction avant d'être propagée."""
    if not parts or task_control.dialog_open(parts[0].Document):
        return False
    plan = plan_repair(parts)
    if not plan.groups:
        return False
    doc = parts[0].Document
    factory = partial(RepairTaskPanel, doc, list(parts), plan, on_refused)
    doc.openTransaction(translated(REPAIR_TRANSACTION))
    base.show_panel(factory, doc=doc)
    return True
