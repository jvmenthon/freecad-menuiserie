# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formulaire du panneau « Empreinte » (spécification § 5 bis, lot U-i, maquette F de jv) : trois
étapes numérotées dans un seul panneau, ① la pièce à découper, ② les pièces traversantes, ③ les
réglages (jeu, profondeur).

Le formulaire ne touche jamais le document : il montre les noms des pièces, lit le jeu et la
profondeur, et prévient le panneau (``on_change``, ``on_remove``). Noms d'objets Qt pour les
vérifications d'interface : ``FootprintTaskPanel`` (le formulaire), ``hostChip``, ``through_<n>``
(une pastille par pièce traversante, qui la retire), ``gap``, ``depthMode``, ``depth``,
``messageLabel``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Final

from PySide import QtCore, QtGui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import MAX_GAP_MM, MAX_SIZE_MM
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machining_titles import FOOTPRINT_TITLE
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.error_label import error_label
from freecad.menuiserie.gui.task_panels.machining_fields import quantity
from freecad.menuiserie.gui.task_panels.machining_position import PROPOSED_DEPTH_MM
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["FORM_NAME", "TITLE", "FootprintForm"]

FORM_NAME: Final = "FootprintTaskPanel"
TITLE: Final = FOOTPRINT_TITLE
_HOST_STEP: Final = QT_TRANSLATE_NOOP("Menuiserie", "① Pièce à découper")
_THROUGH_STEP: Final = QT_TRANSLATE_NOOP("Menuiserie", "② Pièces traversantes")
_SETTINGS_STEP: Final = QT_TRANSLATE_NOOP("Menuiserie", "③ Réglages")
_HINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cliquez une pièce dans la vue 3D. Ctrl + clic : ajouter une autre pièce traversante.",
)
_REMOVE_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Retirer cette pièce traversante")
_GAP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Jeu")
_GAP_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Jeu laissé tout autour de chaque pièce traversante (0,5 mm par défaut)."
)
_DEPTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Profondeur")
_THROUGH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Débouchant")
_DEEP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Profondeur donnée")
_DEPTH_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Débouchant : la pièce est découpée de part en part. Profondeur donnée : mesurée depuis la "
    "face de la pièce du côté de la pièce traversante.",
)
_CHECK: Final = "✓"
_CROSS: Final = "✕"
_HOST_CHIP: Final = "color: #1b5e96; background: #e3f0fa; border: 1px solid #1b5e96;"
_THROUGH_CHIP: Final = "color: #9a4b00; background: #fdeedb; border: 1px solid #d9822b;"
_CHIP_SHAPE: Final = "border-radius: 10px; padding: 2px 8px;"
_THROUGH_MODE: Final = "through"
_DEEP_MODE: Final = "deep"


def _step_box(layout: QtGui.QVBoxLayout, title: str) -> QtGui.QVBoxLayout:
    """Cadre d'une étape numérotée ; renvoie la disposition de son contenu."""
    box = QtGui.QGroupBox(translated(title))
    inner = QtGui.QVBoxLayout(box)
    inner.setContentsMargins(6, 4, 6, 6)
    layout.addWidget(box)
    return inner


class FootprintForm:
    """Widgets du panneau. ``on_change`` est rappelé à chaque saisie finie du jeu ou de la
    profondeur ; ``on_remove(rang)`` quand une pastille de pièce traversante est cliquée."""

    def __init__(
        self,
        host: str,
        gap: float,
        depth: float,
        on_change: Callable[[], None],
        on_remove: Callable[[int], None],
    ) -> None:
        self._on_remove = weak_method(on_remove)
        self._changed = weak_callback(on_change)
        self._busy = False
        self.widget = QtGui.QWidget()
        self.widget.setObjectName(FORM_NAME)
        self.widget.setWindowTitle(translated(TITLE))
        self.widget.setWindowIcon(QtGui.QIcon(icon_path("Menuiserie_Footprint.svg")))
        layout = QtGui.QVBoxLayout(self.widget)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)
        self._host_step(layout, host)
        self._through_step(layout)
        self._settings_step(layout, gap, depth)
        self.message = error_label()
        layout.addWidget(self.message)
        layout.addStretch(1)

    # --- Construction ---------------------------------------------------------------------

    @staticmethod
    def _chip(name: str, text: str, style: str) -> QtGui.QToolButton:
        chip = QtGui.QToolButton()
        chip.setObjectName(name)
        chip.setText(text)
        chip.setStyleSheet(f"QToolButton {{ {style} {_CHIP_SHAPE} }}")
        return chip

    def _host_step(self, layout: QtGui.QVBoxLayout, host: str) -> None:
        inner = _step_box(layout, _HOST_STEP)
        row = QtGui.QHBoxLayout()
        self.host = self._chip("hostChip", f"{host} {_CHECK}", _HOST_CHIP)
        self.host.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(self.host)
        row.addStretch(1)
        inner.addLayout(row)

    def _through_step(self, layout: QtGui.QVBoxLayout) -> None:
        inner = _step_box(layout, _THROUGH_STEP)
        self._chips = QtGui.QHBoxLayout()
        self._chips.addStretch(1)
        inner.addLayout(self._chips)
        hint = QtGui.QLabel(translated(_HINT))
        hint.setWordWrap(True)
        hint.setEnabled(False)
        inner.addWidget(hint)

    def _settings_step(self, layout: QtGui.QVBoxLayout, gap: float, depth: float) -> None:
        inner = _step_box(layout, _SETTINGS_STEP)
        grid = QtGui.QGridLayout()
        grid.setColumnStretch(1, 1)
        self.gap = quantity("gap", "mm", 0.0, MAX_GAP_MM)
        self.gap.setToolTip(translated(_GAP_TIP))
        self.mode = QtGui.QComboBox()
        self.mode.setObjectName("depthMode")
        self.mode.setToolTip(translated(_DEPTH_TIP))
        self.mode.addItem(translated(_THROUGH), _THROUGH_MODE)
        self.mode.addItem(translated(_DEEP), _DEEP_MODE)
        self.depth = quantity("depth", "mm", 0.0, MAX_SIZE_MM)
        grid.addWidget(QtGui.QLabel(translated(_GAP)), 0, 0)
        grid.addWidget(self.gap, 0, 1)
        grid.addWidget(QtGui.QLabel(translated(_DEPTH)), 1, 0)
        grid.addWidget(self.mode, 1, 1)
        grid.addWidget(self.depth, 2, 1)
        inner.addLayout(grid)
        self.write(gap, depth)
        connect(self.gap, "valueChanged(double)", self._changed)
        connect(self.depth, "valueChanged(double)", self._changed)
        connect(self.mode, "currentIndexChanged(int)", weak_callback(self._mode_chosen))

    def _mode_chosen(self) -> None:
        """« Profondeur donnée » choisie : le champ s'active avec une profondeur proposée s'il est
        à 0 (0 voudrait dire « débouchant »)."""
        deep = self.mode.currentData() == _DEEP_MODE
        self.depth.setEnabled(deep)
        if deep and float(self.depth.property("rawValue")) <= 0.0:
            self.depth.setProperty("rawValue", PROPOSED_DEPTH_MM)
        if not self._busy:
            self._changed()

    # --- Valeurs --------------------------------------------------------------------------

    def read(self) -> tuple[float, float]:
        """Jeu et profondeur saisis en mm (profondeur 0 : débouchant)."""
        depth = 0.0 if self.mode.currentData() == _THROUGH_MODE else self.depth.property("rawValue")
        return float(self.gap.property("rawValue")), float(depth)

    def write(self, gap: float, depth: float) -> None:
        """Champs remplis d'après ``gap`` et ``depth`` (0 : débouchant), sans alerter le panneau."""
        self._busy = True
        try:
            self.gap.setProperty("rawValue", gap)
            self.depth.setProperty("rawValue", depth if depth > 0 else PROPOSED_DEPTH_MM)
            self.mode.setCurrentIndex(
                self.mode.findData(_DEEP_MODE if depth > 0 else _THROUGH_MODE)
            )
            self.depth.setEnabled(depth > 0)
        finally:
            self._busy = False

    def show_through(self, names: Sequence[str]) -> None:
        """Une pastille par pièce traversante ; un clic la retire."""
        while self._chips.count() > 1:  # la dernière place est celle de l'étirement
            item = self._chips.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)  # sorti du panneau tout de suite (deleteLater est différé)
                widget.deleteLater()
        for rank, name in enumerate(names):
            chip = self._chip(f"through_{rank}", f"{name} {_CROSS}", _THROUGH_CHIP)
            chip.setToolTip(translated(_REMOVE_TIP))
            connect(chip, "clicked()", self._removal(rank))
            self._chips.insertWidget(rank, chip)

    def _removal(self, rank: int) -> Callable[[], None]:
        """Rappel de la pastille ``rank`` ; il ne garde pas le formulaire en vie."""
        on_remove = self._on_remove
        return lambda: on_remove(rank)

    def show_message(self, text: str) -> None:
        """Message d'un refus, vide pour l'effacer."""
        self.message.setText(text)
