# SPDX-License-Identifier: LGPL-2.1-or-later
"""Épaisseurs et formats de panneaux ajoutés par l'utilisateur, partagés entre projets (ADR 0028,
épaisseurs par matériau : ADR 0073).

Modèle pur : lecture stricte d'un texte JSON ``{"format": 2, "thicknesses": {"<id du matériau>":
[mm...]}, "sheets": [[longueur, largeur]...]}``, ajout d'une valeur, sérialisation. Les épaisseurs
personnelles sont rangées **par matériau** (jv, 2026-11-29) ; un fichier du format 1 (une liste
pour tous les matériaux) est encore lu : ses formats sont gardés, ses épaisseurs, qu'on ne peut
rattacher à aucun matériau, sont ignorées. Le fichier est lu et écrit par
:mod:`freecad.menuiserie.features.user_dimensions`. Toutes les longueurs sont en mm.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core._validation import (
    MAX_DIMENSION_MM,
    MIN_DIMENSION_MM,
    bounded_float,
    to_finite_float,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP, TemplatedError
from freecad.menuiserie.core.materials import MAX_THICKNESS_MM, MAX_THICKNESSES, normalized_id

__all__ = [
    "DEFAULT_SHEETS",
    "FORMAT_VERSION",
    "MAX_FILE_BYTES",
    "MAX_MATERIALS",
    "MAX_SHEETS",
    "REASONS",
    "UserDimensions",
    "dimensions_from_document",
    "dimensions_from_text",
    "dimensions_to_document",
    "dimensions_to_text",
    "listed_thicknesses",
    "with_sheet",
    "with_thickness",
    "without_sheet",
    "without_thickness",
]

FORMAT_VERSION: Final = 2
_FIRST_FORMAT: Final = 1  # une seule liste d'épaisseurs pour tous les matériaux (avant 2026-11-29)
MAX_FILE_BYTES: Final = 65_536
MAX_SHEETS: Final = 50
MAX_MATERIALS: Final = 200  # matériaux qui ont des épaisseurs personnelles
# Formats courants du commerce (longueur x largeur), proposés avec ceux de l'utilisateur.
DEFAULT_SHEETS: Final = ((2500.0, 1250.0), (2440.0, 1220.0), (3050.0, 1525.0))
_SAME_MM: Final = 0.05  # deux valeurs plus proches sont la même

INVALID_FILE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Fichier des dimensions personnelles invalide : {reason}."
)
# Motifs de refus du fichier (``{reason}`` de ``INVALID_FILE``) : chacun est un gabarit traduit
# à part par ``features.i18n.templated_message`` (clé « reason_template » des paramètres).
_TOO_BIG: Final = QT_TRANSLATE_NOOP("Menuiserie", "fichier trop volumineux")
_TOO_MANY: Final = QT_TRANSLATE_NOOP("Menuiserie", "trop de valeurs")
_UNREADABLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "JSON illisible ({kind})")
_NOT_OBJECT: Final = QT_TRANSLATE_NOOP("Menuiserie", "un objet JSON est attendu")
_BAD_SHEET: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "format de panneau : [longueur, largeur] en mm attendu"
)
_THICKNESS_LISTS: Final = QT_TRANSLATE_NOOP("Menuiserie", "les épaisseurs sont des listes")
_THICKNESS_RANGE: Final = QT_TRANSLATE_NOOP("Menuiserie", "épaisseur hors de {min} à {max} mm")
_BY_MATERIAL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« thicknesses » associe un matériau à ses épaisseurs"
)
_BAD_MATERIAL_ID: Final = QT_TRANSLATE_NOOP("Menuiserie", "identifiant de matériau invalide")
_BAD_FORMAT: Final = QT_TRANSLATE_NOOP("Menuiserie", "« format » doit valoir 1 ou 2")
_SHEETS_LIST: Final = QT_TRANSLATE_NOOP("Menuiserie", "« sheets » est une liste")
REASONS: Final = (
    _TOO_BIG,
    _TOO_MANY,
    _UNREADABLE,
    _NOT_OBJECT,
    _BAD_SHEET,
    _THICKNESS_LISTS,
    _THICKNESS_RANGE,
    _BY_MATERIAL,
    _BAD_MATERIAL_ID,
    _BAD_FORMAT,
    _SHEETS_LIST,
)
THICKNESS_OUT_OF_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'épaisseur doit être comprise entre {min} et {max} mm."
)
SHEET_OUT_OF_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La longueur et la largeur du format doivent être comprises entre {min} et {max} mm.",
)
TOO_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Trop de valeurs personnelles ({max} au plus) : retirez-en du fichier."
)


@dataclass(frozen=True)
class UserDimensions:
    """Épaisseurs personnelles par matériau (``(id, épaisseurs triées sans doublon)``, rangés
    par id) et formats de panneaux (longueur, largeur) en mm."""

    thicknesses: tuple[tuple[str, tuple[float, ...]], ...] = ()
    sheets: tuple[tuple[float, float], ...] = ()

    def thicknesses_of(self, material_id: str) -> tuple[float, ...]:
        """Épaisseurs personnelles (mm) du matériau ``material_id`` ; vide s'il n'en a pas."""
        return dict(self.thicknesses).get(material_id, ())


def _thickness(value: Any) -> float | None:
    number = to_finite_float(value)
    ok = number is not None and MIN_DIMENSION_MM <= number <= MAX_THICKNESS_MM
    return number if ok else None


def _dimension(value: Any) -> float | None:
    return bounded_float(value, MIN_DIMENSION_MM, MAX_DIMENSION_MM)


def listed_thicknesses(
    standard: tuple[float, ...], personal: tuple[float, ...]
) -> tuple[float, ...]:
    """Épaisseurs du matériau puis épaisseurs personnelles qui n'en sont pas une (à 0,05 mm
    près) : le menu du panneau ne propose pas deux fois la même valeur."""
    extra = [p for p in personal if all(abs(p - s) > _SAME_MM for s in standard)]
    return (*standard, *extra)


def _unique(values: list[float]) -> tuple[float, ...]:
    kept: list[float] = []
    for value in sorted(values):
        if not kept or value - kept[-1] > _SAME_MM:
            kept.append(value)
    return tuple(kept)


def _invalid(reason: str, **values: str) -> TemplatedError:
    """Fichier refusé pour ``reason`` (un gabarit de ``REASONS`` rempli par ``values``) : le
    gabarit reste dans les paramètres (« reason_template ») pour être traduit à l'affichage."""
    params = {"reason": reason.format_map(values), "reason_template": reason, **values}
    return TemplatedError(INVALID_FILE, params)


def _document(text: str) -> dict[str, Any]:
    """Objet JSON du fichier (taille, constantes, clés en double vérifiées)."""
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        raise _invalid(_TOO_BIG)

    def refuse_constant(name: str) -> Any:
        raise ValueError(name)

    def refuse_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        document = dict(pairs)
        if len(document) != len(pairs):
            raise ValueError("clé en double")
        return document

    try:
        document = json.loads(
            text, parse_constant=refuse_constant, object_pairs_hook=refuse_duplicates
        )
    except (ValueError, RecursionError) as error:
        raise _invalid(_UNREADABLE, kind=type(error).__name__) from None
    if not isinstance(document, dict):
        raise _invalid(_NOT_OBJECT)
    return dict(document)


def _sheet(item: Any) -> tuple[float, float]:
    """Format ``[longueur, largeur]`` du fichier, ou erreur."""
    if isinstance(item, list) and len(item) == 2:
        length, width = _dimension(item[0]), _dimension(item[1])
        if length is not None and width is not None:
            return (length, width)
    raise _invalid(_BAD_SHEET)


def _thickness_list(raw: Any) -> tuple[float, ...]:
    """Liste d'épaisseurs du fichier, triée sans doublon, ou erreur."""
    if not isinstance(raw, list):
        raise _invalid(_THICKNESS_LISTS)
    if len(raw) > MAX_THICKNESSES:
        raise _invalid(_TOO_MANY)
    thicknesses: list[float] = []
    for value in raw:
        number = _thickness(value)
        if number is None:
            raise _invalid(
                _THICKNESS_RANGE, min=f"{MIN_DIMENSION_MM:g}", max=f"{MAX_THICKNESS_MM:g}"
            )
        thicknesses.append(number)
    return _unique(thicknesses)


def _by_material(raw: Any) -> tuple[tuple[str, tuple[float, ...]], ...]:
    """Épaisseurs du format 2 : ``{"<id du matériau>": [mm...]}``, ou erreur."""
    if not isinstance(raw, dict):
        raise _invalid(_BY_MATERIAL)
    if len(raw) > MAX_MATERIALS:
        raise _invalid(_TOO_MANY)
    pairs = []
    for key, values in raw.items():
        if normalized_id(key) is None:
            raise _invalid(_BAD_MATERIAL_ID)
        thicknesses = _thickness_list(values)
        if thicknesses:
            pairs.append((str(key), thicknesses))
    return tuple(sorted(pairs))


def dimensions_from_text(text: str) -> UserDimensions:
    """Dimensions du fichier JSON ``text`` ; ``TemplatedError`` si le fichier est invalide
    (texte trop long, JSON illisible, mauvais format ou valeur hors bornes)."""
    return dimensions_from_document(_document(text))


def dimensions_from_document(document: dict[str, Any]) -> UserDimensions:
    """Dimensions d'un objet JSON déjà lu (fichier ou section d'un export) ; ``TemplatedError``
    si ``format`` ne vaut pas 1 ou 2 ou si une valeur est invalide. Format 1 : les épaisseurs,
    communes à tous les matériaux, sont vérifiées puis ignorées."""
    version = document.get("format")
    if isinstance(version, bool) or version not in (_FIRST_FORMAT, FORMAT_VERSION):
        raise _invalid(_BAD_FORMAT)
    raw_sheets = document.get("sheets", [])
    if not isinstance(raw_sheets, list):
        raise _invalid(_SHEETS_LIST)
    if len(raw_sheets) > MAX_SHEETS:
        raise _invalid(_TOO_MANY)
    sheets = _unique_sheets([_sheet(item) for item in raw_sheets])
    if document["format"] == _FIRST_FORMAT:
        _thickness_list(document.get("thicknesses", []))
        return UserDimensions((), sheets)
    return UserDimensions(_by_material(document.get("thicknesses", {})), sheets)


def _unique_sheets(sheets: list[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    kept: list[tuple[float, float]] = []
    for sheet in sorted(sheets):
        if not any(
            abs(sheet[0] - k[0]) <= _SAME_MM and abs(sheet[1] - k[1]) <= _SAME_MM for k in kept
        ):
            kept.append(sheet)
    return tuple(kept)


def dimensions_to_document(dimensions: UserDimensions) -> dict[str, Any]:
    """Objet JSON du format 2, relu par :func:`dimensions_from_document`."""
    return {
        "format": FORMAT_VERSION,
        "thicknesses": {key: list(values) for key, values in dimensions.thicknesses},
        "sheets": [list(sheet) for sheet in dimensions.sheets],
    }


def dimensions_to_text(dimensions: UserDimensions) -> str:
    """Texte JSON du fichier (UTF-8, indenté, terminé par un retour à la ligne)."""
    return json.dumps(dimensions_to_document(dimensions), indent=2) + "\n"


def with_thickness(
    dimensions: UserDimensions, material_id: str, thickness: float
) -> UserDimensions:
    """``dimensions`` avec ``thickness`` (mm) en plus pour le matériau ``material_id`` ;
    ``TemplatedError`` hors bornes ou liste pleine, ``ValueError`` si l'identifiant est invalide ;
    sans changement si la valeur y est déjà."""
    if _thickness(thickness) is None:
        raise TemplatedError(
            THICKNESS_OUT_OF_RANGE, {"min": f"{MIN_DIMENSION_MM:g}", "max": f"{MAX_THICKNESS_MM:g}"}
        )
    if normalized_id(material_id) is None:  # les identifiants viennent de la bibliothèque
        raise ValueError(f"identifiant de matériau invalide : {material_id!r}")
    by_material = dict(dimensions.thicknesses)
    values = _unique([*by_material.get(material_id, ()), float(thickness)])
    if len(values) > MAX_THICKNESSES:
        raise TemplatedError(TOO_MANY, {"max": str(MAX_THICKNESSES)})
    if material_id not in by_material and len(by_material) >= MAX_MATERIALS:
        raise TemplatedError(TOO_MANY, {"max": str(MAX_MATERIALS)})
    by_material[material_id] = values
    return UserDimensions(tuple(sorted(by_material.items())), dimensions.sheets)


def with_sheet(dimensions: UserDimensions, length: float, width: float) -> UserDimensions:
    """``dimensions`` avec le format ``length`` x ``width`` (mm) en plus ; mêmes règles que
    :func:`with_thickness`."""
    if _dimension(length) is None or _dimension(width) is None:
        raise TemplatedError(
            SHEET_OUT_OF_RANGE, {"min": f"{MIN_DIMENSION_MM:g}", "max": f"{MAX_DIMENSION_MM:g}"}
        )
    sheets = _unique_sheets([*dimensions.sheets, (float(length), float(width))])
    if len(sheets) > MAX_SHEETS:
        raise TemplatedError(TOO_MANY, {"max": str(MAX_SHEETS)})
    return UserDimensions(dimensions.thicknesses, sheets)


def _differs(first: float, second: float) -> bool:
    return abs(first - second) > _SAME_MM


def without_thickness(
    dimensions: UserDimensions, material_id: str, thickness: float
) -> UserDimensions:
    """``dimensions`` sans l'épaisseur ``thickness`` (mm, à 0,05 mm près) du matériau
    ``material_id`` ; sans changement si elle n'y est pas. Un matériau sans épaisseur sort de la
    liste."""
    by_material = dict(dimensions.thicknesses)
    kept = tuple(v for v in by_material.pop(material_id, ()) if _differs(v, thickness))
    if kept:
        by_material[material_id] = kept
    return UserDimensions(tuple(sorted(by_material.items())), dimensions.sheets)


def without_sheet(dimensions: UserDimensions, length: float, width: float) -> UserDimensions:
    """``dimensions`` sans le format ``length`` x ``width`` (mm, à 0,05 mm près) ; sans
    changement s'il n'y est pas."""
    kept = tuple(
        sheet
        for sheet in dimensions.sheets
        if _differs(sheet[0], length) or _differs(sheet[1], width)
    )
    return UserDimensions(dimensions.thicknesses, kept)
