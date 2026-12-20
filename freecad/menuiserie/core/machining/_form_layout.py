# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ce que le panneau « Percer » et « Découper » montre autour des cotes : la profondeur, la cote
ancrée de chaque axe de la face et la série (spécification § 4.4 et § 5), selon la famille.

Module privé, pur (aucun Qt) ; les champs de cotes sont dans :mod:`._form`.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._cutout_params import CutoutFamily, NotchSide
from freecad.menuiserie.core.machining._form import (
    AXIS_CHOICES,
    Choices,
    Field,
    FieldKind,
    choice_field,
    free_field,
)
from freecad.menuiserie.core.machining._series import MAX_SERIES_ELEMENTS, SeriesKind
from freecad.menuiserie.core.machining._sketch_cut import SKETCH_FAMILY, SketchPlacement

__all__ = ["series_axis", "series_fields", "uses_depth", "uses_position"]


def uses_depth(values: dict[str, Any]) -> bool:
    """Vrai si la profondeur se règle (un coin traverse toujours)."""
    return str(values["Family"]) != CutoutFamily.CORNER.value


def uses_position(values: dict[str, Any]) -> tuple[bool, bool]:
    """Axes (u, v) dont la cote ancrée sert : les deux pour un perçage ou une forme, aucun pour un
    coin ou une encoche de coin, l'axe libre d'une encoche de bord, l'axe de travers d'une
    rainure. Une découpe par esquisse « Comme dessinée » n'en a pas (l'esquisse se pose elle-même),
    « Sur cette pièce » les deux (point posé : l'origine de l'esquisse, ADR 0089)."""
    family = str(values["Family"])
    if family == SKETCH_FAMILY:
        on_part = values.get("SketchPlacement") == SketchPlacement.PART.value
        return on_part, on_part
    if family == CutoutFamily.CORNER.value:
        return False, False
    if family == CutoutFamily.NOTCH.value:
        axis = NotchSide(values["NotchSide"]).free_axis
        return axis == 0, axis == 1
    if family == CutoutFamily.GROOVE.value:
        along_u = values["GrooveAlong"] == "u"
        return not along_u, along_u
    return True, True


_AUTOMATIC_MARGIN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "0 = même matière au bord qu'entre deux éléments"
)
_SERIES_KINDS: Final[Choices] = (
    (SeriesKind.SINGLE.value, QT_TRANSLATE_NOOP("Menuiserie", "Aucune")),
    (SeriesKind.LINE.value, QT_TRANSLATE_NOOP("Menuiserie", "Ligne")),
    (SeriesKind.GRID.value, QT_TRANSLATE_NOOP("Menuiserie", "Grille")),
)


def _axis_fields(axis: str, caption: str) -> tuple[Field, ...]:
    """Nombre, pas et marges d'un axe (``"U"`` ou ``"V"``) ; ``caption`` complète les libellés."""
    return (
        Field(
            f"Count{axis}",
            QT_TRANSLATE_NOOP("Menuiserie", "Nombre"),
            FieldKind.COUNT,
            1,
            MAX_SERIES_ELEMENTS,
            caption=caption,
        ),
        replace(
            free_field(
                f"Step{axis}",
                QT_TRANSLATE_NOOP("Menuiserie", "Pas"),
                QT_TRANSLATE_NOOP("Menuiserie", "0 = répartis entre les marges"),
            ),
            caption=caption,
        ),
        replace(
            free_field(
                f"MarginStart{axis}",
                QT_TRANSLATE_NOOP("Menuiserie", "Marge au début"),
                _AUTOMATIC_MARGIN,
            ),
            caption=caption,
        ),
        replace(
            free_field(
                f"MarginEnd{axis}",
                QT_TRANSLATE_NOOP("Menuiserie", "Marge à la fin"),
                _AUTOMATIC_MARGIN,
            ),
            caption=caption,
        ),
    )


def series_axis(values: dict[str, Any]) -> str:
    """Axe (``"u"`` ou ``"v"``) d'une ligne : celui choisi, ou le seul permis (rainure, encoche de
    bord)."""
    allowed = uses_position(values)
    if allowed == (True, False):
        return "u"
    if allowed == (False, True):
        return "v"
    return "v" if values["SeriesDirection"] == "v" else "u"


def series_fields(values: dict[str, Any]) -> tuple[Field, ...]:
    """Champs de la rubrique « Série » : le genre (si la série est permise), puis les réglages
    de la ligne (axe choisi) ou de la grille. Une rainure ou une encoche de bord ne se répète
    qu'en ligne sur son axe libre ; un coin et une esquisse ne se répètent pas."""
    allowed = uses_position(values)
    if not any(allowed) or str(values["Family"]) == SKETCH_FAMILY:
        return ()
    both = all(allowed)
    kinds = _SERIES_KINDS if both else _SERIES_KINDS[:2]
    head = (
        Field(
            "SeriesKind", QT_TRANSLATE_NOOP("Menuiserie", "Série"), FieldKind.CHOICE, choices=kinds
        ),
    )
    kind = values["SeriesKind"]
    if kind == SeriesKind.LINE.value:
        axis = series_axis(values).upper()
        direction = choice_field(
            "SeriesDirection", QT_TRANSLATE_NOOP("Menuiserie", "Sens"), AXIS_CHOICES
        )
        return (*head, *((direction,) if both else ()), *_axis_fields(axis, ""))
    if kind == SeriesKind.GRID.value and both:
        return (*head, *_axis_fields("U", " ({u})"), *_axis_fields("V", " ({v})"))
    return head
