# SPDX-License-Identifier: LGPL-2.1-or-later
"""Placement et partage de l'esquisse d'une découpe dans le panneau « Découper » (spécification
« Esquisse sur chaque pièce » § 2, maquette A, ADR 0089) : la rubrique « Placement de l'esquisse »
(deux boutons radio), le bandeau « Esquisse partagée » et le texte de la liste des esquisses.

Noms d'objets Qt pour les vérifications d'interface : ``placementBox``, ``sketchPlacementDrawn``,
``sketchPlacementPart``, ``sketchMirror`` (ligne de miroir), ``sketchShare`` (bandeau) ; le bouton
« Rendre indépendante » (``sketchIndependent``) est dans la rubrique « Esquisse ».
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import escape
from typing import Final

from PySide import QtCore, QtGui

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining.sketch_pose import SketchPlacement
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.task_panels.base import connect, weak_callback
from freecad.menuiserie.gui.task_panels.weak_method import weak_method

__all__ = [
    "MAX_NAMED_PIECES",
    "PlacementBox",
    "ShareBanner",
    "SketchShare",
    "list_label",
    "share_text",
]

MAX_NAMED_PIECES: Final = 3  # pièces nommées dans le bandeau ; les suivantes sont comptées
_PLACEMENT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Placement de l'esquisse")
_DRAWN: Final = QT_TRANSLATE_NOOP("Menuiserie", "Comme dessinée")
_DRAWN_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse découpe toutes les pièces qu'elle recouvre, à sa place dans l'espace.",
)
_PART: Final = QT_TRANSLATE_NOOP("Menuiserie", "Sur cette pièce")
_PART_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'esquisse est posée sur la face choisie, à la position indiquée."
)
_MIRROR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Dessin en miroir sur cette face (esquisse vue de l'autre côté)."
)
_SHARED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Esquisse partagée : la modifier change aussi {pieces}."
)
_AND: Final = QT_TRANSLATE_NOOP("Menuiserie", "{head} et {last}")
_AND_OTHERS: Final = QT_TRANSLATE_NOOP("Menuiserie", "{head} et {count} autres pièces")
_AND_ONE_OTHER: Final = QT_TRANSLATE_NOOP("Menuiserie", "{head} et 1 autre pièce")
_USES: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} ({count} pièces)")
_BANNER_STYLE: Final = (
    "background-color: #fff3e0; border: 1px solid #e68a00; border-radius: 3px; padding: 4px;"
)


@dataclass(frozen=True)
class SketchShare:
    """Ce que la rubrique montre de la pose et du partage de l'esquisse : ``placement`` (valeur de
    ``SketchPlacement``, vide : pas d'esquisse), ``others`` (nom de la découpe, libellé de la
    pièce) des autres découpes qui l'utilisent, ``shared`` si au moins deux découpes l'utilisent,
    ``mirrored`` si son dessin paraît en miroir sur la face."""

    placement: str = ""
    others: tuple[tuple[str, str], ...] = ()
    shared: bool = False
    mirrored: bool = False


def list_label(label: str, count: int) -> str:
    """Libellé d'une esquisse de la liste, avec son nombre d'utilisations quand il dépasse 1 :
    « Poignée oblongue (3 pièces) »."""
    return translated(_USES, {"label": label, "count": str(count)}) if count > 1 else label


def _link(name: str, label: str) -> str:
    return f'<a href="{escape(name, quote=True)}">{escape(label)}</a>'


def share_text(others: Sequence[tuple[str, str]]) -> str:
    """Bandeau d'une esquisse partagée (HTML, noms cliquables) : les trois premières pièces
    nommées, les suivantes comptées (« … et 4 autres pièces ») ; vide sans autre pièce."""
    links = [_link(name, label) for name, label in others]
    if not links:
        return ""
    named, more = links[:MAX_NAMED_PIECES], len(links) - MAX_NAMED_PIECES
    if more > 0:
        key = _AND_OTHERS if more > 1 else _AND_ONE_OTHER
        pieces = translated(key, {"head": ", ".join(named), "count": str(more)})
    elif len(named) > 1:
        pieces = translated(_AND, {"head": ", ".join(named[:-1]), "last": named[-1]})
    else:
        pieces = named[0]
    return translated(_SHARED, {"pieces": pieces})


class ShareBanner:
    """Bandeau orange de l'esquisse partagée ; un clic sur le nom d'une pièce rappelle
    ``select`` avec le nom de sa découpe."""

    def __init__(self, select: Callable[[str], None]) -> None:
        self._select = weak_method(select)
        self.label = QtGui.QLabel()
        self.label.setObjectName("sketchShare")
        self.label.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        self.label.setStyleSheet(_BANNER_STYLE)
        self.label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.label.setVisible(False)
        connect(self.label, "linkActivated(QString)", weak_method(self._clicked))

    def _clicked(self, name: str) -> None:
        self._select(str(name))

    def show(self, others: Sequence[tuple[str, str]]) -> None:
        """Bandeau rempli, masqué sans autre pièce."""
        text = share_text(others)
        self.label.setText(text)
        self.label.setVisible(bool(text))


class PlacementBox:
    """Rubrique « Placement de l'esquisse » : ``choose`` reçoit la valeur de ``SketchPlacement``
    choisie par un clic (jamais pendant un remplissage)."""

    def __init__(self, choose: Callable[[str], None]) -> None:
        self._choose = weak_method(choose)
        self._current = ""
        self.box = QtGui.QGroupBox(translated(_PLACEMENT))
        self.box.setObjectName("placementBox")
        layout = QtGui.QVBoxLayout(self.box)
        layout.setContentsMargins(6, 4, 6, 4)
        self.drawn = self._radio("sketchPlacementDrawn", _DRAWN, _DRAWN_TIP, layout)
        self.part = self._radio("sketchPlacementPart", _PART, _PART_TIP, layout)
        connect(self.drawn, "clicked()", weak_callback(self._drawn_clicked))
        connect(self.part, "clicked()", weak_callback(self._part_clicked))
        self.mirror = QtGui.QLabel(translated(_MIRROR))
        self.mirror.setObjectName("sketchMirror")
        self.mirror.setWordWrap(True)
        self.mirror.setEnabled(False)
        self.mirror.setVisible(False)
        layout.addWidget(self.mirror)

    @staticmethod
    def _radio(name: str, text: str, tip: str, layout: QtGui.QVBoxLayout) -> QtGui.QRadioButton:
        button = QtGui.QRadioButton(translated(text))
        button.setObjectName(name)
        button.setToolTip(translated(tip))
        layout.addWidget(button)
        return button

    def _drawn_clicked(self) -> None:
        self._clicked(SketchPlacement.DRAWN.value)

    def _part_clicked(self) -> None:
        self._clicked(SketchPlacement.PART.value)

    def _clicked(self, value: str) -> None:
        if value != self._current:
            self._choose(value)

    def show(self, share: SketchShare) -> None:
        """Rubrique remplie sans prévenir le panneau : visible avec une esquisse seulement."""
        self._current = share.placement
        self.box.setVisible(bool(share.placement))
        self.drawn.setChecked(share.placement == SketchPlacement.DRAWN.value)
        self.part.setChecked(share.placement == SketchPlacement.PART.value)
        self.mirror.setVisible(share.mirrored and share.placement == SketchPlacement.PART.value)
