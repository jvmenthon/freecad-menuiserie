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
    "COUNTERBORE_DEPTH",
    "COUNTERBORE_DIAMETER",
    "COUNTERSINK_ANGLE",
    "COUNTERSINK_DEPTH",
    "COUNTERSINK_DIAMETER",
    "DEPTH_NEGATIVE",
    "DEPTH_TOO_LARGE",
    "DIAMETER_TOO_LARGE",
    "DIAMETER_TOO_SMALL",
    "INVALID_SIZE",
    "NOT_FINITE",
    "OFFSET_TOO_LARGE",
    "OUTSIDE_PART",
    "SERIES_COUNT",
    "SERIES_MARGIN",
    "SERIES_STEP",
    "SERIES_TOO_LARGE",
    "TIP_TOO_LONG",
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
    "L'entraxe ({step} mm) doit être d'au moins {minimum} mm (diamètre du perçage + 2 mm).",
)
OUTSIDE_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'usinage est entièrement hors de la pièce : rien n'est usiné."
)
INVALID_SIZE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les cotes de la pièce doivent être finies et supérieures à 0."
)


class MachiningError(TemplatedError):
    """Usinage impossible ; message = gabarit français (``QT_TRANSLATE_NOOP``) rempli."""


def mm_text(value: float) -> str:
    """Cote en mm pour un message : sans zéros inutiles (``8``, ``12.5``)."""
    text = f"{value:.4g}"
    return f"{value:.0f}" if "e" in text and abs(value) < 1e15 else text


def require_finite(*values: float) -> None:
    """``MachiningError`` si une valeur n'est pas un nombre fini."""
    if not all(math.isfinite(value) for value in values):
        raise MachiningError(NOT_FINITE, {})
