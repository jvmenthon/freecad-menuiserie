# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôle d'une cote qui peut se référer à une autre pièce ou à un ensemble (spécification § 5 bis
et § 7, lot U-b2) : le bouton ⌖ (désigner la cible dans la vue 3D), le bouton ✕ (détacher) et la
légende « = <pièce> : début / milieu / fin (+ décalage) » ou « = <pièce> : taille (+ jeu) ».

Noms d'objets Qt pour les vérifications d'interface : ``ref_<cote>`` (⌖), ``unref_<cote>`` (✕) et
``refcaption_<cote>`` (légende). ✕ prend la place de ⌖ tant que la cote est référencée.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from PySide import QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Anchor, Slot, offset_text
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import Widget, connect, weak_callback
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = ["ReferenceControl", "ReferenceView", "reference_caption"]

_PICK: Final = "⌖"
_DETACH: Final = "✕"
_PICK_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Se référer à une autre pièce : cliquez une face, une pièce ou un ensemble dans la vue 3D "
    "(Alt + clic : l'ensemble de la pièce).",
)
_PICKING_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cliquez une face, une pièce ou un ensemble dans la vue 3D (Alt + clic : l'ensemble).",
)
_DETACH_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Détacher : la cote reprend la valeur saisie.")
_CAPTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {piece} : {what}{offset}")
_LOST_CAPTION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "= {piece} : {what}{offset} (référence perdue : dernière valeur gardée)"
)
_LOST_PIECE: Final = QT_TRANSLATE_NOOP("Menuiserie", "pièce supprimée")
_SIZE_WORD: Final = QT_TRANSLATE_NOOP("Menuiserie", "taille")
_ANCHOR_WORDS: Final = {
    Anchor.START.value: QT_TRANSLATE_NOOP("Menuiserie", "début"),
    Anchor.CENTER.value: QT_TRANSLATE_NOOP("Menuiserie", "milieu"),
    Anchor.END.value: QT_TRANSLATE_NOOP("Menuiserie", "fin"),
}
_STYLE_LOST: Final = "color: #c0392b;"


@dataclass(frozen=True)
class ReferenceView:
    """Référence d'une cote telle que le panneau la montre : nom de la pièce ou de l'ensemble (vide
    si elle n'existe plus) et si la référence est perdue (dernière valeur gardée)."""

    piece: str
    lost: bool = False


def reference_caption(slot: Slot, view: ReferenceView, anchor: str, amount: float) -> str:
    """Légende d'une cote référencée : « = Étagère : milieu + 5 mm » pour une position (``anchor``
    : référence choisie, ``amount`` : décalage), « = Montant : taille + 1 mm » pour une taille
    (``amount`` : jeu)."""
    what = translated(_SIZE_WORD if slot.for_size else _ANCHOR_WORDS[anchor])
    params = {
        "piece": view.piece or translated(_LOST_PIECE),
        "what": what,
        "offset": offset_text(amount),
    }
    return translated(_LOST_CAPTION if view.lost else _CAPTION, params)


class ReferenceControl:
    """⌖, ✕ et légende de la cote de l'emplacement ``slot``. ``on_pick(slot)`` : ⌖ cliqué (désigner,
    ou annuler la désignation en cours) ; ``on_detach(slot)`` : ✕ cliqué."""

    def __init__(
        self,
        slot: Slot,
        name: str,
        on_pick: Callable[[Slot], None],
        on_detach: Callable[[Slot], None],
    ) -> None:
        self.slot = slot
        self._on_pick = weak_method(on_pick)
        self._on_detach = weak_method(on_detach)
        self._available = True
        self.pick = self._button(f"ref_{name}", _PICK, _PICK_TIP)
        self.pick.setCheckable(True)
        self.detach = self._button(f"unref_{name}", _DETACH, _DETACH_TIP)
        self.detach.setVisible(False)
        self.caption = QtGui.QLabel()
        self.caption.setObjectName(f"refcaption_{name}")
        self.caption.setWordWrap(True)
        self.caption.setVisible(False)
        connect(self.pick, "clicked()", weak_callback(self._pick_clicked))
        connect(self.detach, "clicked()", weak_callback(self._detach_clicked))

    def _pick_clicked(self) -> None:
        self._on_pick(self.slot)

    def _detach_clicked(self) -> None:
        self._on_detach(self.slot)

    @staticmethod
    def _button(name: str, text: str, tip: str) -> QtGui.QToolButton:
        button = QtGui.QToolButton()
        button.setObjectName(name)
        button.setText(text)
        button.setToolTip(translated(tip))
        return button

    def widgets(self) -> tuple[Widget, ...]:
        """Boutons (même cellule : ✕ remplace ⌖) puis légende."""
        return self.pick, self.detach, self.caption

    def show_picking(self, picking: bool) -> None:
        """⌖ enfoncé pendant que la vue 3D attend un clic."""
        self.pick.setChecked(picking)
        self.pick.setToolTip(translated(_PICKING_TIP if picking else _PICK_TIP))

    def show_reference(self, text: str, *, lost: bool = False) -> None:
        """Cote référencée (légende ``text``, en rouge si perdue) ou libre (``text`` vide)."""
        self.caption.setText(text)
        self.caption.setStyleSheet(_STYLE_LOST if lost else "")
        self.caption.setToolTip(text)
        self._apply()

    def set_available(self, available: bool) -> None:
        """Contrôle montré ou masqué avec sa cote (un axe ou un champ qui ne sert pas)."""
        self._available = available
        self._apply()

    def _apply(self) -> None:
        referenced = self.referenced
        self.pick.setVisible(self._available and not referenced)
        self.detach.setVisible(self._available and referenced)
        self.caption.setVisible(self._available and referenced)

    @property
    def referenced(self) -> bool:
        """Vrai si la légende d'une référence est affichée."""
        return bool(self.caption.text())
