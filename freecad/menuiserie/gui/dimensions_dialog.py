# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fenêtre d'édition des épaisseurs et formats personnels (``dimensions.json``) (ADR 0028, 0069).

À gauche, l'arbre des épaisseurs personnelles (mm), rangées sous leur matériau (jv, 2026-11-29,
maquette B) : une épaisseur s'ajoute au matériau choisi dans le menu sous l'arbre. À droite, les
formats de panneaux L x l (mm) : ceux de l'atelier en gris, qui ne se suppriment pas. Les valeurs
personnelles s'ajoutent (saisie bornée selon ``core/user_dimensions.py``) et se suppriment.
La fenêtre travaille sur une copie : rien n'est écrit, l'appelant reçoit le résultat à « OK »
(écriture à OK ou Appliquer de la page).
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.materials import MAX_THICKNESS_MM
from freecad.menuiserie.core.part_model import MAX_DIMENSION_MM, MIN_DIMENSION_MM
from freecad.menuiserie.core.user_dimensions import (
    UserDimensions,
    with_sheet,
    with_thickness,
    without_sheet,
    without_thickness,
)
from freecad.menuiserie.features import dimensions_edit as edit
from freecad.menuiserie.features.i18n import translate_text, translated_errors
from freecad.menuiserie.kit.config.page_dialogs import plain_message
from freecad.menuiserie.kit.config.page_rows import ignoring_arguments

__all__ = ["TEXTS", "DimensionsDialog", "edit_dimensions"]

_THICKNESSES: Final = QT_TRANSLATE_NOOP("Menuiserie", "Épaisseurs personnelles (mm)")
_SHEETS: Final = QT_TRANSLATE_NOOP("Menuiserie", "Formats de panneaux L x l (mm)")
_ADD: Final = QT_TRANSLATE_NOOP("Menuiserie", "Ajouter la valeur saisie")
_ADD_TO_MATERIAL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Ajouter au matériau choisi")
_REMOVE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Supprimer la valeur sélectionnée")
_NOTE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Seules les épaisseurs personnelles sont listées ; un ajout va au matériau choisi. "
    "Les formats de l'atelier, en gris, ne se suppriment pas.",
)
_REFUSED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Valeur refusée")
TEXTS: Final = (_THICKNESSES, _SHEETS, _ADD, _ADD_TO_MATERIAL, _REMOVE, _NOTE, _REFUSED)

_GREY: Final = "gray"
_INDEX_ROLE: Final = QtCore.Qt.ItemDataRole.UserRole
_DEFAULT_THICKNESS: Final = 19.0
_DEFAULT_SHEET: Final = (2500.0, 1250.0)


def _spin(maximum: float, value: float) -> QtGui.QDoubleSpinBox:
    """Saisie en mm bornée comme le modèle ; valeur prise en fin de frappe (Entrée, Tab)."""
    box = QtGui.QDoubleSpinBox()
    box.setRange(MIN_DIMENSION_MM, maximum)
    box.setDecimals(2)
    box.setSuffix(" mm")
    box.setKeyboardTracking(False)
    box.setValue(value)
    return box


def _mini_button(text: str, name: str, tip: str) -> QtGui.QPushButton:
    button = QtGui.QPushButton(text)
    button.setObjectName(name)
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setFixedWidth(30)
    button.setAutoDefault(False)
    return button


class _Section:
    """Une liste (épaisseurs ou formats), ses champs de saisie et ses boutons + et -."""

    def __init__(self, name: str, title: str, spins: list[QtGui.QDoubleSpinBox]) -> None:
        self.entries: list[edit.Entry] = []
        self.spins = spins
        self.frame = QtGui.QVBoxLayout()
        self.frame.addWidget(QtGui.QLabel(title))
        self.list = QtGui.QListWidget()
        self.list.setObjectName(name + "List")
        self.frame.addWidget(self.list)
        bar = QtGui.QHBoxLayout()
        for spin in spins:
            bar.addWidget(spin)
        tip_add, tip_remove = translate_text(_ADD), translate_text(_REMOVE)
        self.add = _mini_button("+", name + "Add", tip_add)
        self.remove = _mini_button("-", name + "Remove", tip_remove)
        self.remove.setEnabled(False)
        bar.addWidget(self.add)
        bar.addWidget(self.remove)
        self.frame.addLayout(bar)
        self.list.itemSelectionChanged.connect(ignoring_arguments(self._selection_changed))

    def fill(self, entries: list[edit.Entry]) -> None:
        """Affiche ``entries`` : les valeurs de l'atelier en gris, non sélectionnables."""
        self.entries = entries
        blocked = self.list.blockSignals(True)  # la sélection d'avant ne vise plus rien
        try:
            self.list.clear()
            for index, entry in enumerate(entries):
                self.list.addItem(self._item(index, entry))
        finally:
            self.list.blockSignals(blocked)
        self._selection_changed()

    @staticmethod
    def _item(index: int, entry: edit.Entry) -> QtGui.QListWidgetItem:
        item = QtGui.QListWidgetItem(entry.text)
        item.setData(_INDEX_ROLE, index)
        if not entry.personal:
            item.setForeground(QtGui.QBrush(QtGui.QColor(_GREY)))
            item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        return item

    def selected(self) -> edit.Entry | None:
        """Valeur personnelle sélectionnée, ``None`` s'il n'y en a pas."""
        items = self.list.selectedItems()
        entry = self.entries[items[0].data(_INDEX_ROLE)] if items else None
        return entry if entry is not None and entry.personal else None

    def _selection_changed(self) -> None:
        self.remove.setEnabled(self.selected() is not None)


class _ThicknessTree:
    """Arbre des épaisseurs personnelles par matériau, menu du matériau, saisie, + et -."""

    def __init__(self, title: str, combo: QtGui.QComboBox, spin: QtGui.QDoubleSpinBox) -> None:
        self.frame = QtGui.QVBoxLayout()
        self.frame.addWidget(QtGui.QLabel(title))
        self.tree = QtGui.QTreeWidget()
        self.tree.setObjectName("thicknessTree")
        self.tree.setHeaderHidden(True)
        self.frame.addWidget(self.tree)
        bar = QtGui.QHBoxLayout()
        bar.addWidget(combo, 1)
        bar.addWidget(spin)
        self.add = _mini_button("+", "thicknessAdd", translate_text(_ADD_TO_MATERIAL))
        self.remove = _mini_button("-", "thicknessRemove", translate_text(_REMOVE))
        self.remove.setEnabled(False)
        bar.addWidget(self.add)
        bar.addWidget(self.remove)
        self.frame.addLayout(bar)
        self.tree.itemSelectionChanged.connect(ignoring_arguments(self._selection_changed))

    def fill(self, groups: list[edit.ThicknessGroup]) -> None:
        """Un nœud déplié par matériau, ses épaisseurs dessous (sélectionnables)."""
        blocked = self.tree.blockSignals(True)  # la sélection d'avant ne vise plus rien
        try:
            self.tree.clear()
            for group in groups:
                node = QtGui.QTreeWidgetItem([group.name])
                node.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)  # le matériau ne se supprime pas
                for value in group.values:
                    child = QtGui.QTreeWidgetItem([edit.format_mm(value)])
                    child.setData(0, _INDEX_ROLE, (group.id, value))
                    node.addChild(child)
                self.tree.addTopLevelItem(node)
                node.setExpanded(True)
        finally:
            self.tree.blockSignals(blocked)
        self._selection_changed()

    def selected(self) -> tuple[str, float] | None:
        """(matériau, épaisseur) sélectionnés, ``None`` si aucune épaisseur ne l'est."""
        items = self.tree.selectedItems()
        data = items[0].data(0, _INDEX_ROLE) if items else None
        return (str(data[0]), float(data[1])) if data else None

    def _selection_changed(self) -> None:
        self.remove.setEnabled(self.selected() is not None)


class DimensionsDialog(QtGui.QDialog):  # type: ignore[misc]  # PySide sans annotations
    """Édition des dimensions personnelles ; :meth:`result` donne la copie modifiée."""

    def __init__(
        self,
        dimensions: UserDimensions,
        materials: tuple[edit.MaterialChoice, ...] = (),
        parent: QtGui.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._dimensions = dimensions
        self._materials = materials
        self.setWindowTitle(translate_text(edit.ROW_LABEL))
        self.material_combo = QtGui.QComboBox()
        self.material_combo.setObjectName("dimensionsMaterial")
        for choice in materials:
            self.material_combo.addItem(choice.name, choice.id)
        self.thickness_spin = _spin(MAX_THICKNESS_MM, _DEFAULT_THICKNESS)
        self.sheet_spins = [_spin(MAX_DIMENSION_MM, value) for value in _DEFAULT_SHEET]
        self.thicknesses = _ThicknessTree(
            translate_text(_THICKNESSES), self.material_combo, self.thickness_spin
        )
        self.thicknesses.add.setEnabled(bool(materials))  # aucun matériau : rien à ajouter
        self.sheets = _Section("sheet", translate_text(_SHEETS), self.sheet_spins)
        self._connect(self.thicknesses, self._add_thickness, self._remove_thickness)
        self._connect(self.sheets, self._add_sheet, self._remove_sheet)
        layout = QtGui.QVBoxLayout(self)
        columns = QtGui.QHBoxLayout()
        columns.addLayout(self.thicknesses.frame)
        columns.addLayout(self.sheets.frame)
        layout.addLayout(columns)
        note = QtGui.QLabel(translate_text(_NOTE))
        note.setStyleSheet("color: gray;")
        layout.addWidget(note)
        layout.addWidget(self._buttons())
        self._show()

    @staticmethod
    def _connect(
        section: _Section | _ThicknessTree, add: Callable[[], None], remove: Callable[[], None]
    ) -> None:
        section.add.clicked.connect(ignoring_arguments(add))
        section.remove.clicked.connect(ignoring_arguments(remove))

    def _buttons(self) -> QtGui.QDialogButtonBox:
        box = QtGui.QDialogButtonBox(
            QtGui.QDialogButtonBox.StandardButton.Ok | QtGui.QDialogButtonBox.StandardButton.Cancel
        )
        box.setObjectName("dimensionsButtons")
        for kind in (
            QtGui.QDialogButtonBox.StandardButton.Ok,
            QtGui.QDialogButtonBox.StandardButton.Cancel,
        ):
            box.button(kind).setAutoDefault(False)  # Entrée valide un champ, pas la fenêtre
        box.accepted.connect(ignoring_arguments(self.accept))
        box.rejected.connect(ignoring_arguments(self.reject))
        self.buttons = box
        return box

    def result_dimensions(self) -> UserDimensions:
        """Dimensions personnelles telles qu'éditées."""
        return self._dimensions

    def material(self) -> edit.MaterialChoice | None:
        """Matériau choisi dans le menu sous l'arbre, ``None`` s'il n'y en a aucun."""
        index = self.material_combo.currentIndex()
        return self._materials[index] if 0 <= index < len(self._materials) else None

    def _show(self) -> None:
        self.thicknesses.fill(edit.thickness_groups(self._materials, self._dimensions))
        self.sheets.fill(edit.sheet_entries(self._dimensions))

    def _change(self, action: Callable[[], UserDimensions]) -> None:
        """Applique ``action`` à la copie ; un refus du modèle s'affiche et ne change rien."""
        try:
            with translated_errors():
                self._dimensions = action()
        except ValueError as error:
            plain_message(self, translate_text(_REFUSED), str(error), error=True)
            return
        self._show()

    def _add_thickness(self) -> None:
        material = self.material()
        if material is not None:
            value = self.thickness_spin.value()
            self._change(partial(with_thickness, self._dimensions, material.id, value))

    def _add_sheet(self) -> None:
        length, width = (spin.value() for spin in self.sheet_spins)
        self._change(partial(with_sheet, self._dimensions, length, width))

    def _remove_thickness(self) -> None:
        selected = self.thicknesses.selected()
        if selected is not None:
            self._change(partial(without_thickness, self._dimensions, *selected))

    def _remove_sheet(self) -> None:
        entry = self.sheets.selected()
        if entry is not None and isinstance(entry.value, tuple):
            self._change(partial(without_sheet, self._dimensions, *entry.value))


def edit_dimensions(
    parent: QtGui.QWidget,
    dimensions: UserDimensions,
    materials: tuple[edit.MaterialChoice, ...],
) -> UserDimensions | None:
    """Ouvre la fenêtre ; les dimensions éditées à « OK », ``None`` à « Annuler »."""
    dialog = DimensionsDialog(dimensions, materials, parent)
    return dialog.result_dimensions() if dialog.exec() else None
