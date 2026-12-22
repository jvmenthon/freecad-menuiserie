# SPDX-License-Identifier: LGPL-2.1-or-later
"""Petits widgets du panneau « Percer » et « Découper » : la liste de sommets, la légende grise
d'une cote relative et le cadenas qui libère une cote fixée ou fixe une cote libre (lot C-b de
l'issue #317, ADR 0088).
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
_OPEN_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Cote libre : cliquer pour la fixer à sa valeur")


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
    """Petit cadenas, bouton plat à droite du champ de la cote ``prop`` (objet Qt ``lock_<prop>``) :
    fermé si la cote est fixée (un clic la libère : ``on_unlock(prop)``), ouvert et estompé si elle
    est libre (un clic la fixe à sa valeur : ``on_fix(prop)``), fermé et inactif si elle est
    calculée (son infobulle dit pourquoi), masqué si elle ne compte pas (maquette C de jv, #317)."""

    def __init__(
        self,
        prop: str,
        on_unlock: UnlockCallback | None = None,
        on_fix: UnlockCallback | None = None,
    ) -> None:
        self.prop = prop
        self._on_unlock = None if on_unlock is None else weak_method(on_unlock)
        self._on_fix = None if on_fix is None else weak_method(on_fix)
        self._fixed = self._computed = False
        self.widget = QtGui.QToolButton()
        self.widget.setObjectName(f"lock_{prop}")
        self.widget.setAutoRaise(True)
        self.widget.setVisible(False)
        self.show(True, False, False)
        connect(self.widget, "clicked()", weak_callback(self._clicked))

    def show(self, fixed: bool, free: bool, shown: bool = True, tip: str | None = None) -> None:
        """Cadenas fermé (``fixed``) ou ouvert (``free``), montré si ``shown`` ; ``tip`` (cote
        calculée) : fermé, inactif, avec cette infobulle. Aucun des trois : masqué."""
        computed = tip is not None
        self._fixed, self._computed = fixed, computed
        self.widget.setIcon(lock_icon(opened=not (fixed or computed)))
        usual = translated(_LOCK_TIP if fixed else _OPEN_TIP)
        self.widget.setToolTip(usual if tip is None else tip)
        self.widget.setEnabled(not computed)
        self.widget.setVisible(shown and (fixed or free or computed))

    def _clicked(self) -> None:
        if self._computed:
            return
        callback = self._on_unlock if self._fixed else self._on_fix
        if callback is not None:
            callback(self.prop)
