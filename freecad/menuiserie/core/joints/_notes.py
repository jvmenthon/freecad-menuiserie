# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lignes de note des plans cotés propres à un type d'assemblage (audit du 2026-12-06, m3).

Le menuisier règle ses outils sur des angles et des largeurs que l'encombrement d'un usinage ne
donne pas : angle et pente des queues d'aronde, largeur des queues et des griffes, angle d'une
coupe d'onglet, diamètre et longueur des tourillons. Chaque type d'assemblage fournit ses lignes
par la méthode ``note_lines`` de ses valeurs effectives (protocole :class:`NoteSource`) : ajouter
un assemblage ne demande aucune modification de ``core/drawing``, qui ne connaît que ce protocole.
Module privé : ``core.joints`` en ré-exporte l'interface.
"""

from __future__ import annotations

import math
from typing import Final, Protocol, runtime_checkable

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP

__all__ = [
    "MIN_NOTE_ANGLE_DEG",
    "NOTE_TRANSLATED_KEYS",
    "NoteLine",
    "NoteSource",
    "dovetail_note",
    "dowels_note",
    "miter_note",
    "note_lines_of",
    "note_number",
]

NoteLine = tuple[str, dict[str, str]]  # (gabarit à traduire, valeurs)
# Valeurs d'une ligne qui sont elles-mêmes des textes à traduire (mots au singulier ou au pluriel).
NOTE_TRANSLATED_KEYS: Final = ("tails", "dowels")
MIN_NOTE_ANGLE_DEG: Final = 0.05  # en deçà, l'angle est nul pour le menuisier

_DOVETAIL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{label} : flancs des queues à {angle}° (pente 1:{ratio}), {count} {tails} de {tail} en "
    "pointe et {base} à l'épaulement, griffes de {pin}",
)
_DOWELS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} : {count} {dowels} Ø {diameter}, longueur {length}"
)
_TAILS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "queue"),
    QT_TRANSLATE_NOOP("Menuiserie", "queues"),
)
_DOWEL_WORDS: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "tourillon"),
    QT_TRANSLATE_NOOP("Menuiserie", "tourillons"),
)
_MITER: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} : onglet coupé à {angle}°")


@runtime_checkable
class NoteSource(Protocol):
    """Valeurs effectives d'un assemblage qui ont des lignes de note propres."""

    def note_lines(self, label: str, is_host: bool) -> list[NoteLine]:
        """Lignes de l'assemblage ``label`` ; ``is_host`` : la pièce dessinée en est l'hôte."""


def note_lines_of(values: object, label: str, is_host: bool) -> list[NoteLine]:
    """Lignes propres à l'assemblage ``label`` d'après ses valeurs effectives ``values`` ; vide
    pour un type sans réglage particulier (tenon, rainure, feuillure… : l'encombrement suffit)."""
    return values.note_lines(label, is_host) if isinstance(values, NoteSource) else []


def note_number(value: float) -> str:
    """Valeur au dixième, écrite à la française (« 14,5 »)."""
    rounded = round(value, 1)
    return f"{0.0 if rounded == 0 else rounded:g}".replace(".", ",")


def dovetail_note(
    label: str, angle: float, count: int, tail: float, base: float, pin: float
) -> list[NoteLine]:
    """Angle et pente des flancs, largeur des queues et des griffes (rien sous 0,05°)."""
    if angle <= MIN_NOTE_ANGLE_DEG:
        return []
    values = {
        "label": label,
        "angle": note_number(angle),
        "ratio": note_number(1.0 / math.tan(math.radians(angle))),
        "count": str(count),
        "tails": _TAILS[count > 1],
        "tail": note_number(tail),
        "base": note_number(base),
        "pin": note_number(pin),
    }
    return [(_DOVETAIL, values)]


def dowels_note(label: str, count: int, diameter: float, length: float) -> list[NoteLine]:
    """Nombre, diamètre et longueur des tourillons."""
    values = {
        "label": label,
        "count": str(count),
        "dowels": _DOWEL_WORDS[count > 1],
        "diameter": note_number(diameter),
        "length": note_number(length),
    }
    return [(_DOWELS, values)]


def miter_note(label: str, angle: float) -> list[NoteLine]:
    """Angle de la coupe d'onglet de la pièce dessinée."""
    return [(_MITER, {"label": label, "angle": note_number(angle)})]
