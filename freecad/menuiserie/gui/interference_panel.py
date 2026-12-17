# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de la vérification des collisions et des contacts (ADR 0085, maquette B).

Le contenu du dock (``gui/interference_dock``) : résumé, case « Uniquement la sélection »,
progression, tableau et « Revérifier ». Il garde un rapport par document (ADR 0082) et montre
celui du document actif ; fermer un document efface son rapport. Le calcul, lecture du document
comprise, se fait par paquets dans la boucle de Qt (``gui/interference_runner``), avec une barre
de progression et un bouton « Annuler ». Tant que le tableau est visible, un recalcul du document
relance la vérification après une pause (la minuterie repart à chaque recalcul ; mesures gardées
en cache). Le clic sur une ligne sélectionne ses pièces et met en évidence le volume commun et la
face de contact (``gui/interference_highlight``).

Une action de ligne peut ouvrir une boucle d'événements imbriquée (menu, fenêtre modale) : tant
qu'elle agit (``_acting``), le tableau n'est pas reconstruit, sa mise à jour est reportée à la fin
de l'action.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable, Sequence
from typing import Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference import (
    CheckResult,
    InterferenceCheck,
    Progress,
    ReportRow,
    ResultStore,
    RowAction,
    build_rows,
    summary_text,
)
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.i18n import translate_text, translated
from freecad.menuiserie.features.interference import start_check
from freecad.menuiserie.features.interference_settings import configured_settings
from freecad.menuiserie.gui import interference_actions as actions
from freecad.menuiserie.gui.commands.base import report_refusal
from freecad.menuiserie.gui.interference_highlight import PairOverlay, merged_highlight
from freecad.menuiserie.gui.interference_runner import CheckRunner, Debounce
from freecad.menuiserie.gui.interference_table import ResultTable
from freecad.menuiserie.gui.interference_watch import DocumentWatch

__all__ = [
    "CANCEL_NAME",
    "PROGRESS_NAME",
    "RECHECK_DELAY_MS",
    "RECHECK_NAME",
    "SELECTION_NAME",
    "SUMMARY_NAME",
    "TABLE_NAME",
    "InterferencePanel",
]

TABLE_NAME: Final = "MenuiserieInterferenceTable"
SUMMARY_NAME: Final = "MenuiserieInterferenceSummary"
RECHECK_NAME: Final = "MenuiserieInterferenceRecheck"
CANCEL_NAME: Final = "MenuiserieInterferenceCancel"
PROGRESS_NAME: Final = "MenuiserieInterferenceProgress"
SELECTION_NAME: Final = "MenuiserieInterferenceSelectionOnly"
RECHECK_DELAY_MS: Final = 300  # pause sans recalcul avant la revérification automatique
_STATUS_MS: Final = 5000
_PERCENT: Final = 100
_RECHECK: Final = QT_TRANSLATE_NOOP("Menuiserie", "Revérifier")
_RECHECK_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Refait la vérification du document actif (même portée qu'avant)."
)
_CANCEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Annuler")
_CANCEL_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Arrête la vérification en cours.")
_SELECTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Uniquement la sélection")
_SELECTION_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Coché : seules les pièces sélectionnées sont vérifiées (contre tout le document). Décoché : "
    "tout le document.",
)
_NO_SELECTION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Sélectionnez des pièces pour ne vérifier que la sélection."
)
_NO_DOCUMENT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Aucun document ouvert.")
_NOT_CHECKED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ce document n'a pas été vérifié : lancez « Vérifier l'assemblage »."
)
_RUNNING: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérification en cours…")
_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La vérification a échoué (détails dans la vue Rapport)."
)
_BAD_SCOPE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérification impossible : {error}")
_ACTION_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'action a échoué : rien n'a été modifié (détails dans la vue Rapport)."
)


def _active_name() -> str | None:
    return None if App.ActiveDocument is None else str(App.ActiveDocument.Name)


class InterferencePanel(QtGui.QWidget):  # type: ignore[misc]
    """Contenu du dock : résumé, « Uniquement la sélection », progression, tableau et
    « Revérifier »."""

    def __init__(self, parent: QtGui.QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = ResultStore()
        self._scopes: dict[str, tuple[str, ...] | None] = {}  # portée de la vérification en cours
        self._rows: tuple[ReportRow, ...] = ()
        self._overlay = PairOverlay()
        self._acting = False  # une action de ligne agit : le tableau ne doit pas être refait
        self._deferred = False  # l'affichage a été demandé pendant l'action
        self._runner = CheckRunner(self, self._on_progress, self._on_done, self._on_failed)
        self._stale = Debounce(self, RECHECK_DELAY_MS, self._recheck_stale)
        self._watch = DocumentWatch(self._recomputed, self._activated, self._deleted)
        self._build()

    # --- Construction ---------------------------------------------------------------------

    def _build(self) -> None:
        self._summary = QtGui.QLabel(self)
        self._summary.setObjectName(SUMMARY_NAME)
        self._summary.setWordWrap(True)
        self._summary.setTextFormat(QtCore.Qt.PlainText)  # un libellé de pièce n'est jamais du HTML
        self._progress = QtGui.QProgressBar(self)
        self._progress.setObjectName(PROGRESS_NAME)
        self._progress.setRange(0, _PERCENT)
        self._progress.setTextVisible(True)
        self._cancel = self._button(CANCEL_NAME, _CANCEL, _CANCEL_TIP, self.cancel)
        self._recheck = self._button(RECHECK_NAME, _RECHECK, _RECHECK_TIP, self.recheck)
        self._only_selection = QtGui.QCheckBox(translated(_SELECTION), self)
        self._only_selection.setObjectName(SELECTION_NAME)
        self._only_selection.setToolTip(translated(_SELECTION_TIP))
        self._only_selection.toggled.connect(self._scope_toggled)
        self._table = ResultTable(self)
        self._table.setObjectName(TABLE_NAME)
        self._table.itemSelectionChanged.connect(self._row_changed)
        self._table.cellDoubleClicked.connect(self._center_on_row)
        top = QtGui.QHBoxLayout()
        widgets = (self._summary, self._only_selection, self._progress, self._cancel, self._recheck)
        for widget in widgets:
            top.addWidget(widget, 1 if widget is self._summary else 0)
        layout = QtGui.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(top)
        layout.addWidget(self._table)
        self._set_busy(False)
        self._summary.setText(translated(_NOT_CHECKED))

    def _button(
        self, name: str, text: str, tip: str, slot: Callable[[], None]
    ) -> QtGui.QPushButton:
        button = QtGui.QPushButton(translated(text), self)
        button.setObjectName(name)
        button.setToolTip(translated(tip))
        button.clicked.connect(lambda _checked=False: slot())
        return button

    # --- Cycle de vie ---------------------------------------------------------------------

    @property
    def only_selection(self) -> bool:
        """Vrai si la case « Uniquement la sélection » est cochée."""
        return bool(self._only_selection.isChecked())

    @property
    def attached(self) -> bool:
        """Vrai tant que l'observateur de documents est posé (tableau visible)."""
        return self._watch.installed

    @property
    def watch(self) -> DocumentWatch:
        """L'observateur de documents (retiré à la destruction du dock)."""
        return self._watch

    @property
    def table(self) -> ResultTable:
        """Le tableau des lignes."""
        return self._table

    @property
    def rows(self) -> tuple[ReportRow, ...]:
        """Lignes affichées."""
        return self._rows

    @property
    def settled(self) -> bool:
        """Vrai si rien n'est en cours ni en attente : ni calcul, ni revérification annoncée."""
        return not self._runner.running and not self._stale.pending

    @property
    def highlighted(self) -> bool:
        """Vrai si le volume commun ou la face de contact d'une ligne est dessiné dans la vue."""
        return self._overlay.shown

    def reported(self, doc_name: str) -> bool:
        """Vrai si le tableau garde un rapport pour le document ``doc_name``."""
        return self._store.get(doc_name) is not None

    @property
    def running(self) -> bool:
        """Vrai si une vérification est en cours."""
        return self._runner.running

    def attach(self) -> None:
        """Tableau visible : observateur posé ; le rapport du document actif est affiché et
        refait s'il date d'avant son dernier recalcul."""
        self._watch.install()
        for name in self._store.names():  # rien n'a été observé pendant que le tableau était fermé
            self._store.mark_stale(name)
        self._show_active()
        self._stale.request()

    def detach(self) -> None:
        """Tableau fermé : observateur retiré, calcul abandonné, mise en évidence retirée."""
        self._watch.uninstall()
        self._stale.cancel()
        self._runner.cancel()
        self._set_busy(False)
        self._overlay.clear()

    # --- Vérification ---------------------------------------------------------------------

    def check(self, doc: Document, objects: Sequence[DocumentObject] | None = None) -> None:
        """Vérifie ``doc`` : ``objects`` (non vide) contre tout le document, sinon tout le
        document. Le rapport s'affiche s'il est celui du document actif."""
        scope = tuple(str(obj.Name) for obj in objects) if objects else None
        self._set_only_selection(scope is not None)  # règle Q2 : cochée s'il y a une sélection
        self._start(doc, scope)

    def recheck(self) -> None:
        """Refait la vérification du document actif, avec la portée de la précédente."""
        doc = App.ActiveDocument
        if doc is None:
            return
        previous = self._store.get(doc.Name)
        self._start(doc, None if previous is None else previous.scope)

    def cancel(self) -> None:
        """Arrête la vérification en cours ; le rapport précédent reste affiché."""
        self._runner.cancel()
        self._set_busy(False)
        self._show_active()

    def _start(self, doc: Document, scope: tuple[str, ...] | None) -> None:
        self._overlay.clear()
        objects = None if scope is None else [o for n in scope if (o := doc.getObject(n))]
        try:
            check = start_check(
                doc, objects or None, configured_settings(), cache=self._store.cache(doc.Name)
            )
        except ValueError as error:  # refus traduit : document trop gros, objet d'un autre document
            self._summary.setText(translated(_BAD_SCOPE, {"error": str(error)}))
            return
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            self._on_failed(doc.Name)
            return
        self._scopes[doc.Name] = scope
        self._runner.start(doc.Name, check)
        self._set_busy(True)

    def _set_only_selection(self, checked: bool) -> None:
        """Coche ou décoche la case sans relancer de vérification."""
        blocked = self._only_selection.blockSignals(True)
        self._only_selection.setChecked(checked)
        self._only_selection.blockSignals(blocked)

    def _scope_toggled(self, checked: bool) -> None:
        """Case cochée ou décochée par l'utilisateur : la vérification est refaite sur la
        sélection (cochée) ou sur tout le document (décochée)."""
        doc = App.ActiveDocument
        if doc is None:
            return
        if not checked:
            self._start(doc, None)
            return
        chosen = tuple(str(obj.Name) for obj in Gui.Selection.getSelection(doc.Name))
        previous = self._store.get(doc.Name)
        scope = chosen or (None if previous is None else previous.scope)
        if scope:
            self._start(doc, scope)
            return
        self._set_only_selection(False)
        window = Gui.getMainWindow()
        if window is not None:
            window.statusBar().showMessage(translated(_NO_SELECTION), _STATUS_MS)

    def _on_progress(self, progress: Progress) -> None:
        self._progress.setValue(round(progress.fraction * _PERCENT))

    def _on_done(self, doc_name: str, check: InterferenceCheck) -> None:
        result = CheckResult(
            check.report(),
            dict(check.parts),
            self._scopes.pop(doc_name, None),
            check.settings.contact_tolerance_mm,
        )
        self._store.put(doc_name, result)
        self._set_busy(False)
        if doc_name == _active_name():
            self._show_active()

    def _on_failed(self, doc_name: str) -> None:
        self._scopes.pop(doc_name, None)
        self._set_busy(False)
        self._summary.setText(translated(_FAILED))

    def _set_busy(self, busy: bool) -> None:
        self._progress.setVisible(busy)
        self._cancel.setVisible(busy)
        self._recheck.setEnabled(not busy)
        if busy:
            self._summary.setText(translated(_RUNNING))

    # --- Documents ------------------------------------------------------------------------

    def _recomputed(self, doc_name: str) -> None:
        if self._store.mark_stale(doc_name) or doc_name == self._runner.doc_name:
            self._stale.request()

    def _recheck_stale(self) -> None:
        name = _active_name()
        if name is not None and (self._store.is_stale(name) or name == self._runner.doc_name):
            self.recheck()

    def _activated(self, _doc_name: str) -> None:
        self._show_active()
        self._stale.request()

    def _deleted(self, doc_name: str) -> None:
        """Document fermé : rapport, mesures et mise en évidence disparaissent."""
        self._overlay.clear()
        if self._runner.doc_name == doc_name:
            self._runner.cancel()
        self._store.drop(doc_name)
        self._scopes.pop(doc_name, None)
        self._show_active()

    # --- Affichage ------------------------------------------------------------------------

    def _show_active(self) -> None:
        """Affiche le rapport du document actif (et retire la mise en évidence de l'ancien).
        Reporté à la fin de l'action de ligne en cours : reconstruire le tableau détruirait les
        boutons dont la boucle imbriquée (menu, fenêtre modale) dépend encore."""
        if self._acting:
            self._deferred = True
            return
        self._overlay.clear()
        name = _active_name()
        result = None if name is None else self._store.get(name)
        if result is None:
            self._set_only_selection(False)
            self._rows = ()
            self._table.fill((), self._on_action)
            if not self._runner.running:
                self._summary.setText(translated(_NO_DOCUMENT if name is None else _NOT_CHECKED))
            return
        self._rows = build_rows(
            result.report,
            translate_text,
            result.labels,
            imprint_available=actions.imprint_available(),
        )
        self._table.fill(self._rows, self._on_action)
        self._set_only_selection(result.scope is not None)
        busy = self._runner.running and self._runner.doc_name == name
        self._set_busy(busy)
        if not busy:
            self._summary.setText(summary_text(result.report, translate_text))

    def _selected_row(self) -> ReportRow | None:
        index = self._table.currentRow()
        selected = self._table.selectedItems()
        return self._rows[index] if selected and 0 <= index < len(self._rows) else None

    def _row_changed(self) -> None:
        """Ligne choisie : ses pièces sont sélectionnées, son volume commun et sa face de contact
        mis en évidence (la mise en évidence de la ligne précédente est retirée)."""
        self._overlay.clear()
        row, doc = self._selected_row(), App.ActiveDocument
        if row is None or doc is None:
            return
        actions.select_parts(doc, row.parts)
        result = self._store.get(doc.Name)
        if result is not None:
            found = merged_highlight(result.parts, row.contacts, result.tolerance_mm)
            self._overlay.show(doc.Name, found)

    def _center_on_row(self, _row: int, _column: int) -> None:
        """Double-clic : la vue se centre sur les pièces de la ligne."""
        if self._selected_row() is not None:
            Gui.SendMsgToActiveView("ViewSelection")

    def _on_action(self, index: int, action: RowAction, button: QtGui.QWidget) -> None:
        """Lien d'action cliqué : l'action est faite, puis la vérification refaite. Une erreur est
        écrite avec sa trace dans la vue rapport et signalée par un message traduit, jamais
        relancée dans la boucle de Qt. Le tableau n'est pas reconstruit pendant l'action
        (``_acting``) : son affichage est repris à la fin."""
        doc = App.ActiveDocument
        pair = self._rows[index].pair if 0 <= index < len(self._rows) else None
        if doc is None or pair is None:
            return
        acted = False
        self._acting = True
        try:
            acted = actions.HANDLERS[action](doc, pair, button)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            report_refusal(translated(_ACTION_FAILED))
        finally:
            self._acting = False
        if self._deferred:
            self._deferred = False
            self._show_active()
        if acted:
            self._store.mark_stale(doc.Name)
            self._stale.request()
