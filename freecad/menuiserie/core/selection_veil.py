# SPDX-License-Identifier: LGPL-2.1-or-later
"""Voile de sélection d'une pièce texturée (ADR 0086, choix de jv du 2026-12-11).

Sous FreeCAD 26.3, une pièce texturée sélectionnée entière montre le bois multiplié par la couleur
de sélection. L'atelier pose à la place un voile : couleur de sélection mélangée au bois, avec la
même transparence que la pièce en édition (``EDIT_TRANSPARENCY``). Logique pure : couleur lue dans
les préférences de FreeCAD, opacité du voile, pièces sélectionnées entières.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from freecad.menuiserie.core.display_layers import EDIT_TRANSPARENCY

__all__ = [
    "DEFAULT_SELECTION_COLOR",
    "VEIL_OPACITY",
    "WholeSelection",
    "rgb_of_packed",
    "whole_objects",
]

# Couleur de sélection par défaut de FreeCAD 26.3 (préférence View/SelectionColor, RGBA sur 32
# bits ; Gui/Selection/SelectionColors.h : bleu 0, 171, 255).
DEFAULT_SELECTION_COLOR: Final = 0x00ABFFFF
# Part de la couleur dans le voile : le voile est transparent comme une pièce en édition.
VEIL_OPACITY: Final = 1.0 - EDIT_TRANSPARENCY / 100.0
_BYTE: Final = 0xFF
_MAX_PACKED: Final = 0xFFFFFFFF

WholeSelection = tuple[str, str]  # (document, objet) sélectionné entier


def rgb_of_packed(packed: int) -> tuple[float, float, float]:
    """Composantes rouge, vert, bleu (0 à 1) d'une couleur RGBA de FreeCAD sur 32 bits ; une
    valeur hors bornes donne la couleur par défaut."""
    if not 0 <= packed <= _MAX_PACKED:
        packed = DEFAULT_SELECTION_COLOR
    red, green, blue = ((packed >> shift & _BYTE) / _BYTE for shift in (24, 16, 8))
    return red, green, blue


def whole_objects(selection: Iterable[tuple[str, str, tuple[str, ...]]]) -> set[WholeSelection]:
    """Objets sélectionnés entiers parmi ``(document, objet, sous-éléments)`` : ceux dont aucun
    sous-élément (face, arête, sommet) n'est choisi."""
    return {(doc, name) for doc, name, subs in selection if not any(subs)}
