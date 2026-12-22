# SPDX-License-Identifier: LGPL-2.1-or-later
"""État de la forme d'un usinage dans la vue 3D (lots C-b et C-c de l'issue #317, ADR 0088) :
ce qui est libre, fixé (cadenas) ou grisé, et l'infobulle d'une poignée qui ne se tire pas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from PySide import QtGui

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import DimKey, Screen, ShapeEditor
from freecad.menuiserie.core.machining.computed_tip import computed_padlock_at, computed_tip
from freecad.menuiserie.core.magnet import Blocker
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.gui.drag.drawing import BadgeState, Color, tooltip_html

__all__ = [
    "BOX_COLOR",
    "Shown",
    "badge_state",
    "computed_tooltip",
    "hover_tip",
]

BOX_COLOR: Final = (0.95, 0.50, 0.0)  # boîte de la forme et poignées : orange
# infobulle d'une poignée grisée (le geste changerait une cote fixée) : pourquoi, et que faire
_LOCK_TIPS: Final = {
    "centre": QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Position fixée : la forme ne se déplace pas à la souris. "
        "→ Cliquer sur le cadenas d'une cote de position pour la libérer.",
    ),
    "side": QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Ce côté ne se tire pas : cela changerait une cote fixée (la taille, ou la cote de ce "
        "côté). → Cliquer sur le cadenas de cette cote pour la libérer.",
    ),
    "angle": QT_TRANSLATE_NOOP(
        "Menuiserie",
        "Angle fixé : la forme ne tourne pas à la souris. "
        "→ Cliquer sur le cadenas de l'angle pour le libérer.",
    ),
}


@dataclass(frozen=True)
class Shown:
    """Ce que la vue montre de l'état de la forme : cotes libres, fixées et calculées (clés des
    étiquettes ; toutes portent un cadenas, ouvert, fermé ou fermé sur fond gris),
    poignées grisées (``None`` : le centre), clignotement et couleur de la boîte (celle du Sketcher
    quand tout est fixé, lot C-c de l'issue #317)."""

    free: frozenset[DimKey] = frozenset()
    fixed: frozenset[DimKey] = frozenset()
    locked: frozenset[DimKey | None] = frozenset()
    lit: bool = False
    box_color: Color = BOX_COLOR
    computed: frozenset[DimKey] = frozenset()

    @property
    def padlocks(self) -> frozenset[DimKey]:
        """Cotes dont l'étiquette porte un cadenas : ouvert (libres) ou fermé."""
        return self.free | self.fixed | self.computed


def badge_state(key: DimKey, shown: Shown) -> BadgeState:
    """Cote fixée : cadenas fermé ; libre : cadenas ouvert, éclairée quand elle clignote (lot
    C-c) ; calculée : partie grise, cadenas fermé inactif (demande de jv)."""
    if key in shown.fixed:
        return BadgeState.FIXED
    if key in shown.computed:
        return BadgeState.COMPUTED
    if key in shown.free:
        return BadgeState.OPEN_HOVER if shown.lit else BadgeState.OPEN
    return BadgeState.NORMAL


def computed_tooltip(editor: ShapeEditor, key: DimKey) -> str:
    """Infobulle (texte riche) du cadenas de la cote calculée ``key`` ; vide si elle ne l'est
    pas."""
    found = computed_tip(editor, key)
    return "" if found is None else tooltip_html(Blocker(*found.texts(translated)))


def hover_tip(editor: ShapeEditor, screen: Screen, pixel: Point2 | None, shown: bool) -> bool:
    """Infobulle de la poignée grisée ou du cadenas gris sous ``pixel`` (``None`` : glissement en
    cours, aucune) : posée, ou retirée si elle l'était (``shown``). Rend vrai si elle est
    affichée."""
    text = ""
    if pixel is not None:
        locked = editor.locked_at(screen, pixel)
        if locked is not None:
            text = translated(_LOCK_TIPS[locked.value])
        else:
            key = computed_padlock_at(editor, screen, pixel)
            text = "" if key is None else computed_tooltip(editor, key)
    if text:
        QtGui.QToolTip.showText(QtGui.QCursor.pos(), text)
        return True
    if shown:
        QtGui.QToolTip.hideText()
    return False
