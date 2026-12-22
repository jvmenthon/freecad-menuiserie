# SPDX-License-Identifier: LGPL-2.1-or-later
"""Champs du panneau « Percer » et « Découper » : un widget par champ de ``core/machining``
(:class:`~freecad.menuiserie.core.machining.Field`), lu et écrit dans le dictionnaire des valeurs
de l'usinage (spécification § 7, maquette A).

Les widgets sont créés à la demande puis réutilisés (masqués quand ils ne servent plus), jamais
détruits : pas d'enveloppe PySide périmée. Noms d'objets Qt pour les vérifications d'interface :
``field_<Propriété>`` (le champ), ``label_<Propriété>`` et ``ref_<Propriété>`` (bouton ⌖).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from typing import Any, Final

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    MAX_SIZE_MM,
    SIZE_SLOTS,
    Field,
    FieldKind,
    Slot,
    axis_names,
    corner_flags,
    corners_from_flags,
    format_points,
    parse_points,
)
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback
from freecad.menuiserie.gui.task_panels.machining_reference import (
    ReferenceControl,
    ReferenceView,
    reference_caption,
)
from freecad.menuiserie.gui.task_panels.machining_widgets import (
    LockButton,
    PointsEdit,
    UnlockCallback,
    relative_label,
)

__all__ = ["FieldRow", "FieldRows", "Words", "axis_words", "quantity", "relative_label"]

_CORNER_TEXT: Final = {
    "u-v-": QT_TRANSLATE_NOOP("Menuiserie", "{U} début, {v} début"),
    "u+v-": QT_TRANSLATE_NOOP("Menuiserie", "{U} fin, {v} début"),
    "u-v+": QT_TRANSLATE_NOOP("Menuiserie", "{U} début, {v} fin"),
    "u+v+": QT_TRANSLATE_NOOP("Menuiserie", "{U} fin, {v} fin"),
}
Callback = Callable[[], None]
Words = dict[str, str]  # noms traduits des axes de la face : U, u, V, v
Binder = Callable[[Widget, str], Any]  # (champ, propriété) -> liaison d'expression à garder
SlotCallback = Callable[[Slot], None]
# (⌖ cliqué, ✕ cliqué) d'un emplacement de référence, cadenas cliqué (cote à libérer)
Hooks = tuple[SlotCallback, SlotCallback, UnlockCallback, UnlockCallback]  # …, libérer, fixer


def axis_words(face: str) -> Words:
    """Noms traduits des axes u et v de ``face`` (« Longueur », « largeur »…)."""
    return {key: translated(name) for key, name in axis_names(face).items()}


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


class FieldRow:
    """Ligne d'un champ : libellé, champ, précision (« 0 = isocèle ») et, pour la longueur et la
    largeur d'une forme, contrôle ⌖ / ✕ de la référence à une autre pièce (``hooks``). Référencé, le
    champ règle le jeu (``LengthGap``, ``WidthGap``), pas la cote. ``on_change`` est rappelé à
    chaque saisie finie."""

    def __init__(
        self,
        field: Field,
        on_change: Callback,
        bind: Binder | None = None,
        hooks: Hooks | None = None,
    ) -> None:
        self.prop = field.prop
        self.kind = field.kind
        self.binding: Any = None
        self.slot = SIZE_SLOTS.get(field.prop) if field.referable else None
        self._bind = bind
        self._field = field
        self.label = QtGui.QLabel()
        self.label.setObjectName(f"label_{field.prop}")
        self.hint = QtGui.QLabel()
        self.hint.setEnabled(False)
        self.hint.setWordWrap(True)
        self.relative = relative_label()  # « = 1/3 de la longueur », sous le champ
        self.lock = LockButton(field.prop, *(() if hooks is None else hooks[2:4]))
        # cadenas : fermé si fixée, ouvert si libre, aucun sinon
        self.fixed = self.free = False
        self.tip: str | None = None  # cote calculée : infobulle de son cadenas inactif
        self.control = (
            ReferenceControl(self.slot, field.prop, *hooks[:2])
            if self.slot is not None and hooks is not None
            else None
        )
        self._corners: dict[str, Any] = {}
        self.editor = self._editor(field, weak_callback(on_change))
        self.editor.setObjectName(f"field_{field.prop}")
        if bind is not None and field.kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            self.binding = bind(self.editor, field.prop)

    @property
    def key(self) -> str:
        """Propriété que le champ règle : la cote, ou le jeu si la cote est référencée."""
        if self.control is not None and self.slot is not None and self.control.referenced:
            return self.slot.gap_property
        return self.prop

    def show_reference(self, text: str, *, lost: bool = False) -> None:
        """Cote référencée (légende ``text``) ou libre (vide) : le champ règle alors le jeu (valeur
        négative permise) et n'est plus lié à une expression."""
        if self.control is None:
            return
        self.control.show_reference(text, lost=lost)
        referenced = bool(text)
        self.editor.setProperty("minimum", -MAX_SIZE_MM if referenced else self._field.minimum)
        if referenced:
            self.binding = None
        elif self._bind is not None and self.binding is None:
            self.binding = self._bind(self.editor, self.prop)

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
            editor = PointsEdit(changed)
            editor.setFixedHeight(80)
        else:
            editor = self._corners_editor(changed)
        return editor

    def _corners_editor(self, changed: Callback) -> Widget:
        box = QtGui.QWidget()
        grid = QtGui.QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        for index, (code, text) in enumerate(_CORNER_TEXT.items()):
            check = QtGui.QCheckBox(translated(text, axis_words("Z+")))
            check.setObjectName(f"corner_{code}")
            connect(check, "clicked()", changed)
            grid.addWidget(check, index // 2, index % 2)
            self._corners[code] = check
        return box

    def relabel(self, field: Field, words: Words) -> None:
        """Libellé, précision, bornes et choix du champ pour son contexte courant (le même champ
        peut s'appeler « Base » pour un triangle et « Longueur » pour un rectangle) ; ``words``
        nomme les axes de la face (``{u}`` : « longueur »…)."""
        self.label.setText(
            ""
            if field.kind is FieldKind.FLAG
            else translated(field.label, words) + _caption(field, words)
        )
        tip = translated(field.hint, words) if field.hint else ""
        self.hint.setText(f"({tip})" if tip else "")
        if field.kind is FieldKind.FLAG:
            self.editor.setText(translated(field.label, words))
        if field.kind is FieldKind.CHOICE:
            self._fill_choices(field, words)
        for code, check in self._corners.items():
            check.setText(translated(_CORNER_TEXT[code], words))
        self.editor.setToolTip(tip)
        self.label.setToolTip(tip)

    def _fill_choices(self, field: Field, words: Words) -> None:
        """Choix de la liste ; la sélection courante est gardée si elle existe encore."""
        combo = self.editor
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        for value, text in field.choices:
            combo.addItem(translated(text, words), value)
        combo.setCurrentIndex(max(combo.findData(current), 0))
        combo.blockSignals(False)

    def widgets(self) -> tuple[Widget, ...]:
        """Widgets de la ligne : libellé, champ, précision (sous le champ) et contrôle de
        référence."""
        return (
            self.label,
            self.editor,
            self.hint,
            self.relative,
            self.lock.widget,
            *(() if self.control is None else self.control.widgets()),
        )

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
        if self.kind in (FieldKind.LENGTH, FieldKind.ANGLE):
            layout.addWidget(self.lock.widget, line, 3)
            self.lock.show(self.fixed, self.free, tip=self.tip)
        if self.control is not None:
            layout.addWidget(self.control.pick, line, 2)
            layout.addWidget(self.control.detach, line, 2)
            self.control.set_available(True)
        line += 1
        if self.control is not None:
            layout.addWidget(self.control.caption, line, 1, 1, 2)
            line += 1
        if self.hint.text():
            layout.addWidget(self.hint, line, 1, 1, 2)
            self.hint.setVisible(True)
            line += 1
        layout.addWidget(self.relative, line, 1, 1, 2)  # masquée tant qu'elle est vide
        self.relative.setVisible(bool(self.relative.text()))
        return line + 1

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


def _caption(field: Field, words: Words) -> str:
    return translated(field.caption, words) if field.caption else ""


class FieldRows:
    """Grille de champs : les lignes sont créées à la demande par :meth:`show`, qui n'affiche que
    celles du contexte, dans l'ordre voulu. ``on_change`` est rappelé à chaque saisie finie ;
    ``bind`` (facultatif) lie un champ de cote à la propriété de l'usinage (expressions)."""

    def __init__(
        self,
        layout: QtGui.QGridLayout,
        on_change: Callback,
        bind: Binder | None = None,
        hooks: Hooks | None = None,
    ) -> None:
        self._layout = layout
        self._on_change = on_change
        self._bind = bind
        self._hooks = hooks
        self.rows: dict[str, FieldRow] = {}
        self._fixed: set[str] = set()
        self._free: set[str] = set()
        self._computed: dict[str, str] = {}

    def show(self, fields: tuple[Field, ...], words: Words | None = None) -> None:
        """Seuls ``fields`` sont visibles, dans cet ordre, avec leur libellé du moment (axes de
        la face nommés par ``words``, ceux du parement sans) ; une précision se lit sous son champ
        (le panneau tient dans la zone des tâches)."""
        words = axis_words("Z+") if words is None else words
        for row in self.rows.values():
            for widget in row.widgets():
                self._layout.removeWidget(widget)
                widget.setVisible(False)
            if row.control is not None:
                row.control.set_available(False)
        line = 0
        for field in fields:
            row = self._row(field)
            row.relabel(field, words)
            line = row.place(self._layout, line)

    def _row(self, field: Field) -> FieldRow:
        """Ligne du champ, créée à la première demande."""
        row = self.rows.get(field.prop)
        if row is None:
            row = self.rows[field.prop] = FieldRow(field, self._on_change, self._bind, self._hooks)
            row.fixed, row.free = field.prop in self._fixed, field.prop in self._free
            row.tip = self._computed.get(field.prop)
        return row

    def show_fixed(
        self,
        names: Collection[str],
        free: Collection[str] = (),
        computed: Mapping[str, str] | None = None,
    ) -> None:
        """Cadenas des cotes fixées (``names``, fermé) et libres (``free``, ouvert) montrés à droite
        de leur champ, aucun pour les autres ; une taille calculée (``computed`` : infobulle) n'est
        pas modifiable."""
        self._fixed, self._free, self._computed = set(names), set(free), dict(computed or {})
        for prop, row in self.rows.items():
            row.fixed, row.free = prop in self._fixed, prop in self._free
            row.tip = self._computed.get(prop)
            row.lock.show(row.fixed, row.free, not row.editor.isHidden(), row.tip)
            row.editor.setEnabled(row.tip is None)

    def read(self, fields: tuple[Field, ...]) -> dict[str, Any]:
        """Valeurs saisies des champs ``fields`` (les champs masqués ne sont pas lus) : un champ
        de taille référencée donne son jeu."""
        return {
            self.rows[field.prop].key: self.rows[field.prop].read()
            for field in fields
            if field.prop in self.rows
        }

    def write(self, values: dict[str, Any], fields: tuple[Field, ...]) -> None:
        """Champs ``fields`` remplis d'après ``values`` ; signaux à bloquer par l'appelant."""
        for field in fields:
            row = self.rows.get(field.prop)
            if row is not None and row.key in values:
                row.write(values[row.key])

    def update_margins(self) -> None:
        """Les marges d'une série ne servent que si les éléments sont répartis (pas nul)."""
        for axis in ("U", "V"):
            step = self.rows.get(f"Step{axis}")
            spread = step is None or float(step.read()) == 0.0
            for name in (f"MarginStart{axis}", f"MarginEnd{axis}"):
                row = self.rows.get(name)
                if row is not None:
                    row.editor.setEnabled(spread)

    def show_relative(self, captions: dict[str, str]) -> None:
        """Légende « = 1/3 de la longueur » de chaque ligne dont la cote est relative (``captions``
        : propriété → texte) ; vide : effacée. Une ligne masquée garde son texte."""
        for prop, row in self.rows.items():
            text = captions.get(prop, "")
            row.relative.setText(text)
            row.relative.setVisible(bool(text) and not row.editor.isHidden())

    def show_references(self, views: dict[Slot, ReferenceView], values: dict[str, Any]) -> None:
        """Légendes des tailles référencées (``views``, jeu lu dans ``values``) ; les lignes
        libres reprennent leur cote."""
        for row in self.rows.values():
            view = None if row.slot is None else views.get(row.slot)
            if row.slot is None or view is None:
                row.show_reference("")
                continue
            gap = float(values.get(row.slot.gap_property, 0.0))
            row.show_reference(reference_caption(row.slot, view, "", gap), lost=view.lost)
