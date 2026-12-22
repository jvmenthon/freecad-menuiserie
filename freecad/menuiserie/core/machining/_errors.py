# SPDX-License-Identifier: LGPL-2.1-or-later
"""Erreurs et messages traduisibles des usinages d'une pièce (spécification § 10).

Chaque message est un gabarit français marqué pour la traduction ; ``features/`` le traduit avec
``translate("Menuiserie", error.template).format(**error.params)`` (voir :mod:`..i18n`).
"""

from __future__ import annotations

import math
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP, TemplatedError

__all__ = [
    "ANGLE_RANGE",
    "COMPUTED_AXIS",
    "COMPUTED_POSITION",
    "CONTOUR_INVALID",
    "CORNER_NONE",
    "CORNER_OVERLAP",
    "COUNTERBORE_DEPTH",
    "COUNTERBORE_DIAMETER",
    "COUNTERSINK_ANGLE",
    "COUNTERSINK_DEPTH",
    "COUNTERSINK_DIAMETER",
    "DEPTH_NEGATIVE",
    "DEPTH_TOO_LARGE",
    "DIAMETER_TOO_LARGE",
    "DIAMETER_TOO_SMALL",
    "DISTANCE_NEGATIVE",
    "GROOVE_LENGTH",
    "INVALID_SIZE",
    "NOT_FINITE",
    "OBLONG_PROPORTION",
    "OFFSET_TOO_LARGE",
    "OUTSIDE_PART",
    "POINTS_COUNT",
    "RADIUS_TOO_LARGE",
    "RADIUS_TOO_SMALL",
    "RELATIVE_DENOMINATOR",
    "RELATIVE_RANGE",
    "RELATIVE_REFERENCED",
    "RELATIVE_SYNTAX",
    "RELATIVE_UNSUPPORTED",
    "SERIES_COUNT",
    "SERIES_MARGIN",
    "SERIES_STEP",
    "SERIES_TOO_LARGE",
    "SERIES_UNSUPPORTED",
    "SHAPE_TOO_LARGE",
    "SHAPE_TOO_SMALL",
    "SIDES_RANGE",
    "SIDES_TOO_WIDE",
    "TIP_TOO_LONG",
    "TYPED_ANGLE",
    "TYPED_NEGATIVE",
    "WIDENING_NEGATIVE",
    "MachiningError",
    "mm_text",
    "require_finite",
]

NOT_FINITE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Les valeurs de l'usinage doivent être finies.")
DIAMETER_TOO_SMALL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le diamètre doit être d'au moins {minimum} mm."
)
DEPTH_NEGATIVE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La profondeur ne peut pas être négative (0 : débouchant)."
)
WIDENING_NEGATIVE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le diamètre du lamage ou de la fraisure doit être positif ou nul (0 : valeur par défaut).",
)
DIAMETER_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le diamètre ({diameter} mm) ne peut pas dépasser {maximum} mm."
)
OFFSET_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les décalages, marges et pas ne peuvent pas dépasser {maximum} mm."
)
DEPTH_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La profondeur ({depth} mm) dépasse l'épaisseur traversée ({through} mm)."
)
TIP_TOO_LONG: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La pointe du foret ({depth} mm de trou et {tip} mm de pointe) dépasse l'épaisseur "
    "traversée ({through} mm).",
)
COUNTERBORE_DIAMETER: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le diamètre du lamage doit dépasser celui du trou ({diameter} mm)."
)
COUNTERBORE_DEPTH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La profondeur du lamage doit être inférieure à celle du trou ({depth} mm)."
)
COUNTERSINK_DIAMETER: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le diamètre de la fraisure doit dépasser celui du trou ({diameter} mm) d'au moins {gap} mm.",
)
COUNTERSINK_ANGLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'angle de la fraisure doit être compris entre {minimum}° et {maximum}°."
)
COUNTERSINK_DEPTH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La fraisure ({cone} mm de profondeur) doit être moins profonde que le trou ({depth} mm).",
)
SERIES_COUNT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une série compte au moins 1 élément et {maximum} au plus."
)
SERIES_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une série compte {maximum} éléments au plus ({count} demandés)."
)
SERIES_MARGIN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le pas et les marges d'une série ne peuvent pas être négatifs."
)
SERIES_STEP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'entraxe ({step} mm) doit être d'au moins {minimum} mm (taille de l'usinage + 2 mm).",
)
OUTSIDE_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'usinage est entièrement hors de la pièce : rien n'est usiné."
)
INVALID_SIZE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les cotes de la pièce doivent être finies et supérieures à 0."
)
SHAPE_TOO_SMALL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les cotes de la forme doivent être d'au moins {minimum} mm."
)
SHAPE_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les cotes de la forme ne peuvent pas dépasser {maximum} mm."
)
RADIUS_TOO_SMALL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Un rayon d'angle vaut 0 (angle vif) ou au moins {minimum} mm."
)
RADIUS_TOO_LARGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Le rayon d'angle ({radius} mm) est trop grand pour les côtés voisins."
)
SIDES_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Un polygone régulier compte de {minimum} à {maximum} côtés."
)
ANGLE_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'angle doit être compris entre {minimum}° et {maximum}°."
)
OBLONG_PROPORTION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Un oblong est au moins aussi long que large."
)
POINTS_COUNT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Un contour par points compte de {minimum} à {maximum} points."
)
CONTOUR_INVALID: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le contour est impossible (points confondus ou alignés, côtés qui se recoupent).",
)
GROOVE_LENGTH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Les distances aux bouts ({start} et {end} mm) ne laissent pas de longueur à la rainure.",
)
CORNER_NONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Choisissez au moins un coin.")
CORNER_OVERLAP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les coins se recoupent ou dépassent la face : réduisez leurs cotes."
)
DISTANCE_NEGATIVE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une distance ne peut pas être négative (0 : rainure filante)."
)
TYPED_ANGLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Valeur refusée : l'angle doit rester entre -{limit} et {limit} degrés."
)
TYPED_NEGATIVE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Valeur refusée : une cote tapée ne peut pas être négative."
)
SERIES_UNSUPPORTED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cette découpe ne se répète que le long de son bord ou perpendiculairement à sa rainure.",
)
RELATIVE_RANGE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Valeur refusée : un pourcentage ou une fraction doit rester entre 0 et 100 % (0 et 1).",
)
RELATIVE_DENOMINATOR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Valeur refusée : le dénominateur d'une fraction est un entier de 1 à {maximum}.",
)
RELATIVE_SYNTAX: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {text} » n'est ni un pourcentage (50 %) ni une fraction (1/3)."
)
COMPUTED_AXIS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cote calculée : deux cotes sont déjà fixées sur cet axe ; libérez-en une pour fixer "
    "ou saisir celle-ci.",
)
COMPUTED_POSITION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cote calculée : l'autre cote de position est déjà fixée (elles mesurent le même point) ; "
    "libérez-la pour fixer ou saisir celle-ci.",
)
SIDES_TOO_WIDE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Valeur refusée : les deux cotes fixées ne laisseraient pas {minimum} mm à la forme.",
)
RELATIVE_UNSUPPORTED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cette cote ne se donne pas en pourcentage ni en fraction : tapez des millimètres. "
    "Seuls les positions, la longueur et la largeur d'une forme le permettent.",
)
RELATIVE_REFERENCED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Cette cote suit une autre pièce : détachez-la (✕) avant de la donner en pourcentage "
    "ou en fraction.",
)


class MachiningError(TemplatedError):
    """Usinage impossible ; message = gabarit français (``QT_TRANSLATE_NOOP``) rempli."""


_DECIMALS: Final = (4, 6, 9)  # décimales essayées, de la plus courte à la plus fine
_PLAIN_LIMIT: Final = 1e15


def _plain(value: float, decimals: int) -> str:
    """``value`` à ``decimals`` décimales, sans zéros inutiles."""
    text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def mm_text(value: float, against: float | None = None) -> str:
    """Cote en mm pour un message : sans zéros inutiles (``8``, ``12.5``), jusqu'à 4 décimales.

    ``against`` : la borne que ``value`` dépasse. Si les deux s'écrivent pareil à 4 décimales
    (``200.0001`` et ``200`` ne se distinguent plus à 2), les décimales sont ajoutées jusqu'à ce
    qu'ils diffèrent, pour que le message ne se contredise pas (« 200 mm ne peut pas dépasser
    200 mm »)."""
    if not math.isfinite(value) or abs(value) >= _PLAIN_LIMIT:
        return f"{value:.4g}"
    for decimals in _DECIMALS:
        text = _plain(value, decimals)
        if against is None or text != _plain(against, decimals):
            return text
    return text


def require_finite(*values: float) -> None:
    """``MachiningError`` si une valeur n'est pas un nombre fini."""
    if not all(math.isfinite(value) for value in values):
        raise MachiningError(NOT_FINITE, {})
