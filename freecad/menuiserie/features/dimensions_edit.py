# SPDX-License-Identifier: LGPL-2.1-or-later
"""Édition des épaisseurs et formats personnels : textes et listes de l'éditeur (ADR 0028, 0069).
Les épaisseurs personnelles sont rangées par matériau, en arbre (jv, 2026-11-29, maquette B).

Sans Qt : la fenêtre (``gui/dimensions_dialog.py``) n'est que l'habillage de ces fonctions, testées
seules. Les textes passent par une fonction de traduction injectée (``translate_text`` par défaut).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.user_dimensions import DEFAULT_SHEETS, UserDimensions
from freecad.menuiserie.features.i18n import format_text, translate_text
from freecad.menuiserie.kit.config.import_model import ImportRow
from freecad.menuiserie.kit.config.page_model import Translate

__all__ = [
    "DIMENSIONS_KEY",
    "ROW_GROUP",
    "ROW_LABEL",
    "ROW_TIP",
    "TEXTS",
    "Entry",
    "MaterialChoice",
    "ThicknessGroup",
    "describe",
    "format_mm",
    "format_sheet",
    "import_row",
    "material_choices",
    "sheet_entries",
    "summary",
    "thickness_groups",
]

DIMENSIONS_KEY: Final = "dimensions"  # clé de la ligne d'aperçu, comme la section du fichier

ROW_GROUP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Épaisseurs et formats")
ROW_LABEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Épaisseurs et formats personnels")
ROW_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Épaisseurs par matériau et formats, ajoutés à ceux de l'atelier."
    " « Rétablir tout » ne les modifie pas.",
)
_ONE_THICKNESS: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} épaisseur")
_MANY_THICKNESSES: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} épaisseurs")
_ONE_SHEET: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} format")
_MANY_SHEETS: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} formats")
_NONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "aucune valeur personnelle")
_NOTHING: Final = QT_TRANSLATE_NOOP("Menuiserie", "aucune")
TEXTS: Final = (
    ROW_GROUP,
    ROW_LABEL,
    ROW_TIP,
    _ONE_THICKNESS,
    _MANY_THICKNESSES,
    _ONE_SHEET,
    _MANY_SHEETS,
    _NONE,
    _NOTHING,
)
_MAX_NAMES: Final = 6  # valeurs citées dans une ligne de l'aperçu


@dataclass(frozen=True)
class MaterialChoice:
    """Matériau du menu de l'éditeur : identifiant et nom affiché."""

    id: str
    name: str


@dataclass(frozen=True)
class ThicknessGroup:
    """Nœud de l'arbre des épaisseurs : matériau (identifiant, nom) et ses épaisseurs."""

    id: str
    name: str
    values: tuple[float, ...]


@dataclass(frozen=True)
class Entry:
    """Ligne d'une liste de l'éditeur : texte affiché, valeur (épaisseur ou format) et nature
    (``personal`` : supprimable ; sinon valeur intégrée de l'atelier, en gris)."""

    text: str
    value: float | tuple[float, float]
    personal: bool


def format_mm(value: float) -> str:
    """Longueur en mm sans zéros inutiles (« 19 », « 12,5 »)."""
    return f"{value:g}".replace(".", ",")


def format_sheet(length: float, width: float) -> str:
    """Format « L x l » en mm."""
    return f"{format_mm(length)} x {format_mm(width)}"


def _count(count: int, one: str, many: str, translate: Translate) -> str:
    return format_text(translate(one if count < 2 else many), count=count)


def _all_thicknesses(dimensions: UserDimensions) -> list[float]:
    return [value for _, values in dimensions.thicknesses for value in values]


def summary(dimensions: UserDimensions, translate: Translate = translate_text) -> str:
    """« 3 épaisseurs, 1 format » (épaisseurs de tous les matériaux) ; « aucune valeur
    personnelle » si rien n'est personnel."""
    count = len(_all_thicknesses(dimensions))
    if not count and not dimensions.sheets:
        return translate(_NONE)
    thicknesses = _count(count, _ONE_THICKNESS, _MANY_THICKNESSES, translate)
    sheets = _count(len(dimensions.sheets), _ONE_SHEET, _MANY_SHEETS, translate)
    return f"{thicknesses}, {sheets}"


def _listed(names: Sequence[str]) -> str:
    shown = ", ".join(names[:_MAX_NAMES])
    return f"{shown}, …" if len(names) > _MAX_NAMES else shown


def describe(
    dimensions: UserDimensions,
    translate: Translate = translate_text,
    names: Mapping[str, str] | None = None,
) -> str:
    """Valeurs d'une ligne de l'aperçu : « MDF : 28, 40 mm ; 2800 x 2070 mm » (``names`` :
    nom de chaque matériau, l'identifiant à défaut), « aucune » si vide."""
    shown = names or {}
    parts = [
        f"{shown.get(key, key)} : {_listed([format_mm(value) for value in values])} mm"
        for key, values in dimensions.thicknesses
    ]
    if dimensions.sheets:
        parts.append(_listed([format_sheet(*sheet) for sheet in dimensions.sheets]) + " mm")
    return " ; ".join(parts) if parts else translate(_NOTHING)


def import_row(
    current: UserDimensions,
    imported: UserDimensions,
    translate: Translate = translate_text,
    names: Mapping[str, str] | None = None,
) -> ImportRow | None:
    """Ligne « Épaisseurs et formats personnels » de l'aperçu (``names`` : noms des matériaux) ;
    ``None`` si le fichier ne change rien."""
    if imported == current:
        return None
    return ImportRow(
        DIMENSIONS_KEY,
        translate(ROW_GROUP),
        translate(ROW_LABEL),
        describe(current, translate, names),
        describe(imported, translate, names),
        imported,
    )


def material_choices(materials: Sequence[tuple[str, str]]) -> tuple[MaterialChoice, ...]:
    """Matériaux du menu de l'éditeur (``(id, nom)`` de la bibliothèque), triés par nom."""
    choices = (MaterialChoice(key, name) for key, name in materials)
    return tuple(sorted(choices, key=lambda choice: (choice.name.casefold(), choice.id)))


def thickness_groups(
    materials: Sequence[MaterialChoice], dimensions: UserDimensions
) -> list[ThicknessGroup]:
    """Nœuds de l'arbre de l'éditeur : chaque matériau qui a des épaisseurs personnelles, sous
    son nom (son identifiant s'il n'est plus dans la bibliothèque), rangés par nom."""
    names = {choice.id: choice.name for choice in materials}
    groups = [
        ThicknessGroup(key, names.get(key, key), values) for key, values in dimensions.thicknesses
    ]
    return sorted(groups, key=lambda group: (group.name.casefold(), group.id))


def sheet_entries(dimensions: UserDimensions) -> list[Entry]:
    """Formats de l'éditeur : ceux du commerce, puis les personnels."""
    return [
        *(Entry(format_sheet(*sheet), sheet, False) for sheet in DEFAULT_SHEETS),
        *(Entry(format_sheet(*sheet), sheet, True) for sheet in dimensions.sheets),
    ]
