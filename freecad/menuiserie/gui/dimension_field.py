# SPDX-License-Identifier: LGPL-2.1-or-later
"""Saisie d'une cote dans la vue 3D : champ posé sur son étiquette et lecture de la longueur
tapée (poignées de forme de Percer/Découper, ADR 0083)."""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable

import FreeCAD as App
from PySide import QtCore, QtGui

__all__ = ["ValueField", "parse_length"]


def parse_length(text: str) -> float | None:
    """Longueur tapée en mm (« 25 », « 25,5 », « 2.5 cm ») ; ``None`` si illisible."""
    cleaned = text.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        value = float(cleaned)
    except ValueError:
        try:
            value = float(App.Units.Quantity(cleaned).getValueAs("mm"))
        except Exception:  # pylint: disable=broad-exception-caught  # erreur d'analyse FreeCAD
            return None
    return value if math.isfinite(value) else None


class ValueField(QtGui.QLineEdit):  # type: ignore[misc]
    """Champ de saisie d'une cote, posé dans la vue 3D : Entrée applique, Échap ou la perte du
    focus ferme sans rien changer."""

    def __init__(self, parent: QtGui.QWidget, apply: Callable[[str], None]) -> None:
        super().__init__(parent)
        self.setObjectName("shapeDimensionField")
        self.setFixedWidth(96)
        self._apply = apply
        self.returnPressed.connect(self._entered)

    def _entered(self) -> None:
        self._apply(self.text())

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        """Échap ferme le champ sans rien changer."""
        if event.key() == QtCore.Qt.Key_Escape:
            self.close_field()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event: QtGui.QFocusEvent) -> None:
        """Le focus part ailleurs : le champ se ferme."""
        super().focusOutEvent(event)
        QtCore.QTimer.singleShot(0, self.close_field)

    def close_field(self) -> None:
        """Champ masqué puis détruit (sans effet s'il l'est déjà)."""
        with contextlib.suppress(RuntimeError):  # objet Qt déjà détruit
            self.hide()
            self.deleteLater()
