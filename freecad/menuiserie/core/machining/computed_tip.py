# SPDX-License-Identifier: LGPL-2.1-or-later
"""Infobulle du cadenas d'une cote calculée (demande de jv du 2026-12-22, issue #317, ADR 0088) :
sa valeur, comment les deux cotes fixées de l'axe la donnent et comment la rendre libre. Le
cadenas est fermé sur fond gris et un clic ne fait rien. Module public du paquet, pur : les textes
sont des gabarits que l'interface traduit."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core._extrusion import Point2
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._contour_editor import Screen
from freecad.menuiserie.core.machining._faces import axis_names
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_axes import label_at
from freecad.menuiserie.core.machining._shape_box import ShapeBox
from freecad.menuiserie.core.machining._shape_editor import ShapeEditor
from freecad.menuiserie.core.machining._shape_layout import DimKey, dim_value
from freecad.menuiserie.core.machining.axis_rule import Status
from freecad.menuiserie.core.text import mm_text

__all__ = ["ComputedTip", "computed_padlock_at", "computed_tip"]

Translate = Callable[[str, Mapping[str, str] | None], str]
_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Cote calculée : {value} mm")
_HINT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Libérez une autre cote en {axis} pour la fixer.")
_SIZE: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {axis} de la pièce \u2212 début \u2212 fin")
# depuis le bord : la taille de la forme compte ; depuis le centre : début + fin = la face
_START: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {axis} de la pièce \u2212 fin \u2212 taille")
_END: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {axis} de la pièce \u2212 début \u2212 taille")
_START_CENTRE: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {axis} de la pièce \u2212 fin")
_END_CENTRE: Final = QT_TRANSLATE_NOOP("Menuiserie", "= {axis} de la pièce \u2212 début")


@dataclass(frozen=True)
class ComputedTip:
    """Infobulle d'une cote calculée : valeur écrite, nom (à traduire) de l'axe et gabarit de la
    formule (``None`` : forme tournée ou série répartie, pas d'égalité simple)."""

    value: str
    axis: str
    formula: str | None

    def texts(self, translate: Translate) -> tuple[str, str, str]:
        """Titre, formule (vide si omise) et piste, traduits."""
        axis = {"axis": translate(self.axis, None)}
        formula = "" if self.formula is None else translate(self.formula, axis)
        return translate(_TITLE, {"value": self.value}), formula, translate(_HINT, axis)


def _formula(key: DimKey, box: ShapeBox, from_center: bool) -> str | None:
    if box.turned or box.spread(key.axis):
        return None
    if key in (DimKey.SIZE_U, DimKey.SIZE_V):
        return _SIZE
    if from_center:
        return _END_CENTRE if key.at_end else _START_CENTRE
    return _END if key.at_end else _START


def computed_tip(editor: ShapeEditor, key: DimKey) -> ComputedTip | None:
    """Infobulle de la cote ``key`` de la forme de ``editor``, ``None`` si elle n'est pas
    calculée."""
    box = editor.box()
    if box is None or editor.key_status(key) is not Status.COMPUTED:
        return None
    return ComputedTip(
        mm_text(dim_value(box, key, editor.from_center)),
        axis_names(str(editor.values["Face"]))["uv"[key.axis]],
        _formula(key, box, editor.from_center),
    )


def computed_padlock_at(editor: ShapeEditor, screen: Screen, pixel: Point2) -> DimKey | None:
    """Cote calculée dont le cadenas est sous le curseur, ``None`` s'il n'y en a pas."""
    layout = editor.shown_layout(screen)
    if layout is None:
        return None
    local = LocalPixels(screen, pixel)
    key = label_at(layout, local, editor.label_size)
    if key is None or editor.key_status(key) is not Status.COMPUTED:
        return None
    return key if editor.typing.on_lock(layout, local, key) else None
