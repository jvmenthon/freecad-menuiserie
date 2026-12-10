# SPDX-License-Identifier: LGPL-2.1-or-later
"""Logique de l'aperçu d'un import de réglages, sans Qt : lignes du tableau et sélection (ADR 0069).

Python pur, donc testé seul ; la fenêtre (:mod:`.page_import`) n'en est que l'habillage. Les
textes passent par une fonction de traduction injectée ; ``IMPORT_TEXTS`` liste ceux de l'aperçu
et de l'échange, marqués pour ``lupdate`` par :mod:`.texts` (l'atelier ne les recopie pas).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .catalog import REMEMBER_SUFFIX, Catalog
from .exchange import Change
from .page_model import (
    LAST_USED,
    NO,
    YES,
    Choices,
    Translate,
    format_text,
    format_value,
    identity,
    printable,
)
from .texts import QT_TRANSLATE_NOOP

__all__ = [
    "IMPORT_TEXTS",
    "MAX_NAMES_SHOWN",
    "ImportOffer",
    "ImportRow",
    "build_rows",
    "changes_header",
    "chosen",
    "chosen_values",
    "ignored_text",
]

MAX_NAMES_SHOWN: Final = 5  # clés inconnues citées dans le bandeau, les autres sont comptées
MAX_NAME_LENGTH: Final = 40  # caractères d'un nom cité ; le fichier peut en porter des milliers
MAX_PATH_LENGTH: Final = 120  # caractères du chemin cité dans l'en-tête

TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Importer les réglages de l'atelier")
EXCHANGE_LABEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réglages de l'atelier")
EXCHANGE_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Exporte ou importe les réglages dans un fichier JSON."
)
EXPORT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Exporter…")
IMPORT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Importer…")
EXPORT_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Exporter les réglages de l'atelier")
IMPORT_FILE_TITLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Choisir le fichier des réglages à importer"
)
JSON_FILTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichiers JSON (*.json)")
EXPORTED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réglages exportés dans {path}.")
UNSAVED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les modifications non enregistrées ne sont pas exportées."
)
NO_CHANGE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Aucun réglage à changer.")
CHANGES_ONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichier : {path} · {count} réglage changé")
CHANGES_MANY: Final = QT_TRANSLATE_NOOP("Menuiserie", "Fichier : {path} · {count} réglages changés")
IGNORED_ONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} réglage inconnu ignoré : {names}.")
IGNORED_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{count} réglages inconnus ignorés : {names}."
)
NOTE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Les réglages cochés sont repris dans la page. Ils sont enregistrés avec OK ou Appliquer.",
)
TAKE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Reprendre la sélection")
CANCEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Annuler")
COLUMN_GROUP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Groupe")
COLUMN_SETTING: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réglage")
COLUMN_CURRENT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Actuel")
COLUMN_IMPORTED: Final = QT_TRANSLATE_NOOP("Menuiserie", "Importé")
SELECT_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Reprendre ce réglage")

IMPORT_TEXTS: Final = (
    TITLE,
    EXCHANGE_LABEL,
    EXCHANGE_TIP,
    EXPORT,
    IMPORT,
    EXPORT_TITLE,
    IMPORT_FILE_TITLE,
    JSON_FILTER,
    EXPORTED,
    UNSAVED,
    NO_CHANGE,
    CHANGES_ONE,
    CHANGES_MANY,
    IGNORED_ONE,
    IGNORED_MANY,
    NOTE,
    TAKE,
    CANCEL,
    COLUMN_GROUP,
    COLUMN_SETTING,
    COLUMN_CURRENT,
    COLUMN_IMPORTED,
    SELECT_TIP,
)


@dataclass(frozen=True)
class ImportRow:
    """Ligne de l'aperçu : ``key`` identifie le réglage (clé du fichier d'échange), ``current``
    et ``imported`` sont les valeurs lisibles, ``value`` la valeur à reprendre."""

    key: str
    group: str
    label: str
    current: str
    imported: str
    value: Any


@dataclass(frozen=True)
class ImportOffer:
    """Ce qu'un fichier propose : lignes de l'aperçu et éléments ignorés (clés inconnues)."""

    rows: tuple[ImportRow, ...] = ()
    ignored: tuple[str, ...] = ()


def _row(catalog: Catalog, change: Change, translate: Translate, choices: Choices) -> ImportRow:
    """Ligne d'un changement ; la case « Dernier utilisé » d'un réglage est une ligne à part."""
    remember = change.key.endswith(REMEMBER_SUFFIX)
    setting = catalog.get(change.key.removesuffix(REMEMBER_SUFFIX))
    label = translate(setting.label)
    if remember:
        label = f"{label} ({translate(LAST_USED)})"
        old, new = (translate(YES if value else NO) for value in (change.old, change.new))
    else:
        options = choices.get(setting.key, ())
        old, new = (
            format_value(setting, value, translate, options) for value in (change.old, change.new)
        )
    return ImportRow(change.key, translate(setting.group), label, old, new, change.new)


def build_rows(
    catalog: Catalog,
    changes: Sequence[Change],
    translate: Translate = identity,
    choices: Choices | None = None,
) -> list[ImportRow]:
    """Lignes de l'aperçu pour les ``changes`` d'un import, dans leur ordre."""
    return [_row(catalog, change, translate, choices or {}) for change in changes]


def changes_header(path: str, count: int, translate: Translate = identity) -> str:
    """« Fichier : <chemin> · N réglages changés » (pluriel à partir de 2, comme en français)."""
    text = translate(CHANGES_ONE if count < 2 else CHANGES_MANY)
    return format_text(text, path=printable(path, MAX_PATH_LENGTH, keep_end=True), count=count)


def ignored_text(ignored: Sequence[str], translate: Translate = identity) -> str:
    """Bandeau des éléments ignorés ; vide s'il n'y en a pas. Au plus ``MAX_NAMES_SHOWN`` noms
    sont cités (raccourcis, sans caractère de contrôle), suivis de « … » s'il y en a d'autres."""
    if not ignored:
        return ""
    names = ", ".join(
        f"« {printable(name, MAX_NAME_LENGTH)} »" for name in ignored[:MAX_NAMES_SHOWN]
    )
    if len(ignored) > MAX_NAMES_SHOWN:
        names += ", …"
    text = translate(IGNORED_ONE if len(ignored) < 2 else IGNORED_MANY)
    return format_text(text, count=len(ignored), names=names)


def chosen(rows: Sequence[ImportRow], keys: Collection[str]) -> list[ImportRow]:
    """Lignes dont la clé est dans ``keys`` (cases cochées), dans l'ordre de l'aperçu."""
    return [row for row in rows if row.key in keys]


def chosen_values(rows: Sequence[ImportRow], keys: Collection[str]) -> Mapping[str, Any]:
    """Clé → valeur à reprendre, pour les lignes cochées."""
    return {row.key: row.value for row in chosen(rows, keys)}
