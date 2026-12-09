# SPDX-License-Identifier: LGPL-2.1-or-later
"""Champs du panneau « Percer » et « Découper » : un widget par champ de ``core/machining``
(:class:`~freecad.menuiserie.core.machining.Field`), lu et écrit dans le dictionnaire des valeurs
de l'usinage (spécification § 7, maquette A).

Les widgets sont créés à la demande puis réutilisés (masqués quand ils ne servent plus), jamais
détruits : pas d'enveloppe PySide périmée. Noms d'objets Qt pour les vérifications d'interface :
``field_<Propriété>`` (le champ), ``label_<Propriété>`` et ``ref_<Propriété>`` (bouton ⌖).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final
from weakref import WeakMethod

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Field,
    FieldKind,
    corner_flags,
    corners_from_flags,
    format_points,
    parse_points,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback

__all__ = ["FieldRow", "FieldRows", "quantity", "reference_button", "weak_method"]

_REFERENCE: Final = "⌖"
_REFERENCE_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Se référer à une autre pièce : bientôt disponible."
)
_CORNER_TEXT: Final = {
    "u-v-": QT_TRANSLATE_NOOP("Menuiserie", "u-, v-"),
    "u+v-": QT_TRANSLATE_NOOP("Menuiserie", "u+, v-"),
    "u-v+": QT_TRANSLATE_NOOP("Menuiserie", "u-, v+"),
    "u+v+": QT_TRANSLATE_NOOP("Menuiserie", "u+, v+"),
}
Callback = Callable[[], None]
Binder = Callable[[Widget, str], Any]  # (champ, propriété) -> liaison d'expression à garder


def weak_method(callback: Callable[..., Any]) -> Callable[..., Any]:
    """``callback`` sans le garder en vie quand c'est une méthode (arguments et résultat transmis) :
    le panneau, son formulaire et ses lignes ne forment pas de cycle, que le ramasse-miettes ne
    romprait qu'en pleine destruction de widgets (voir :func:`base.weak_callback`)."""
    if not hasattr(callback, "__self__"):
        return callback
    target = WeakMethod(callback)

    def call(*args: Any) -> Any:
        method = target()
        return None if method is None else method(*args)

    return call


def quantity(name: str, unit: str, minimum: float, maximum: float) -> Widget:
    """Champ d'unité de FreeCAD (``mm`` ou ``deg``), saisie appliquée en fin de frappe ;
    il accepte aussi les expressions."""
    field = Gui.UiLoader().createWidget("Gui::QuantitySpinBox")
    field.setKeyboardTracking(False)
    field.setObjectName(name)
    field.setProperty("unit", unit)
    field.setProperty("minimum", minimum)
    field.setProperty("maximum", maximum)
    return field


def reference_button(name: str) -> Widget:
    """Bouton ⌖ de référence à une autre pièce : présent mais grisé, les références sont le lot
    U-b2 (spécification § 5 bis)."""
    button = QtGui.QToolButton()
    button.setObjectName(name)
    button.setText(_REFERENCE)
    button.setEnabled(False)
    button.setToolTip(translated(_REFERENCE_TIP))
    return button


class _PointsEdit(QtGui.QPlainTextEdit):  # type: ignore[misc]
    """Liste de sommets, un par ligne ; appliquée quand le champ perd le focus (pas à chaque
    touche : une ligne à moitié saisie est refusée)."""

    def __init__(self, on_finished: Callback) -> None:
        super().__init__()
        self._on_finished = on_finished

    def focusOutEvent(self, event: Any) -> None:
        """Saisie terminée : les sommets sont appliqués."""
        super().focusOutEvent(event)
        self._on_finished()


class FieldRow:
    """Ligne d'un champ : libellé, champ, précision (« 0 = isocèle ») et bouton ⌖ des cotes qui
    pourront se référer à une autre pièce. ``on_change`` est rappelé à chaque saisie finie."""

    def __init__(self, field: Field, on_change: Callback, bind: Binder | None = None) -> None:
        self.prop = field.prop
        self.kind = field.kind
        self.binding: Any = None
        self.label = QtGui.QLabel()
        self.label.setObjectName(f"label_{field.prop}")
        self.hint = QtGui.QLabel()
        self.hint.setEnabled(False)
        self.hint.setWordWrap(True)
        self.ref = reference_button(f"ref_{field.prop}") if field.referable else None
        self._corners: dict[str, Any] = {}
        self.editor = self._editor(field, weak_callback(on_change))
        self.editor.setObjectName(f"field_{field.prop}")
        if bind is not None and field.kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            self.binding = bind(self.editor, field.prop)

    def _editor(self, field: Field, changed: Callback) -> Widget:
        """Widget de la nature du champ, relié à ``changed``."""
        kind = field.kind
        if kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            unit = "mm" if kind is FieldKind.LENGTH else "deg"
            editor = quantity(f"field_{field.prop}", unit, field.minimum, field.maximum)
            connect(editor, "valueChanged(double)", changed)
        elif kind is FieldKind.COUNT:
            editor = QtGui.QSpinBox()
            editor.setRange(int(field.minimum), int(field.maximum))
            editor.setKeyboardTracking(False)
            connect(editor, "valueChanged(int)", changed)
        elif kind is FieldKind.FLAG:
            editor = QtGui.QCheckBox()
            connect(editor, "clicked()", changed)
        elif kind is FieldKind.CHOICE:
            editor = QtGui.QComboBox()
            editor.setSizeAdjustPolicy(
                QtGui.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            editor.setMinimumContentsLength(6)
            connect(editor, "currentIndexChanged(int)", changed)
        elif kind is FieldKind.POINTS:
            editor = _PointsEdit(changed)
            editor.setFixedHeight(80)
        else:
            editor = self._corners_editor(changed)
        return editor

    def _corners_editor(self, changed: Callback) -> Widget:
        box = QtGui.QWidget()
        grid = QtGui.QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        for index, (code, text) in enumerate(_CORNER_TEXT.items()):
            check = QtGui.QCheckBox(translated(text))
            check.setObjectName(f"corner_{code}")
            connect(check, "clicked()", changed)
            grid.addWidget(check, index // 2, index % 2)
            self._corners[code] = check
        return box

    def relabel(self, field: Field) -> None:
        """Libellé, précision, bornes et choix du champ pour son contexte courant (le même champ
        peut s'appeler « Base » pour un triangle et « Longueur » pour un rectangle)."""
        self.label.setText(
            "" if field.kind is FieldKind.FLAG else translated(field.label) + _caption(field)
        )
        tip = translated(field.hint) if field.hint else ""
        self.hint.setText(f"({tip})" if tip else "")
        if field.kind is FieldKind.FLAG:
            self.editor.setText(translated(field.label))
        if field.kind is FieldKind.CHOICE:
            self._fill_choices(field)
        self.editor.setToolTip(tip)
        self.label.setToolTip(tip)

    def _fill_choices(self, field: Field) -> None:
        """Choix de la liste ; la sélection courante est gardée si elle existe encore."""
        combo = self.editor
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for value, text in field.choices:
            combo.addItem(translated(text), value)
        combo.setCurrentIndex(max(combo.findData(current), 0))
        combo.blockSignals(False)

    def widgets(self) -> tuple[Widget, ...]:
        """Widgets de la ligne : libellé, champ, précision (sous le champ) et ⌖."""
        return (self.label, self.editor, self.hint, *(() if self.ref is None else (self.ref,)))

    def place(self, layout: QtGui.QGridLayout, line: int) -> int:
        """Ligne posée dans ``layout`` à partir de ``line`` (libellé, champ, ⌖ ; la précision
        dessous) et rendue visible ; renvoie la ligne libre suivante. Une case occupe la largeur
        du libellé et du champ."""
        if self.kind is FieldKind.FLAG:
            layout.addWidget(self.editor, line, 0, 1, 2)
        else:
            layout.addWidget(self.label, line, 0)
            layout.addWidget(self.editor, line, 1)
            self.label.setVisible(True)
        self.editor.setVisible(True)
        if self.ref is not None:
            layout.addWidget(self.ref, line, 2)
            self.ref.setVisible(True)
        line += 1
        if self.hint.text():
            layout.addWidget(self.hint, line, 1, 1, 2)
            self.hint.setVisible(True)
            line += 1
        return line

    def read(self) -> Any:
        """Valeur saisie : nombre, booléen, texte d'un choix, liste de sommets ou de coins."""
        editor = self.editor
        if self.kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            return float(editor.property("rawValue"))
        if self.kind is FieldKind.COUNT:
            return int(editor.value())
        if self.kind is FieldKind.FLAG:
            return bool(editor.isChecked())
        if self.kind is FieldKind.CHOICE:
            return str(editor.currentData())
        if self.kind is FieldKind.POINTS:
            return parse_points(editor.toPlainText())
        return corners_from_flags(
            {code: check.isChecked() for code, check in self._corners.items()}
        )

    def write(self, value: Any) -> None:
        """Champ rempli avec ``value`` ; ses signaux sont à bloquer par l'appelant (garde)."""
        editor = self.editor
        if self.kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            editor.setProperty("rawValue", float(value))
        elif self.kind is FieldKind.COUNT:
            editor.setValue(int(value))
        elif self.kind is FieldKind.FLAG:
            editor.setChecked(bool(value))
        elif self.kind is FieldKind.CHOICE:
            editor.setCurrentIndex(max(editor.findData(value), 0))
        elif self.kind is FieldKind.POINTS:
            editor.setPlainText(format_points(value))
        else:
            for code, checked in corner_flags({"Corners": value}).items():
                self._corners[code].setChecked(checked)


def _caption(field: Field) -> str:
    return translated(field.caption) if field.caption else ""


class FieldRows:
    """Grille de champs : les lignes sont créées à la demande par :meth:`show`, qui n'affiche que
    celles du contexte, dans l'ordre voulu. ``on_change`` est rappelé à chaque saisie finie ;
    ``bind`` (facultatif) lie un champ de cote à la propriété de l'usinage (expressions)."""

    def __init__(
        self, layout: QtGui.QGridLayout, on_change: Callback, bind: Binder | None = None
    ) -> None:
        self._layout = layout
        self._on_change = on_change
        self._bind = bind
        self.rows: dict[str, FieldRow] = {}

    def show(self, fields: tuple[Field, ...]) -> None:
        """Seuls ``fields`` sont visibles, dans cet ordre, avec leur libellé du moment ; une
        précision se lit sous son champ (le panneau tient dans la zone des tâches)."""
        for row in self.rows.values():
            for widget in row.widgets():
                self._layout.removeWidget(widget)
                widget.setVisible(False)
        line = 0
        for field in fields:
            row = self._row(field)
            row.relabel(field)
            line = row.place(self._layout, line)

    def _row(self, field: Field) -> FieldRow:
        """Ligne du champ, créée à la première demande."""
        row = self.rows.get(field.prop)
        if row is None:
            row = self.rows[field.prop] = FieldRow(field, self._on_change, self._bind)
        return row

    def read(self, fields: tuple[Field, ...]) -> dict[str, Any]:
        """Valeurs saisies des champs ``fields`` (les champs masqués ne sont pas lus)."""
        return {
            field.prop: self.rows[field.prop].read() for field in fields if field.prop in self.rows
        }

    def write(self, values: dict[str, Any], fields: tuple[Field, ...]) -> None:
        """Champs ``fields`` remplis d'après ``values`` ; signaux à bloquer par l'appelant."""
        for field in fields:
            if field.prop in self.rows and field.prop in values:
                self.rows[field.prop].write(values[field.prop])
