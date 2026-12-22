# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche « Répéter » et « Modifier la répétition » (ADR 0043, 0045 et 0047).

Un mode de saisie, trois lignes X, Y, Z (:mod:`.repeat_rows`, butées : :mod:`.repeat_stops`) et
des options. Chaque saisie recalcule l'aperçu dans la transaction du panneau (copies
transparentes, originaux teints) ; un refus s'affiche en rouge (« OK » grisé), un chevauchement
n'est qu'un avertissement. Champs : norme « Entrées utilisateur » (``CONTRIBUTING.md``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import partial
from operator import attrgetter
from typing import Final

from PySide import QtGui

from freecad.menuiserie import api, icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.repeat import (
    NO_AXIS,
    RepeatAxis,
    RepeatError,
    RepeatParams,
    SpacingMode,
    axis_index,
    opening_line,
    parallel_axis,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.furniture import furniture_of
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.interface_settings import copy_distance
from freecad.menuiserie.features.repeat import repeat_of, sources_of, stored_lines
from freecad.menuiserie.features.repeat_copies import resolve_for, source_extent, source_extents
from freecad.menuiserie.features.repeat_coplanar import axis_indices
from freecad.menuiserie.features.repeat_joints import hand_joints_warning, not_copied_warning
from freecad.menuiserie.features.repeat_machinings_check import ineffective_warning
from freecad.menuiserie.features.repeat_stop import Stop, Stops, bounded_params, stored_stops
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import base
from freecad.menuiserie.gui.task_panels.base import (
    DeletionWatcher,
    TransactionTaskPanel,
    UpdateGuard,
    Widget,
    close_transaction,
    connect,
    set_ok_enabled,
)
from freecad.menuiserie.gui.task_panels.furniture_widgets import message_label, show_message
from freecad.menuiserie.gui.task_panels.repeat_coplanar import CoplanarCues
from freecad.menuiserie.gui.task_panels.repeat_field_snap import FieldSnap, with_field
from freecad.menuiserie.gui.task_panels.repeat_messages import overlap_text, summary_text
from freecad.menuiserie.gui.task_panels.repeat_preview import copy_parts, shown_parts
from freecad.menuiserie.gui.task_panels.repeat_rows import (
    COLUMN_CAPTIONS,
    AxisRow,
    show_resolved,
    uses,
)
from freecad.menuiserie.gui.task_panels.repeat_stops import StopControls, collision_text
from freecad.menuiserie.gui.task_panels.repeat_texts import (
    COPY_JOINTS,
    COPY_JOINTS_TIP,
    COPY_MACHININGS,
    COPY_MACHININGS_TIP,
    DEDUCT,
    DEDUCT_TIP,
    FOLLOW,
    FOLLOW_DISABLED_TIP,
    FOLLOW_TIP,
    GAP,
    GAP_TIP,
    SPACING,
    SPACING_TIP,
    SPACINGS,
    UNEXPECTED,
    checkbox,
)
from freecad.menuiserie.gui.view_providers.repeat import ensure_view_provider
from freecad.menuiserie.gui.wait_cursor import wait_cursor

__all__ = ["RepeatTaskPanel", "open_panel", "start_editing"]

FORM_NAME: Final = "RepeatTaskPanel"
ICON: Final = "Menuiserie_Repeat.svg"
CREATE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Répéter")
EDIT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier la répétition")
_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Répéter « {label} »")
_PIECES: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} pièces")
_WARNING_STYLE: Final = "color: #b35c00;"
_AXES: Final = (RepeatAxis.X, RepeatAxis.Y, RepeatAxis.Z)


class RepeatTaskPanel(TransactionTaskPanel):
    """Réglage d'une répétition et aperçu en direct, dans la transaction ouverte par la commande
    (création : ``repeat`` est ``None``, ``sources`` les pièces à répéter) ou par
    :func:`start_editing` (modification de ``repeat``, panneau prérempli) ; transaction,
    fermeture et surveillance du document : :mod:`base`."""

    def __init__(
        self,
        doc: Document,
        sources: Sequence[DocumentObject],
        repeat: DocumentObject | None = None,
    ) -> None:
        watcher = (
            None
            if repeat is None
            else DeletionWatcher(repeat, partial(task_control.close_dialog, doc))
        )
        super().__init__(doc, creating=repeat is None, watcher=watcher)
        self._guard = UpdateGuard()
        self._repeat_name: str | None = None if repeat is None else repeat.Name
        self._sources = list(sources)
        self._refused = self._overlapping = False  # saisie refusée, copies qui se chevauchent
        self._steps_edited: set[RepeatAxis] = set()  # pas saisis : ils ne suivent plus la cote
        self._coplanar = CoplanarCues()  # faces des copies au ras d'une voisine (ADR 0058)
        self._opening_axis = RepeatAxis.X  # axe de la copie proposée à la création
        self.form = QtGui.QWidget()
        self.form.setObjectName(FORM_NAME)
        self.form.setWindowIcon(QtGui.QIcon(icon_path(ICON)))
        label = self._sources_label() if repeat is None else quoted_value(repeat.Label)
        self.form.setWindowTitle(base.panel_title(label, repeat is None, _TITLE))
        self._rows = {axis: AxisRow(axis) for axis in _AXES}
        self._stops = StopControls(doc.Name, self._rows, self._update, self._sources_now)
        self._captions: dict[str, Widget] = {}
        self._build()
        self._stops.settle_with(self._deduct, partial(attrgetter("_refused", "_overlapping"), self))
        self._stops.ignore_with(self._own_copy)
        self._snap = FieldSnap(
            field for row in self._rows.values() for field in (row.step, row.span)
        )  # aimant des flèches du pas et de la longueur (ADR 0058)
        self._fill(repeat)
        for row in self._rows.values():
            for field in (row.step, row.span):
                self._snap.note(field, float(field.property("rawValue")))
        self._connect()
        if repeat is not None:  # modification : faces déjà au ras montrées dès l'ouverture
            axes = axis_indices(line.axis for line in stored_lines(repeat))
            self._coplanar.show(repeat, self._sources_now(), axes)
        else:  # création : copie parallèle proposée tant qu'aucune butée n'est choisie
            self._update()
            if not self.closed:
                self._stops.pick_auto(self._opening_axis)  # le premier clic donne la butée

    # --- Construction ---------------------------------------------------------------------

    def _sources_label(self) -> str:
        if len(self._sources) == 1:
            return quoted_value(self._sources[0].Label)
        return translated(_PIECES, {"count": str(len(self._sources))})

    def _build(self) -> None:
        layout = QtGui.QFormLayout(self.form)
        self._spacing = QtGui.QComboBox()
        self._spacing.setObjectName("spacing")
        self._spacing.setToolTip(translated(SPACING_TIP))
        for spacing, text in SPACINGS.items():
            self._spacing.addItem(translated(text), spacing.value)
        caption = QtGui.QLabel(translated(SPACING))
        caption.setToolTip(self._spacing.toolTip())
        layout.addRow(caption, self._spacing)
        layout.addRow(self._build_grid())
        self._copy_joints = checkbox("copyJoints", COPY_JOINTS, COPY_JOINTS_TIP, True)
        layout.addRow(self._copy_joints)
        self._copy_machinings = checkbox(
            "copyMachinings", COPY_MACHININGS, COPY_MACHININGS_TIP, True
        )
        layout.addRow(self._copy_machinings)
        self._follow = checkbox("followResize", FOLLOW, FOLLOW_TIP, False)
        layout.addRow(self._follow)
        self._deduct = checkbox("deductThickness", DEDUCT, DEDUCT_TIP, True)
        layout.addRow(self._deduct)
        self._gap = checkbox("endGap", GAP, GAP_TIP, False)
        layout.addRow(self._gap)
        self._summary = message_label("summaryLabel", hint=True)
        self._warning = message_label("warningLabel", hint=True)
        self._warning.setStyleSheet(_WARNING_STYLE)
        self._error = message_label("errorLabel", error=True)
        for label in (self._summary, self._warning, self._error):
            layout.addRow(label)
            label.setVisible(False)
        self.watch_widgets(self._summary, self._warning, self._error)

    def _build_grid(self) -> Widget:
        """Tableau des axes : une légende par colonne de saisie, puis une ligne par axe."""
        grid = QtGui.QWidget()
        table = QtGui.QGridLayout(grid)
        table.setContentsMargins(0, 0, 0, 0)
        for column, (name, text) in enumerate(COLUMN_CAPTIONS, start=1):
            caption = QtGui.QLabel(translated(text))
            table.addWidget(caption, 0, column)
            self._captions[name] = caption
        for line, row in enumerate(self._rows.values(), start=1):
            for column, widget in enumerate(row.widgets()):
                table.addWidget(widget, line, column)
        return grid

    def _fill(self, repeat: DocumentObject | None) -> None:
        """Champs aux valeurs de la répétition modifiée, ou aux valeurs par défaut."""
        enabled = any(furniture_of(source) is not None for source in self._sources_now())
        self._follow.setEnabled(enabled)
        self._follow.setToolTip(translated(FOLLOW_TIP if enabled else FOLLOW_DISABLED_TIP))
        with self._guard:
            if repeat is None:
                self._defaults()
            else:
                self._load(repeat)
            self._show_rows()

    def _defaults(self) -> None:
        """« Nombre sur une longueur » et une copie parallèle à l'original, à la distance réglée
        (800 mm par défaut), sur l'axe de l'épaisseur des pièces (jv, 2026-12-04) ; les autres
        axes inactifs, au pas de la cote des pièces."""
        self._spacing.setCurrentIndex(self._spacing.findData(SpacingMode.COUNT_ON_SPAN.value))
        sizes = {axis: self._default_step(axis) for axis in _AXES}  # cotes des pièces par axe
        for axis, row in self._rows.items():
            row.load(None, sizes[axis])
        axis = self._opening_axis = parallel_axis(sizes)
        line = opening_line(axis, sizes[axis], copy_distance())
        self._rows[axis].load(line, sizes[axis])

    def _load(self, repeat: DocumentObject) -> None:
        self._spacing.setCurrentIndex(self._spacing.findData(str(repeat.Spacing)))
        lines = {line.axis: line for line in stored_lines(repeat)}
        for axis, row in self._rows.items():
            row.load(lines.get(axis), self._default_step(axis))
        self._steps_edited = set(lines)
        self._copy_joints.setChecked(bool(repeat.CopyJoints))
        self._copy_machinings.setChecked(bool(getattr(repeat, "CopyMachinings", False)))
        self._deduct.setChecked(bool(getattr(repeat, "DeductThickness", True)))
        self._gap.setChecked(bool(getattr(repeat, "EndGap", False)))
        self._stops.stops = stored_stops(repeat)
        self._follow.setChecked(bool(repeat.FollowResize) and self._follow.isEnabled())

    def _connect(self) -> None:
        connect(self._spacing, "currentIndexChanged(int)", self._update)
        for axis, row in self._rows.items():
            connect(row.active, "toggled(bool)", partial(self._axis_toggled, axis))
            connect(row.count, "valueChanged(int)", self._update)
            connect(row.step, "valueChanged(double)", partial(self._field_changed, axis, "step"))
            connect(row.span, "valueChanged(double)", partial(self._field_changed, axis, "span"))
            connect(row.reverse, "toggled(bool)", self._update)
            connect(row.stop, "clicked()", partial(self._stops.pick, axis))
            connect(row.stop_clear, "clicked()", partial(self._stops.clear, axis))
        for box in (
            self._copy_joints,
            self._copy_machinings,
            self._follow,
            self._deduct,
            self._gap,
        ):
            connect(box, "toggled(bool)", self._update)

    # --- Lecture des saisies --------------------------------------------------------------

    def _sources_now(self) -> list[DocumentObject]:
        """Pièces répétées : celles de la commande, ou celles de la répétition modifiée."""
        repeat = self._repeat()
        return sources_of(repeat) if repeat is not None else self._sources

    def _repeat(self) -> DocumentObject | None:
        """Répétition du panneau (créée par l'aperçu, ou modifiée), ``None`` avant la première."""
        name = self._repeat_name
        return self.doc.getObject(name) if name is not None else None

    def _own_copy(self, stop: Stop) -> bool:
        """Vrai si la butée cliquée est une copie de la répétition du panneau (aperçu)."""
        repeat = self._repeat()
        return repeat is not None and repeat_of(stop.obj) == repeat

    def _spacing_mode(self) -> SpacingMode:
        return SpacingMode(str(self._spacing.itemData(self._spacing.currentIndex())))

    def params(self) -> RepeatParams:
        """Paramètres saisis ; ``ValueError`` traduite si le noyau les refuse (aucun axe actif,
        total de copies au-delà du maximum, pas nul…)."""
        lines = tuple(row.line() for row in self._rows.values() if row.checked())
        with translated_errors():
            if not lines:
                raise RepeatError(NO_AXIS, {})
            return RepeatParams(
                spacing=self._spacing_mode(),
                grid=lines,
                copy_joints=self._copy_joints.isChecked(),
                copy_machinings=self._copy_machinings.isChecked(),
                follow_resize=self._follow.isChecked() and self._follow.isEnabled(),
                deduct_thickness=self._deduct.isChecked(),
                end_gap=self._gap.isChecked(),
            )

    def _default_step(self, axis: RepeatAxis) -> float:
        """Cote des pièces sur ``axis`` : pas qui joint les copies sans les chevaucher."""
        try:
            return round(source_extent(self._sources_now(), axis), 6) or 100.0
        except ValueError:
            return 100.0

    # --- Aperçu ---------------------------------------------------------------------------

    def _show_rows(self) -> None:
        """Seuls les champs que le mode de saisie utilise sont visibles."""
        spacing = self._spacing_mode()
        used = uses(spacing)
        for name, caption in self._captions.items():
            caption.setVisible(name in used)
        for axis, row in self._rows.items():
            row.show_for(spacing)
            self._stops.show(axis)
        for box in (self._deduct, self._gap):
            box.setVisible(spacing is not SpacingMode.COUNT_AND_STEP)
        self._deduct.setEnabled(not self._gap.isChecked())  # sans effet avec l'intervalle

    def _field_changed(self, axis: RepeatAxis, kind: str, *_value: object) -> None:
        """Pas ou longueur (``kind``) de ``axis`` changé : par les flèches, la valeur est aimantée
        à moins de 1 mm d'une valeur qui met une copie au ras d'une voisine ; saisie au clavier,
        elle est gardée telle quelle (jv, 2026-11-16)."""
        field = getattr(self._rows[axis], kind)
        value = float(field.property("rawValue"))
        if self._guard.active:
            self._snap.note(field, value)
            return
        target = self._snap.target(field, value, partial(self._field_snapped, axis, kind))
        if target != value:
            blocked = field.blockSignals(True)  # sans quoi la valeur brute serait oubliée
            field.setProperty("rawValue", target)
            field.blockSignals(blocked)
        if kind == "step":
            self._step_changed(axis)
        else:
            self._update()

    def _field_snapped(self, axis: RepeatAxis, kind: str, raw: float) -> float | None:
        """Valeur aimantée de ``raw`` ; l'aimant n'est construit que pour un pas (pas pour une
        saisie), et ses erreurs restent dans :meth:`FieldSnap.target`. En création, aucun aimant
        avant la première copie."""
        return self._field_magnet(axis, kind)(raw)

    def _field_magnet(self, axis: RepeatAxis, kind: str) -> Callable[[float], float | None]:
        """Aimant du champ ``kind`` (``step`` ou ``span``) de ``axis`` (:meth:`_field_changed`)."""
        index = axis_index(axis)
        sources = self._sources_now()

        def offsets(value: float) -> list[float]:
            changed = with_field(self.params(), axis, kind, value)
            stops = self._stops.active(changed)
            grid = resolve_for(sources, bounded_params(sources, changed, stops, self._repeat()))
            return [grid.offset(cell).component(index) for cell in grid.cells()]

        return self._coplanar.snap(self._repeat(), sources, index, offsets)

    def _step_changed(self, axis: RepeatAxis, *_value: object) -> None:
        if not self._guard.active:
            self._steps_edited.add(axis)
        self._update()

    def _axis_toggled(self, axis: RepeatAxis, checked: bool) -> None:
        """Axe activé : tant que son pas n'a pas été saisi, il suit la cote des pièces sur cet axe
        (aucun chevauchement par défaut)."""
        if self._guard.active:
            return
        if checked and axis not in self._steps_edited:
            with self._guard:
                self._rows[axis].step.setProperty("rawValue", self._default_step(axis))
        self._update()

    def _update(self, *_changed: object) -> None:
        """Aperçu recalculé pour la saisie : copies créées ou ajustées par l'api, résumé et
        avertissement de chevauchement, ou refus en rouge (aperçu inchangé, « OK » grisé)."""
        if self._guard.active or self.closed:
            return
        self._show_rows()
        summary, warning, error = "", "", ""
        self._overlapping = False
        try:
            params = self.params()
            sources = self._sources_now()
            stops = self._stops.active(params)
            params = bounded_params(sources, params, stops, self._repeat())
            grid = resolve_for(sources, params)
            with wait_cursor():
                self._apply(sources, params, stops)
            if self.closed:  # FreeCAD a fermé le panneau pendant l'aperçu : plus aucun widget
                return
            self._coplanar.show(self._repeat(), sources, axis_indices(a.axis for a in grid.axes))
            with self._guard:
                show_resolved(self._rows, self._stops.stops, params, grid)
            summary = summary_text(grid)
            warning = overlap_text(grid, source_extents(sources, [a.axis for a in grid.axes]))
            self._overlapping = bool(warning)
            warning = "\n".join(
                filter(None, (warning, collision_text(params, stops), self._copy_warnings()))
            )
        except (TypeError, ValueError, KeyError) as refusal:
            error = str(refusal.args[0] if isinstance(refusal, KeyError) else refusal)
        except Exception as failure:  # OCC, objet en erreur : aperçu abandonné, rien ne reste
            self._coplanar.clear()
            if self.closed:  # transaction déjà soldée par la fermeture : ne pas en rouvrir une
                return
            self._restart()
            error = translated(UNEXPECTED, {"reason": str(failure) or type(failure).__name__})
        if self.closed:  # fermé pendant la mise à jour : plus rien à afficher
            return
        self._refused = bool(error)
        self.sync_styles()
        show_message(self._summary, summary)
        show_message(self._warning, warning)
        show_message(self._error, error)
        self._refresh_ok()

    def transparent_objects(self) -> list[DocumentObject]:
        """Copies en transparence (jv, 2026-11-11)."""
        return copy_parts(self._repeat())

    def tinted_objects(self) -> list[DocumentObject]:
        """Pièces d'origine en transparence, d'une autre couleur que les copies."""
        return shown_parts(self._sources_now())

    def _release_display(self) -> None:
        """Fermeture : l'observateur de sélection et les faces coplanaires ne sont jamais laissés
        en place."""
        self._stops.close()
        self._coplanar.close()
        self._snap.close()

    def _copy_warnings(self) -> str:
        """Avertissements des assemblages : non recopiés (impossibles), et posés à la main sur une
        copie devenus impossibles ; usinages recopiés sans effet (vide sinon)."""
        repeat = self._repeat()
        if repeat is None:
            return ""
        texts = (
            not_copied_warning(repeat),
            hand_joints_warning(repeat),
            ineffective_warning(repeat),
        )
        return "\n".join(filter(None, texts))

    def _apply(self, sources: Sequence[DocumentObject], params: RepeatParams, stops: Stops) -> None:
        """Copies de l'aperçu : répétition créée à la première saisie acceptée, ajustée ensuite
        (copies ajoutées ou retirées, pas et expressions réécrits) ; dans la transaction du
        panneau, un seul recalcul."""
        repeat = self._repeat()
        if repeat is None:
            repeat = api.make_repeat(sources, params, transaction=False, stops=stops)
            self._repeat_name = repeat.Name
        else:
            api.edit_repeat(repeat, params, transaction=False, stops=stops)
        ensure_view_provider(repeat)

    def _restart(self) -> None:
        """Transaction abandonnée (aperçu et répétition créée disparaissent, la répétition
        modifiée retrouve son réglage) puis rouverte, vide ; rien une fois le panneau fermé."""
        if self.closed:
            return
        close_transaction(self._transaction, abort=True, doc=self.doc)
        title = CREATE_TRANSACTION if self.creating else EDIT_TRANSACTION
        self._transaction = task_control.open_transaction(self.doc, translated(title))
        if self.creating:
            self._repeat_name = None
        self.reapply_styles()

    def _refresh_ok(self) -> None:
        """« OK » grisé tant que la saisie est refusée ou qu'aucune copie n'existe (sans effet
        panneau fermé ou pas affiché)."""
        if not self.closed:
            set_ok_enabled(self.form, not self._refused and self._repeat() is not None)

    # --- Cycle de vie (FreeCAD) -----------------------------------------------------------

    def watch_document(self, edited: DocumentObject | None = None) -> None:
        """Panneau affiché : surveillance du document, puis état du bouton « OK »."""
        super().watch_document(edited)
        self._refresh_ok()

    def accept(self) -> bool:
        """« OK » : la transaction devient une seule entrée d'annulation ; sans répétition ou
        avec une saisie refusée, le panneau reste ouvert."""
        if self._refused or self._repeat() is None:
            return False
        return super().accept()


def open_panel(sources: Sequence[DocumentObject]) -> None:
    """Ouvre le panneau de création, dans la transaction déjà ouverte par la commande ; une
    exception l'abandonne."""
    doc = sources[0].Document
    base.show_panel(partial(RepeatTaskPanel, doc, list(sources)))


def start_editing(repeat: DocumentObject, edited: DocumentObject | None = None) -> bool:
    """Ouvre le panneau prérempli de ``repeat`` dans la transaction « Modifier la répétition » ;
    ``edited`` : objet en mode édition si ce n'est pas la répétition (une de ses copies). Faux si
    un autre panneau de tâche est déjà ouvert."""
    return base.start_editing(
        repeat.Document,
        EDIT_TRANSACTION,
        partial(RepeatTaskPanel, repeat.Document, sources_of(repeat), repeat),
        edited or repeat,
    )
