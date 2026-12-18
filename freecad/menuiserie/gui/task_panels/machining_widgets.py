# SPDX-License-Identifier: LGPL-2.1-or-later
"""Petits widgets du panneau « Percer » et « Découper » : la liste de sommets, la légende grise
d'une cote relative et le cadenas qui libère une cote fixée (lot C-b de l'issue #317, ADR 0088).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.drag.badges import lock_icon
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["LockButton", "PointsEdit", "UnlockCallback", "relative_label"]

UnlockCallback = Callable[[str], None]  # cadenas cliqué : nom de la cote à libérer
_LOCK_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Cote fixée : cliquer pour la libérer")


class PointsEdit(QtGui.QPlainTextEdit):  # type: ignore[misc]
    """Liste de sommets, un par ligne ; appliquée quand le champ perd le focus (pas à chaque
    touche : une ligne à moitié saisie est refusée)."""

    def __init__(self, on_finished: Callable[[], None]) -> None:
        super().__init__()
        self._on_finished = on_finished

    def focusOutEvent(self, event: Any) -> None:
        """Saisie terminée : les sommets sont appliqués."""
        super().focusOutEvent(event)
        self._on_finished()


def relative_label() -> QtGui.QLabel:
    """Petite ligne grise sous un champ de cote relative (« = 1/3 de la longueur »), vide et
    masquée par défaut."""
    label = QtGui.QLabel()
    label.setEnabled(False)
    label.setWordWrap(True)
    label.setVisible(False)
    return label


class LockButton:
    """Petit cadenas fermé, bouton plat à droite du champ de la cote ``prop`` : il n'est visible
    que si la cote est fixée ; un clic rappelle ``on_unlock(prop)`` (objet Qt ``lock_<prop>``)."""

    def __init__(self, prop: str, on_unlock: UnlockCallback | None = None) -> None:
        self.prop = prop
        self._on_unlock = None if on_unlock is None else weak_method(on_unlock)
        self.widget = QtGui.QToolButton()
        self.widget.setObjectName(f"lock_{prop}")
        self.widget.setAutoRaise(True)
        self.widget.setIcon(lock_icon())
        self.widget.setToolTip(translated(_LOCK_TIP))
        self.widget.setVisible(False)
        connect(self.widget, "clicked()", weak_callback(self._clicked))

    def _clicked(self) -> None:
        if self._on_unlock is not None:
            self._on_unlock(self.prop)
