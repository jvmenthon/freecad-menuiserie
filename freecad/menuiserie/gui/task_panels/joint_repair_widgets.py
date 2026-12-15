# SPDX-License-Identifier: LGPL-2.1-or-later
"""Widgets du panneau « Réparer les assemblages » (ADR 0074, maquettes A et B) : règle de
boucle, liste des actions à cocher et lignes de conflit (raison en rouge et liste déroulante de
solutions).

Les widgets ne touchent jamais le document : chaque choix est remis au panneau
(:mod:`freecad.menuiserie.gui.task_panels.joint_repair`). Ils sont créés une fois et réutilisés,
jamais détruits (un signal émis pendant la destruction d'un formulaire fait planter FreeCAD).
Noms d'objets Qt, contrat avec les vérifications : ``keepOutside``, ``keepInside``,
``actionsList``, ``conflictText_<n>`` et ``conflictSolution_<n>``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Final
from weakref import WeakMethod, ref

from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_model import (
    SOLUTION_LABELS,
    RepairConflict,
    SolutionKind,
)
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback
from freecad.menuiserie.gui.task_panels.furniture_widgets import message_label
from freecad.menuiserie.kit.resolve import LoopPolicy

__all__ = [
    "ConflictRow",
    "PolicyRadios",
    "actions_list",
    "bold_label",
    "fill_actions",
    "section_title",
]

POLICY_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Règle à appliquer")
_POLICY_LABELS: Final = {
    LoopPolicy.KEEP_OUTSIDE: QT_TRANSLATE_NOOP("Menuiserie", "Garder les cotes extérieures"),
    LoopPolicy.KEEP_INSIDE: QT_TRANSLATE_NOOP("Menuiserie", "Garder l'intérieur"),
}
_POLICY_TIPS: Final = {
    LoopPolicy.KEEP_OUTSIDE: QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Les cotes extérieures de l'ensemble ne changent pas : les pièces retenues de part et "
        "d'autre s'ajustent à l'intérieur.",
    ),
    LoopPolicy.KEEP_INSIDE: QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Les cotes de l'intérieur ne changent pas : l'ensemble grandit ou rétrécit à l'extérieur.",
    ),
}
_POLICY_NAMES: Final = {
    LoopPolicy.KEEP_OUTSIDE: "keepOutside",
    LoopPolicy.KEEP_INSIDE: "keepInside",
}
_SOLUTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Solution :")
_ACTION_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Décochez pour ne pas appliquer cette action : l'assemblage concerné reste défait.",
)
_TITLE_STYLE: Final = "font-weight: bold;"
_CONFLICT_TITLE_STYLE: Final = "font-weight: bold; color: #c0392b;"


def bold_label(name: str, text: str, *, conflict: bool = False) -> Widget:
    """Titre de section en gras (rouge pour les conflits)."""
    label = QtGui.QLabel(text)
    label.setObjectName(name)
    label.setStyleSheet(_CONFLICT_TITLE_STYLE if conflict else _TITLE_STYLE)
    return label


def section_title(name: str, template: str) -> Widget:
    """Titre de section dont le texte est le gabarit traduisible ``template``."""
    return bold_label(name, translated(template))


class PolicyRadios:
    """Deux boutons radio, aucun coché au départ : l'utilisateur choisit la règle des pièces
    retenues de part et d'autre (jv, 2026-11-29). ``on_chosen`` reçoit la règle cliquée ; la
    méthode est gardée par une référence faible (pas de cycle panneau ↔ widgets)."""

    def __init__(self, layout: Widget, on_chosen: Callable[[LoopPolicy], None]) -> None:
        self.title = section_title("repairPolicyTitle", POLICY_TITLE)
        layout.addWidget(self.title)
        self.buttons: dict[LoopPolicy, Widget] = {}
        self._on_chosen = _weak_policy_callback(on_chosen)
        for policy, label in _POLICY_LABELS.items():
            radio = QtGui.QRadioButton(translated(label))
            radio.setObjectName(_POLICY_NAMES[policy])
            radio.setToolTip(translated(_POLICY_TIPS[policy]))
            connect(radio, "clicked()", _clicked(self, policy))
            layout.addWidget(radio)
            self.buttons[policy] = radio

    def set_visible(self, visible: bool) -> None:
        """Titre et boutons affichés seulement si un choix est requis."""
        self.title.setVisible(visible)
        for radio in self.buttons.values():
            radio.setVisible(visible)

    def chosen(self, policy: LoopPolicy) -> None:
        """Bouton ``policy`` cliqué."""
        self._on_chosen(policy)


def _clicked(radios: PolicyRadios, policy: LoopPolicy) -> Callable[[], None]:
    """Rappel du bouton ``policy`` qui ne garde pas ``radios`` en vie (pas de cycle Qt ↔ Python)."""
    target = ref(radios)

    def call() -> None:
        current = target()
        if current is not None:
            current.chosen(policy)

    return call


def _weak_policy_callback(callback: Callable[[LoopPolicy], None]) -> Callable[[LoopPolicy], None]:
    """``callback`` (méthode du panneau) sans la garder en vie, comme
    :func:`~freecad.menuiserie.gui.task_panels.base.weak_callback` pour un rappel qui reçoit la
    règle choisie."""
    target = WeakMethod(callback)

    def call(policy: LoopPolicy) -> None:
        method = target()
        if method is not None:
            method(policy)

    return call


def fill_actions(box: Widget, rows: Iterable[tuple[str, bool]]) -> None:
    """Liste des actions, remplacée à chaque aperçu : une case par action (jv, 2026-12-02,
    maquette B), cochée si l'action est appliquée ; une action décochée est grisée. Sans signal
    ``itemChanged`` pendant le remplissage."""
    blocked = box.blockSignals(True)
    try:
        box.clear()
        off = QtGui.QBrush(box.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.Text))
        for text, applied in rows:
            item = QtGui.QListWidgetItem(text)
            item.setToolTip(translated(_ACTION_TIP))
            item.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.Checked if applied else QtCore.Qt.Unchecked)
            if not applied:
                item.setForeground(off)
            box.addItem(item)
    finally:
        box.blockSignals(blocked)


def actions_list(on_toggled: Callable[[], None]) -> Widget:
    """Liste des actions à cocher, sans sélection, aux lignes à la ligne ; ``on_toggled`` (méthode
    du panneau, référence faible) est appelée quand une case change (toutes sont alors relues)."""
    box = QtGui.QListWidget()
    box.setObjectName("actionsList")
    toggled = weak_callback(on_toggled)
    connect(box, "itemChanged(QListWidgetItem*)", lambda _item: toggled())
    box.setSelectionMode(QtGui.QAbstractItemView.NoSelection)
    box.setWordWrap(True)
    box.setMinimumHeight(90)
    return box


class ConflictRow:
    """Un conflit : sa raison en rouge et la liste déroulante de ses solutions (« Laisser défait »
    d'abord, choisi par défaut). ``on_change`` (méthode du panneau, référence faible) est appelée
    quand l'utilisateur choisit une autre solution."""

    def __init__(self, layout: Widget, index: int, on_change: Callable[[], None]) -> None:
        self.conflict: RepairConflict | None = None
        self.frame = QtGui.QWidget()
        self.frame.setObjectName(f"conflictRow_{index}")
        column = QtGui.QVBoxLayout(self.frame)
        column.setContentsMargins(0, 0, 0, 4)
        self.text = message_label(f"conflictText_{index}", error=True)
        line = QtGui.QHBoxLayout()
        line.addWidget(QtGui.QLabel(translated(_SOLUTION)))
        self.combo = QtGui.QComboBox()
        self.combo.setObjectName(f"conflictSolution_{index}")
        line.addWidget(self.combo, 1)
        column.addWidget(self.text)
        column.addLayout(line)
        layout.addWidget(self.frame)
        self.frame.setVisible(False)
        self.on_change = weak_callback(on_change)
        connect(self.combo, "currentIndexChanged(int)", self._changed)
        self.silent = False

    def _changed(self, _index: int) -> None:
        if not self.silent:
            self.on_change()

    def show_conflict(self, conflict: RepairConflict, chosen: SolutionKind) -> None:
        """Le conflit ``conflict`` avec la solution ``chosen`` (absente : « Laisser défait »)."""
        self.silent = True
        try:
            self.conflict = conflict
            self.text.setText(conflict.text)
            self.combo.clear()
            for solution in conflict.solutions:
                self.combo.addItem(translated(SOLUTION_LABELS[solution]), solution.value)
            known = chosen in conflict.solutions
            self.combo.setCurrentIndex(conflict.solutions.index(chosen) if known else 0)
            self.frame.setVisible(True)
        finally:
            self.silent = False

    def hide(self) -> None:
        """Ligne masquée (plus de conflit à cette place)."""
        self.conflict = None
        self.frame.setVisible(False)

    @property
    def chosen(self) -> SolutionKind:
        """Solution choisie dans la liste (« Laisser défait » si la ligne est vide)."""
        value = self.combo.currentData() if self.conflict is not None else None
        return SolutionKind(value) if value else SolutionKind.LEAVE
