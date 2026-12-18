# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formulaire du panneau « Contour » (spécification § 5 ter, lot U-g, maquette C de jv) : le point
actif du contour, sa position ancrée sur u (« le long ») et sur v (« en travers »), chacune par une
référence (début, milieu, fin) et une valeur, son rayon d'arrondi, puis l'aide des gestes.

Le formulaire ne touche jamais le document : il montre le point que lui donne le panneau, lit les
champs et prévient le panneau (``on_change``). Noms d'objets Qt pour les vérifications d'interface :
``ContourTaskPanel`` (le formulaire), ``pointBox`` (le cadre « Point N »), ``reference_U`` et
``offset_U`` (``V`` de même), ``radius``, ``helpLabel``, ``messageLabel``.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from typing import Final

from PySide import QtGui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import MAX_OFFSET_MM, MAX_SIZE_MM, Anchor, ContourPoint
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.error_label import error_label
from freecad.menuiserie.gui.task_panels.machining_fields import quantity
from freecad.menuiserie.gui.task_panels.machining_widgets import LockButton, UnlockCallback

__all__ = ["FORM_NAME", "TITLE", "ContourForm", "Reading"]

FORM_NAME: Final = "ContourTaskPanel"
TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Contour — {label}")
_POINT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Point {number}")
_ALONG_U: Final = QT_TRANSLATE_NOOP("Menuiserie", "Longueur")
_ALONG_V: Final = QT_TRANSLATE_NOOP("Menuiserie", "Largeur")
_RADIUS: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rayon")
_RADIUS_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Rayon d'arrondi de ce sommet (0 : angle vif)."
)
_REFERENCE_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le décalage se mesure depuis le début, le milieu ou la fin de la face : « 30 mm de la fin » "
    "reste vrai quand la pièce s'allonge.",
)
_HELP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Glisser un point : le déplacer. Double-clic sur une arête : ajouter un point. Suppr : "
    "retirer le point. Échap : annuler le geste.",
)
REFERENCES: Final = (
    (Anchor.START, QT_TRANSLATE_NOOP("Menuiserie", "Début")),
    (Anchor.CENTER, QT_TRANSLATE_NOOP("Menuiserie", "Milieu")),
    (Anchor.END, QT_TRANSLATE_NOOP("Menuiserie", "Fin")),
)
Reading = tuple[Anchor, float, Anchor, float, float]  # références, décalages et rayon saisis


class ContourForm:
    """Widgets du panneau. ``on_change`` est rappelé à chaque saisie finie d'un champ."""

    def __init__(
        self, label: str, on_change: Callable[[], None], on_unlock: UnlockCallback | None = None
    ) -> None:
        self._changed = weak_callback(on_change)
        self._busy = False
        self.widget = QtGui.QWidget()
        self.widget.setObjectName(FORM_NAME)
        self.widget.setWindowTitle(translated(TITLE, {"label": label}))
        self.widget.setWindowIcon(QtGui.QIcon(icon_path("Menuiserie_Cutout.svg")))
        layout = QtGui.QVBoxLayout(self.widget)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)
        self.box = QtGui.QGroupBox()
        self.box.setObjectName("pointBox")
        grid = QtGui.QGridLayout(self.box)
        grid.setColumnStretch(2, 1)
        self.references: list[QtGui.QComboBox] = []
        self.offsets: list[QtGui.QWidget] = []
        self.locks: list[LockButton] = []  # cadenas des cotes fixées du point actif
        for row, caption in enumerate((_ALONG_U, _ALONG_V)):
            axis = "UV"[row]
            reference = QtGui.QComboBox()
            reference.setObjectName(f"reference_{axis}")
            reference.setToolTip(translated(_REFERENCE_TIP))
            for anchor, text in REFERENCES:
                reference.addItem(translated(text), anchor.value)
            offset = quantity(f"offset_{axis}", "mm", -MAX_OFFSET_MM, MAX_OFFSET_MM)
            connect(reference, "currentIndexChanged(int)", weak_callback(self._edited))
            connect(offset, "valueChanged(double)", weak_callback(self._edited))
            grid.addWidget(QtGui.QLabel(translated(caption)), row, 0)
            grid.addWidget(reference, row, 1)
            grid.addWidget(offset, row, 2)
            self.locks.append(LockButton(axis, on_unlock))
            grid.addWidget(self.locks[row].widget, row, 3)
            self.references.append(reference)
            self.offsets.append(offset)
        self.radius = quantity("radius", "mm", 0.0, MAX_SIZE_MM)
        self.radius.setToolTip(translated(_RADIUS_TIP))
        connect(self.radius, "valueChanged(double)", weak_callback(self._edited))
        grid.addWidget(QtGui.QLabel(translated(_RADIUS)), 2, 0)
        grid.addWidget(self.radius, 2, 1, 1, 2)
        layout.addWidget(self.box)
        hint = QtGui.QLabel(translated(_HELP))
        hint.setObjectName("helpLabel")
        hint.setWordWrap(True)
        hint.setEnabled(False)
        layout.addWidget(hint)
        self.message = error_label()
        layout.addWidget(self.message)
        layout.addStretch(1)

    def _edited(self) -> None:
        if not self._busy:
            self._changed()

    def show_point(self, number: int, point: ContourPoint) -> None:
        """Champs remplis d'après le point ``point`` (le ``number``-ième, à partir de 1), sans
        alerter le panneau."""
        self._busy = True
        try:
            self.box.setTitle(translated(_POINT, {"number": str(number)}))
            for axis, anchored in enumerate((point.u, point.v)):
                self.references[axis].setCurrentIndex(
                    max(self.references[axis].findData(anchored.reference.value), 0)
                )
                self.offsets[axis].setProperty("rawValue", anchored.offset)
            self.radius.setProperty("rawValue", point.radius)
        finally:
            self._busy = False

    def show_locks(self, fixed: Collection[int]) -> None:
        """Cadenas montrés à droite des cotes fixées du point actif (``fixed`` : 0 pour u, 1 pour
        v)."""
        for axis, lock in enumerate(self.locks):
            lock.widget.setVisible(axis in fixed)

    def read(self) -> Reading:
        """Références, décalages (mm) et rayon (mm) saisis."""
        u_ref, v_ref = (Anchor(str(combo.currentData())) for combo in self.references)
        u_offset, v_offset = (float(field.property("rawValue")) for field in self.offsets)
        return u_ref, u_offset, v_ref, v_offset, float(self.radius.property("rawValue"))

    def focus_offset(self, axis: int) -> None:
        """Le champ du décalage sur ``axis`` (0 : u, 1 : v) reçoit le focus, sa valeur
        sélectionnée : on tape la nouvelle cote."""
        field = self.offsets[axis]
        field.setFocus()
        editor = field.lineEdit() if hasattr(field, "lineEdit") else None
        if editor is not None:
            editor.selectAll()

    def show_message(self, text: str) -> None:
        """Message d'un refus (vide : effacé)."""
        self.message.setText(text)
