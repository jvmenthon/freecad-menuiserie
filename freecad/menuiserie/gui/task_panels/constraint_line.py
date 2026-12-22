# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ligne d'état « Entièrement contraint » / « Sous-contraint » en tête des panneaux d'usinage
(spécification « Cotes relatives et contraintes » § 3.2, maquette A, lot C-c de l'issue #317).

Les mots sont ceux du Sketcher. Sous-contraint, le texte est un lien : un clic fait clignoter les
cotes libres dans la vue 3D (``flash``) ; l'info-bulle les liste dans tous les cas, de sorte que
l'information reste lisible si la vue 3D n'est pas là. Information seule : rien ne bloque.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any, Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining.constraint import Constraint
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["ConstraintLine", "dimension_text", "line_html", "summed"]

LINE_NAME: Final = "constraintLine"
_FULLY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Entièrement contraint")
_ONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Sous-contraint : {count} cote libre")
_MANY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Sous-contraint : {count} cotes libres")
_SKETCH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Sous-contraint : esquisse à contraindre")
_TIP_LIST: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cotes libres (la souris les change) : {names}. Cliquer : les voir dans la vue 3D.",
)
_TIP_FULLY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Toutes les cotes sont fixées (cadenas) : tapées, en expression ou référencées."
)
_NAMES: Final = {
    "UOffset": QT_TRANSLATE_NOOP("Menuiserie", "position sur la longueur"),
    "VOffset": QT_TRANSLATE_NOOP("Menuiserie", "position sur la largeur"),
    "ShapeLength": QT_TRANSLATE_NOOP("Menuiserie", "longueur de la forme"),
    "ShapeWidth": QT_TRANSLATE_NOOP("Menuiserie", "largeur de la forme"),
    "ShapeRotation": QT_TRANSLATE_NOOP("Menuiserie", "angle"),
}
_POINT_U: Final = QT_TRANSLATE_NOOP("Menuiserie", "point {number} : longueur")
_POINT_V: Final = QT_TRANSLATE_NOOP("Menuiserie", "point {number} : largeur")
_POINT: Final = re.compile(r"ShapePoints\[(\d+)\]\.([uv])")
_FULLY_STYLE: Final = "color: #2e7d32;"  # vert lisible sur le fond du panneau


def dimension_text(name: str) -> str:
    """Nom lisible (traduit) d'une cote : ``UOffset``, ``ShapePoints[2].u``…"""
    point = _POINT.fullmatch(name)
    if point is not None:
        template = _POINT_U if point.group(2) == "u" else _POINT_V
        return translated(template, {"number": str(int(point.group(1)) + 1)})
    return translated(_NAMES[name]) if name in _NAMES else name


def summed(states: Iterable[Constraint]) -> Constraint:
    """État de plusieurs usinages (un par pièce) : leurs cotes libres, fixées et calculées, sans
    doublon."""
    found = list(states)
    free = tuple(dict.fromkeys(name for state in found for name in state.free))
    fixed = tuple(dict.fromkeys(name for state in found for name in state.fixed))
    computed = tuple(dict.fromkeys(name for state in found for name in state.computed))
    return Constraint(free, fixed, any(state.sketch_loose for state in found), computed)


def line_html(state: Constraint) -> str:
    """Texte de la ligne : lien « Sous-contraint : n cotes libres » ou « Entièrement contraint »."""
    if state.fully:
        return translated(_FULLY)
    if state.count == 0:
        return translated(_SKETCH)
    template = _ONE if state.count == 1 else _MANY
    return f'<a href="free">{translated(template, {"count": str(state.count)})}</a>'


class ConstraintLine:
    """Étiquette nommée ``constraintLine``, posée en tête de ``layout`` ; ``flash`` est rappelé
    au clic sur le lien."""

    def __init__(self, layout: Any, flash: Callable[[], None]) -> None:
        self._flash = weak_method(flash)
        self.label = QtGui.QLabel()
        self.label.setObjectName(LINE_NAME)
        self.label.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        layout.insertWidget(0, self.label)
        connect(self.label, "linkActivated(QString)", weak_callback(self._clicked))

    def _clicked(self) -> None:
        self._flash()

    def show(self, state: Constraint) -> None:
        """Ligne remise d'après ``state`` (vert quand tout est fixé, lien sinon)."""
        self.label.setText(line_html(state))
        self.label.setStyleSheet(_FULLY_STYLE if state.fully else "")
        if state.fully:
            tip = translated(_TIP_FULLY)
        else:
            names = ", ".join(dimension_text(name) for name in state.free)
            tip = translated(_TIP_LIST, {"names": names}) if names else ""
        self.label.setToolTip(tip)
