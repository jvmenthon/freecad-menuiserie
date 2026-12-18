# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formulaire du panneau « Percer » et « Découper » (spécification § 7, maquette A de jv) : le
type, les vignettes de forme, les cotes, la position sur la face, la profondeur, la série et le
rappel du bouton ⌖.

Le formulaire ne touche jamais le document : il lit et écrit le dictionnaire à plat des propriétés
de l'usinage (``core/machining``, module ``_form_values``) et prévient le panneau
(``on_change``) à chaque saisie finie. Noms d'objets Qt pour les vérifications
d'interface : ``family``, ``shape_<forme>``, ``system32``, ``messageLabel``, plus ceux de
:mod:`.machining_fields` et :mod:`.machining_position`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Final

from PySide import QtCore, QtGui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    FAMILY_CHOICES,
    SHAPE_CHOICES,
    SKETCH_FAMILY,
    Field,
    Mode,
    SketchDatum,
    Slot,
    dimension_fields,
    normalized,
    series_fields,
    shape_family,
    system32_values,
    uses_depth,
    uses_position,
    with_family,
    with_shape,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machining_titles import CUT_TITLE, DRILL_TITLE
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback
from freecad.menuiserie.gui.task_panels.error_label import error_label
from freecad.menuiserie.gui.task_panels.machining_fields import (
    Binder,
    Callback,
    FieldRows,
    Hooks,
    axis_words,
)
from freecad.menuiserie.gui.task_panels.machining_position import DepthBox, PositionBox
from freecad.menuiserie.gui.task_panels.machining_reference import ReferenceView
from freecad.menuiserie.gui.task_panels.machining_sketch import SketchBox, SketchHooks
from freecad.menuiserie.gui.task_panels.machining_thumbs import ICON_SIZE, SKETCH, shape_icon
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["FORM_NAME", "TITLES", "MachiningForm"]

FORM_NAME: Final = "MachiningTaskPanel"
TITLES: Final = {Mode.DRILL: DRILL_TITLE, Mode.CUT: CUT_TITLE}
ICONS: Final = {Mode.DRILL: "Menuiserie_Drill.svg", Mode.CUT: "Menuiserie_Cutout.svg"}
_TYPE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Type")
_SHAPE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Forme")
_DIMENSIONS: Final = QT_TRANSLATE_NOOP("Menuiserie", "Cotes")
_SERIES: Final = QT_TRANSLATE_NOOP("Menuiserie", "Série")
_SYSTEM32: Final = QT_TRANSLATE_NOOP("Menuiserie", "Système 32")
_SYSTEM32_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Ligne de trous Ø 5 borgnes de 12 mm au pas de 32 mm, le premier à 37 mm du chant. "
    "Cliquer à nouveau rend les valeurs d'avant.",
)
_SKETCH_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Découpe le contour fermé d'une esquisse Sketcher posée sur la face."
)
_LEGEND: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "⌖ : cliquez une face, une pièce ou un ensemble dans la vue 3D pour vous y référer "
    "(Alt + clic : l'ensemble de la pièce) ; ✕ détache.",
)
_COLUMNS: Final = 4  # vignettes par ligne : tient dans la zone des tâches (~ 330 px)
_THUMB_HEIGHT: Final = ICON_SIZE + 22


def _place_thumb(grid: QtGui.QGridLayout, button: Widget, index: int, shaped: int) -> None:
    """Vignette ``index`` dans la grille : les formes sur ``_COLUMNS`` colonnes, puis les vignettes
    des lots à venir sur une dernière ligne, chacune sur la moitié de la largeur (pas de trou)."""
    if index < shaped:
        grid.addWidget(button, index // _COLUMNS, index % _COLUMNS)
        return
    half = _COLUMNS // 2
    grid.addWidget(button, -(-shaped // _COLUMNS), (index - shaped) * half, 1, half)


class MachiningForm:
    """Widgets du panneau. ``values`` (dictionnaire des propriétés de l'usinage) remplit le
    formulaire ; ``on_change`` est rappelé avec les valeurs saisies, cohérentes, à chaque saisie
    finie. ``bind`` lie les champs de cote aux propriétés de l'usinage (expressions)."""

    def __init__(
        self,
        mode: Mode,
        values: dict[str, Any],
        on_change: Callable[[dict[str, Any]], None],
        bind: Binder | None = None,
        hooks: Hooks | None = None,
        sketch_hooks: SketchHooks | None = None,
    ) -> None:
        bind = None if bind is None else weak_method(bind)
        self.mode = mode
        self._on_change = weak_method(on_change)
        self._values = normalized(values)
        self._busy = False
        self._views: dict[Slot, ReferenceView] = {}
        self._shape_buttons: dict[str, Widget] = {}
        self._shape_group: Widget | None = None  # posé par ``_shape_box``
        self._dimension_fields: tuple[Field, ...] = ()
        self._series_fields: tuple[Field, ...] = ()
        self.widget = QtGui.QWidget()
        self.widget.setObjectName(FORM_NAME)
        self.widget.setWindowTitle(translated(TITLES[mode]))
        self.widget.setWindowIcon(QtGui.QIcon(icon_path(ICONS[mode])))
        layout = QtGui.QVBoxLayout(self.widget)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)
        changed = weak_callback(self.changed)
        self._type_row(layout)
        self._shapes = self._shape_box(layout, sketch_hooks is not None)
        self.sketch = None if sketch_hooks is None else SketchBox(sketch_hooks)
        if self.sketch is not None:
            layout.addWidget(self.sketch.box)
        self._dimensions, self._dimension_rows = self._grid_box(
            layout, _DIMENSIONS, changed, bind, hooks
        )
        self.position = PositionBox(changed, bind, hooks)
        layout.addWidget(self.position.box)
        self.depth = DepthBox(changed, bind)
        layout.addWidget(self.depth.box)
        self._series, self._series_rows = self._grid_box(layout, _SERIES, changed, bind)
        self._before_system32: dict[str, Any] | None = None  # valeurs rendues au 2e clic
        self._system32 = self._preset_button(layout)
        legend = QtGui.QLabel(translated(_LEGEND))
        legend.setWordWrap(True)
        legend.setEnabled(False)
        layout.addWidget(legend)
        self.message = error_label()
        layout.addWidget(self.message)
        layout.addStretch(1)
        self.load(self._values)

    # --- Construction ---------------------------------------------------------------------

    def _type_row(self, layout: QtGui.QVBoxLayout) -> None:
        row = QtGui.QHBoxLayout()
        row.addWidget(QtGui.QLabel(translated(_TYPE)))
        self.family = QtGui.QComboBox()
        self.family.setObjectName("family")
        for value, text in FAMILY_CHOICES[self.mode]:
            self.family.addItem(translated(text), value)
        connect(self.family, "currentIndexChanged(int)", weak_callback(self._family_chosen))
        row.addWidget(self.family, 1)
        layout.addLayout(row)

    def _shape_box(self, layout: QtGui.QVBoxLayout, sketching: bool) -> QtGui.QGroupBox:
        """Vignettes de forme (« Forme ») ; « Esquisse » choisit la famille de la découpe par
        esquisse (grisée sans rubrique d'esquisse). L'empreinte d'une autre pièce a sa propre
        commande « Empreinte »."""
        box = QtGui.QGroupBox(translated(_SHAPE))
        grid = QtGui.QGridLayout(box)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(4)
        group = QtGui.QButtonGroup(box)
        self._shape_group = group
        later = ((SKETCH, QT_TRANSLATE_NOOP("Menuiserie", "Esquisse")),)
        for index, (kind, text) in enumerate((*SHAPE_CHOICES, *later)):
            button = self._thumb(kind, text)
            if kind == SKETCH:
                button.setCheckable(False)  # une action : elle change la famille
                button.setEnabled(sketching)
                button.setToolTip(translated(_SKETCH_TIP))
                connect(button, "clicked()", weak_callback(self._sketch_chosen))
            else:
                group.addButton(button)
                self._shape_buttons[kind] = button
                connect(button, "clicked()", weak_callback(self._shape_chosen))
            _place_thumb(grid, button, index, len(SHAPE_CHOICES))
        layout.addWidget(box)
        return box

    @staticmethod
    def _thumb(kind: str, text: str) -> QtGui.QToolButton:
        """Vignette d'une forme : dessin et nom dessous, largeur donnée par la grille."""
        button = QtGui.QToolButton()
        button.setObjectName(f"shape_{kind}")
        button.setCheckable(True)
        button.setIcon(shape_icon(kind))
        button.setIconSize(QtCore.QSize(ICON_SIZE, ICON_SIZE))
        button.setText(translated(text))
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setSizePolicy(QtGui.QSizePolicy.Policy.Expanding, QtGui.QSizePolicy.Policy.Fixed)
        button.setFixedHeight(_THUMB_HEIGHT)
        return button

    def _grid_box(
        self,
        layout: QtGui.QVBoxLayout,
        title: str,
        changed: Callback,
        bind: Binder | None,
        hooks: Hooks | None = None,
    ) -> tuple[QtGui.QGroupBox, FieldRows]:
        box = QtGui.QGroupBox(translated(title))
        grid = QtGui.QGridLayout(box)
        grid.setContentsMargins(6, 4, 6, 4)
        grid.setColumnStretch(1, 1)
        layout.addWidget(box)
        return box, FieldRows(grid, changed, bind, hooks)

    def _preset_button(self, layout: QtGui.QVBoxLayout) -> Widget:
        button = QtGui.QPushButton(translated(_SYSTEM32))
        button.setObjectName("system32")
        button.setToolTip(translated(_SYSTEM32_TIP))
        button.setCheckable(True)
        connect(button, "clicked()", weak_callback(self._system32_chosen))
        layout.addWidget(button)
        return button

    # --- Valeurs --------------------------------------------------------------------------

    def values(self) -> dict[str, Any]:
        """Valeurs saisies (cohérentes) ; ``MachiningError`` si des points sont illisibles."""
        values = dict(self._values)
        values["Family"] = str(self.family.currentData())
        for kind, button in self._shape_buttons.items():
            if button.isChecked():
                values["ShapeKind"] = kind
        values.update(self._dimension_rows.read(self._dimension_fields))
        values.update(self.position.read())
        if uses_depth(values):
            values["Depth"] = self.depth.read()
        values.update(self._series_rows.read(self._series_fields))
        return normalized(values)

    def load(self, values: dict[str, Any]) -> None:
        """Formulaire rempli d'après ``values`` : champs montrés selon la famille, la forme et la
        série, sans prévenir le panneau."""
        self._values = normalized(values)
        shown = self._values
        self._busy = True
        try:
            self.family.setCurrentIndex(max(self.family.findData(shown["Family"]), 0))
            self._shapes.setVisible(shape_family(shown))
            if self.sketch is not None:
                self.sketch.box.setVisible(shown["Family"] == SKETCH_FAMILY)
            # forme sans vignette (polygone d'un ancien document) : aucune cochée, elle reste
            self._check_shape(shown["ShapeKind"])
            self._dimension_fields = dimension_fields(shown)
            words = axis_words(str(shown["Face"]))
            self._dimension_rows.show(self._dimension_fields, words)
            self._dimension_rows.show_references(self._views, shown)
            self._dimension_rows.write(shown, self._dimension_fields)
            self._series_fields = series_fields(shown)
            self._series_rows.show(self._series_fields, words)
            self._series_rows.write(shown, self._series_fields)
            self.position.write(shown)
            self.position.show_axes(*uses_position(shown))
            if shown["Family"] == SKETCH_FAMILY:
                self.position.box.setVisible(True)  # la face seule : « Nouvelle esquisse » s'y pose
            self.position.show_references(self._views, shown)
            self.depth.box.setVisible(uses_depth(shown))
            self.depth.write(float(shown["Depth"]))
            self._series.setVisible(bool(self._series_fields))
            self._system32.setVisible(self.mode is Mode.DRILL)
            self._update_margins()
        finally:
            self._busy = False

    def _check_shape(self, kind: str) -> None:
        """Vignette de ``kind`` cochée ; aucune pour une forme sans vignette (polygone, arc… d'un
        ancien document), le groupe redevenant exclusif même en cas d'erreur."""
        group = self._shape_group
        if group is None:
            return
        group.setExclusive(False)
        try:
            for shape, button in self._shape_buttons.items():
                button.setChecked(shape == kind)
        finally:
            group.setExclusive(True)

    def set_references(
        self, views: dict[Slot, ReferenceView], values: dict[str, Any] | None = None
    ) -> None:
        """Cotes référencées (``views``, légende « = <pièce> : … ») ; ``values`` : valeurs à
        montrer (le jeu d'une taille référencée remplace sa cote), celles du formulaire sinon."""
        self._views = dict(views)
        self.load(self._safe_values() if values is None else values)

    def show_picking(self, slot: Slot | None) -> None:
        """⌖ de ``slot`` enfoncé pendant que la vue 3D attend un clic (aucun : ``None``)."""
        controls = [*self.position.controls.values()]
        controls += [r.control for r in self._dimension_rows.rows.values() if r.control is not None]
        for control in controls:
            control.show_picking(control.slot is slot)

    def _update_margins(self) -> None:
        """Les marges ne servent que si les éléments sont répartis (pas nul)."""
        for axis in ("U", "V"):
            step = self._series_rows.rows.get(f"Step{axis}")
            spread = step is None or float(step.read()) == 0.0
            for name in (f"MarginStart{axis}", f"MarginEnd{axis}"):
                row = self._series_rows.rows.get(name)
                if row is not None:
                    row.editor.setEnabled(spread)

    def show_message(self, text: str) -> None:
        """Refus ou avertissement affiché sous le formulaire (vide : masqué)."""
        self.message.setText(text)
        self.message.setVisible(bool(text))

    # --- Saisies --------------------------------------------------------------------------

    def changed(self) -> None:
        """Une saisie est finie : le formulaire est réorganisé si la famille de champs change, puis
        le panneau est prévenu. Des points illisibles sont signalés sans rien appliquer."""
        if self._busy:
            return
        try:
            values = self.values()
        except ValueError as error:
            self.show_message(str(error))
            return
        self._follow(values)

    def _follow(self, values: dict[str, Any]) -> None:
        """Valeurs saisies : le formulaire est rechargé si ses champs changent, puis annoncées."""
        before = (self._dimension_fields, self._series_fields, uses_position(self._values))
        after = (dimension_fields(values), series_fields(values), uses_position(values))
        if before != after:
            self.load(values)
        else:
            self._values = values
            self._update_margins()
            self.position.show_references(self._views, values)
            self._dimension_rows.show_references(self._views, values)
        self._on_change(values)

    def _family_chosen(self, *_index: object) -> None:
        if self._busy:
            return
        # la liste montre déjà la nouvelle famille : repartir de l'ancienne pour que
        # with_family voie le changement (profondeur de la rainure arrêtée)
        current = {**self._safe_values(), "Family": self._values["Family"]}
        values = with_family(current, str(self.family.currentData()))
        self.load(values)
        self._on_change(values)

    def _shape_chosen(self) -> None:
        values = with_shape(self._safe_values(), self._checked_shape())
        self.load(values)
        self._on_change(values)

    def _sketch_chosen(self) -> None:
        """Vignette « Esquisse » : la famille devient la découpe par esquisse."""
        values = with_family(self._safe_values(), SKETCH_FAMILY)
        self.load(values)
        self._on_change(values)

    def show_sketch(
        self, sketches: Sequence[tuple[str, str]], current: str, datums: Sequence[SketchDatum]
    ) -> None:
        """Rubrique « Esquisse » remplie (sans effet hors du mode « Découper »)."""
        if self.sketch is not None:
            self.sketch.show(sketches, current, datums)

    def _system32_chosen(self) -> None:
        """Bouton enfoncé : ligne système 32, valeurs d'avant gardées ; relâché : elles sont
        rendues (retour de jv du 2026-12-10 : le système 32 ne s'annulait pas)."""
        if self._system32.isChecked():
            self._before_system32 = self._safe_values()
            values = system32_values(self._before_system32)
        elif self._before_system32 is not None:
            values, self._before_system32 = self._before_system32, None
        else:
            return
        self.load(values)
        self._on_change(values)

    def _checked_shape(self) -> str:
        return next(
            (kind for kind, button in self._shape_buttons.items() if button.isChecked()),
            str(self._values["ShapeKind"]),
        )

    def _safe_values(self) -> dict[str, Any]:
        """Valeurs saisies, ou les dernières valides si une saisie (points) est illisible."""
        try:
            return self.values()
        except ValueError:
            return dict(self._values)
