# SPDX-License-Identifier: LGPL-2.1-or-later
"""Logique de la page de préférences, sans Qt : filtre, comptes et affichage des valeurs (ADR 0069).

Python pur, donc testé seul. La page Qt (:mod:`.page`) n'en est que l'habillage. Les textes
passent par une fonction de traduction injectée ; ``PAGE_TEXTS`` liste ceux de la page, marqués pour
``lupdate`` par :mod:`.texts` (l'atelier ne les recopie pas).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .catalog import REMEMBER_SUFFIX, Catalog, Kind, Setting, Value
from .texts import QT_TRANSLATE_NOOP

__all__ = [
    "PAGE_TEXTS",
    "Choices",
    "ExtraRow",
    "Translate",
    "Widget",
    "count_modified",
    "format_text",
    "format_value",
    "group_order",
    "group_summary",
    "identity",
    "is_shown",
    "matches",
    "merge_pending",
    "normalize",
    "printable",
    "shown_keys",
    "text_matches",
]

Translate = Callable[[str], str]
Widget = Any  # widget Qt, sans importer Qt ici
Choices = Mapping[str, Sequence[tuple[Value, str]]]  # clé → (valeur enregistrée, libellé traduit)

SEARCH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rechercher un réglage")
ADVANCED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Afficher les réglages avancés")
LAST_USED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Dernier utilisé")
LAST_USED_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Retient la valeur utilisée lors de la dernière création."
)
RESET: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rétablir")
RESET_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rétablir la valeur par défaut")
RESET_ALL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rétablir tout")
RESET_ALL_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Rétablit tous les réglages à leur valeur par défaut (à valider par OK)."
)
BROWSE: Final = "…"
BROWSE_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Choisir un dossier")
NOTHING_FOUND: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Aucun réglage ne correspond à la recherche."
)
DEFAULT_VALUE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Par défaut : {value}")
ABSENT_VALUE: Final = QT_TRANSLATE_NOOP("Menuiserie", "{value} (absente)")
EMPTY: Final = QT_TRANSLATE_NOOP("Menuiserie", "vide")
YES: Final = QT_TRANSLATE_NOOP("Menuiserie", "oui")
NO: Final = QT_TRANSLATE_NOOP("Menuiserie", "non")
ONE_SETTING: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} réglage")
MANY_SETTINGS: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} réglages")
INCONSISTENT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Valeurs incompatibles entre elles, non enregistrées : {names}."
)
ONE_MODIFIED: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} modifié")
MANY_MODIFIED: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} modifiés")

PAGE_TEXTS: Final = (
    SEARCH,
    ADVANCED,
    LAST_USED,
    LAST_USED_TIP,
    RESET,
    RESET_TIP,
    RESET_ALL,
    RESET_ALL_TIP,
    BROWSE_TIP,
    NOTHING_FOUND,
    DEFAULT_VALUE,
    ABSENT_VALUE,
    EMPTY,
    YES,
    NO,
    ONE_SETTING,
    MANY_SETTINGS,
    ONE_MODIFIED,
    MANY_MODIFIED,
    INCONSISTENT,
)


def _nothing() -> None:
    """Action par défaut d'une ligne supplémentaire."""


def _never() -> bool:
    return False


@dataclass(frozen=True)
class ExtraRow:
    """Ligne ajoutée par l'atelier à la page, hors catalogue (ligne propre à l'atelier).

    ``widget`` est le contrôle de la ligne, ``label`` et ``tooltip`` sont des textes à traduire.
    ``group`` est le groupe qui la reçoit ; s'il n'est pas dans le catalogue, il est créé avant
    ``before_group`` (à la fin si ``None``). ``load`` et ``save`` suivent ``loadSettings`` et
    ``saveSettings`` de la page ; ``pending`` dit si la ligne a une modification non écrite.
    """

    group: str
    label: str
    widget: Widget
    tooltip: str = ""
    before_group: str | None = None
    load: Callable[[], None] = _nothing
    save: Callable[[], None] = _nothing
    pending: Callable[[], bool] = _never


def identity(text: str) -> str:
    """Traduction neutre : le texte français d'origine."""
    return text


def printable(text: str, limit: int = 40, *, keep_end: bool = False) -> str:
    """``text`` sans caractère de contrôle ni de mise en forme, raccourci à ``limit`` caractères
    par « … » (en tête si ``keep_end``, pour un chemin) ; pour un texte venu d'un fichier."""
    clean = "".join(
        char
        for char in text
        if unicodedata.category(char) not in {"Zl", "Zp"}
        and not unicodedata.category(char).startswith("C")
    )
    if len(clean) <= limit:
        return clean
    return "…" + clean[-limit:] if keep_end else clean[:limit] + "…"


def normalize(text: str) -> str:
    """Texte sans accents ni majuscules, pour comparer ``Épaisseur`` à ``epaisseur``."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def matches(setting: Setting, query: str, translate: Translate = identity) -> bool:
    """Vrai si tous les mots de ``query`` figurent dans le libellé ou l'infobulle traduits
    (une recherche vide retient tout)."""
    words = normalize(query).split()
    haystack = normalize(f"{translate(setting.label)} {translate(setting.tooltip)}")
    return all(word in haystack for word in words)


def is_shown(setting: Setting, query: str, advanced: bool, translate: Translate = identity) -> bool:
    """Vrai si le réglage est affiché : avancé seulement si on le demande, et trouvé."""
    return (advanced or not setting.advanced) and matches(setting, query, translate)


def text_matches(text: str, query: str) -> bool:
    """Vrai si tous les mots de ``query`` figurent dans ``text`` (sans accents ni majuscules)."""
    haystack = normalize(text)
    return all(word in haystack for word in normalize(query).split())


def group_order(groups: Sequence[str], extras: Sequence[ExtraRow]) -> list[str]:
    """Groupes de la page : ceux du catalogue, puis ceux des lignes supplémentaires, chacun
    placé avant son ``before_group`` (à la fin s'il est absent ou inconnu)."""
    order = list(groups)
    for extra in extras:
        if extra.group in order:
            continue
        before = extra.before_group
        order.insert(order.index(before) if before in order else len(order), extra.group)
    return order


def merge_pending(
    key: str, values: Mapping[str, Value], value: Value, remembers: bool
) -> tuple[Value, bool] | None:
    """Valeur et case « Dernier utilisé » d'une ligne après reprise de ``values`` (clés du
    fichier d'échange) ; ``None`` si ``values`` ne dit rien de cette ligne."""
    named = key in values or key + REMEMBER_SUFFIX in values
    if not named:
        return None
    return values.get(key, value), bool(values.get(key + REMEMBER_SUFFIX, remembers))


def format_text(text: str, **values: object) -> str:
    """``text`` dont chaque ``{nom}`` est remplacé par ``values["nom"]`` (pas ``str.format`` : un
    texte traduit ne doit pas pouvoir lever d'erreur de format)."""
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def shown_keys(
    catalog: Catalog, query: str, advanced: bool, translate: Translate = identity
) -> list[str]:
    """Clés des réglages affichés, dans l'ordre du catalogue."""
    return [s.key for s in catalog if is_shown(s, query, advanced, translate)]


def count_modified(catalog: Catalog, values: Mapping[str, Value], keys: Sequence[str]) -> int:
    """Nombre de réglages de ``keys`` dont la valeur de ``values`` diffère du défaut."""
    return sum(1 for key in keys if values[key] != catalog.get(key).default)


def group_summary(total: int, modified: int, translate: Translate = identity) -> str:
    """« (N réglages, M modifiés) » d'un groupe replié ; les modifiés sont omis s'il n'y en a pas
    (pluriel à partir de 2, comme en français)."""
    count = format_text(translate(ONE_SETTING if total < 2 else MANY_SETTINGS), count=total)
    if not modified:
        return f"({count})"
    changed = format_text(
        translate(ONE_MODIFIED if modified < 2 else MANY_MODIFIED), count=modified
    )
    return f"({count}, {changed})"


def format_value(
    setting: Setting,
    value: Value,
    translate: Translate = identity,
    choices: Sequence[tuple[Value, str]] = (),
) -> str:
    """Valeur écrite pour l'utilisateur : oui / non, libellé d'un choix, nombre et unité,
    « vide » pour un texte vide."""
    for stored, label in choices:
        if stored == value:
            return label
    if setting.kind is Kind.BOOL:
        return translate(YES if value else NO)
    if value == "":
        return translate(EMPTY)
    unit = translate(setting.unit) if setting.unit else ""
    text = f"{value:g}" if isinstance(value, float) else str(value)
    return f"{text} {unit}".rstrip() if unit else text
