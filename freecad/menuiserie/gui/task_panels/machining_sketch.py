# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rubrique « Esquisse » du panneau « Découper » (spécification § 4.2 et § 4.3, lot U-f) : choix de
l'esquisse du document, bouton « Nouvelle esquisse sur cette face », « Modifier l'esquisse » et
cotes nommées de l'esquisse (modifiables).

Le formulaire ne touche pas au document : il rappelle le panneau (``hooks``). Noms d'objets Qt pour
les vérifications d'interface : ``sketchBox``, ``sketch`` (liste), ``newSketch``, ``editSketch``,
``datum_<nom>`` (cote nommée), ``sketchNote``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Final, NamedTuple

from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import MAX_SIZE_MM, DatumKind, SketchDatum
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.machining_fields import quantity
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["SketchBox", "SketchHooks"]

_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Esquisse")
_NONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "(aucune)")
_NEW: Final = QT_TRANSLATE_NOOP("Menuiserie", "Nouvelle esquisse sur cette face")
_NEW_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Crée une esquisse rattachée à la face choisie de la pièce, vide, et l'ouvre pour la "
    "dessiner. Le contour fermé sera découpé ; un contour dans un autre est un îlot de matière.",
)
_EDIT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier l'esquisse")
_DATUMS: Final = QT_TRANSLATE_NOOP("Menuiserie", "Cotes nommées de l'esquisse :")
_NO_DATUMS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Donnez un nom à une cote de l'esquisse (contrainte pilotante) pour la régler ici.",
)
_FACE_NOTE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse doit être parallèle à une face de la pièce ; la face est déduite de sa position.",
)
_UNITS: Final = {DatumKind.LENGTH: "mm", DatumKind.ANGLE: "deg"}


class SketchHooks(NamedTuple):
    """Rappels du panneau : esquisse choisie (nom d'objet, vide : aucune), « Nouvelle esquisse »,
    « Modifier l'esquisse », cote nommée réglée (nom, valeur en mm ou degrés)."""

    pick: Callable[[str], None]
    new: Callable[[], None]
    edit: Callable[[], None]
    datum: Callable[[str, float], None]


class _DatumRow:
    """Une cote nommée : libellé et champ ; ``on_change`` reçoit (nom, valeur) à chaque saisie."""

    def __init__(self, datum: SketchDatum, on_change: Callable[[str, float], None]) -> None:
        self.name = datum.name
        self.kind = datum.kind
        self._on_change = on_change
        self.busy = False
        self.label = QtGui.QLabel(datum.name)
        self.editor = quantity(f"datum_{datum.name}", _UNITS[datum.kind], -MAX_SIZE_MM, MAX_SIZE_MM)
        connect(self.editor, "valueChanged(double)", weak_callback(self.changed))

    def changed(self) -> None:
        """Saisie finie : le panneau règle la cote (sauf pendant un remplissage)."""
        if not self.busy:
            self._on_change(self.name, float(self.editor.property("rawValue")))

    def write(self, value: float) -> None:
        """Champ rempli sans prévenir le panneau."""
        self.busy = True
        try:
            self.editor.setProperty("rawValue", value)
        finally:
            self.busy = False


class SketchBox:
    """Rubrique « Esquisse » : liste des esquisses, boutons et cotes nommées."""

    def __init__(self, hooks: SketchHooks) -> None:
        self._hooks = SketchHooks(*(weak_method(hook) for hook in hooks))
        self._rows: dict[str, _DatumRow] = {}
        self._busy = False
        self.box = QtGui.QGroupBox(translated(_TITLE))
        self.box.setObjectName("sketchBox")
        self._grid = QtGui.QGridLayout(self.box)
        self._grid.setColumnStretch(1, 1)
        self.sketch = QtGui.QComboBox()
        self.sketch.setObjectName("sketch")
        self.sketch.setSizeAdjustPolicy(
            QtGui.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.sketch.setMinimumContentsLength(8)
        connect(self.sketch, "currentIndexChanged(int)", weak_callback(self._picked))
        self._grid.addWidget(self.sketch, 0, 0, 1, 2)
        self.new = QtGui.QPushButton(translated(_NEW))
        self.new.setObjectName("newSketch")
        self.new.setToolTip(translated(_NEW_TIP))
        connect(self.new, "clicked()", weak_callback(self._hooks.new))
        self._grid.addWidget(self.new, 1, 0, 1, 2)
        self.edit = QtGui.QPushButton(translated(_EDIT))
        self.edit.setObjectName("editSketch")
        connect(self.edit, "clicked()", weak_callback(self._hooks.edit))
        self._grid.addWidget(self.edit, 2, 0, 1, 2)
        self.note = QtGui.QLabel()
        self.note.setObjectName("sketchNote")
        self.note.setWordWrap(True)
        self.note.setEnabled(False)
        self._grid.addWidget(self.note, 3, 0, 1, 2)

    def _picked(self) -> None:
        if not self._busy:
            self._hooks.pick(str(self.sketch.currentData() or ""))

    def show(
        self,
        sketches: Sequence[tuple[str, str]],
        current: str,
        datums: Sequence[SketchDatum],
    ) -> None:
        """Rubrique remplie : ``sketches`` (nom d'objet, libellé) du document, l'esquisse
        ``current`` (nom, vide : aucune) et ses cotes nommées ``datums``. Sans prévenir le
        panneau."""
        self._busy = True
        try:
            self.sketch.clear()
            self.sketch.addItem(translated(_NONE), "")
            for name, label in sketches:
                self.sketch.addItem(label, name)
            self.sketch.setCurrentIndex(max(self.sketch.findData(current), 0))
        finally:
            self._busy = False
        self.edit.setEnabled(bool(current))
        self._show_datums(datums)
        hint = _NO_DATUMS if current and not datums else _DATUMS if datums else _FACE_NOTE
        self.note.setText(translated(hint))

    def _show_datums(self, datums: Sequence[SketchDatum]) -> None:
        """Une ligne par cote nommée (créée à la demande, jamais détruite : masquée si elle ne
        sert plus)."""
        wanted = {datum.name for datum in datums}
        for name, row in self._rows.items():
            visible = name in wanted
            row.label.setVisible(visible)
            row.editor.setVisible(visible)
        for index, datum in enumerate(datums):
            if datum.name not in self._rows:
                self._rows[datum.name] = _DatumRow(datum, self._hooks.datum)
            row = self._rows[datum.name]
            self._grid.addWidget(row.label, 4 + index, 0)
            self._grid.addWidget(row.editor, 4 + index, 1)
            row.write(datum.value)
