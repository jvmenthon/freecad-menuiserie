# SPDX-License-Identifier: LGPL-2.1-or-later
"""Préréglages de perçage : ligne système 32 (spécification § 4.4)."""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import Face
from freecad.menuiserie.core.machining._holes import HoleFamily, HoleParams
from freecad.menuiserie.core.machining._series import Series, SeriesDirection, SeriesKind, Spacing

__all__ = [
    "SYSTEM32_DEPTH_MM",
    "SYSTEM32_DIAMETER_MM",
    "SYSTEM32_FIRST_MM",
    "SYSTEM32_STEP_MM",
    "system32",
]

SYSTEM32_STEP_MM: Final = 32.0
SYSTEM32_FIRST_MM: Final = 37.0  # premier trou, depuis le chant choisi
SYSTEM32_DIAMETER_MM: Final = 5.0
SYSTEM32_DEPTH_MM: Final = 12.0  # trou borgne de taquet (la spécification ne le fixe pas)
_ACROSS: Final = Anchored(Anchor.START, SYSTEM32_FIRST_MM)


def system32(
    face: Face,
    count: int,
    along: SeriesDirection = SeriesDirection.U,
    from_end: bool = False,
    across: Anchored = _ACROSS,
) -> Drilling:
    """Ligne de ``count`` trous Ø 5 au pas de 32 mm le long de ``along``, le premier à 37 mm du
    chant de début (ou de fin si ``from_end``) ; ``across`` place la ligne sur l'autre axe (37 mm
    du début par défaut). Les trous sont borgnes (12 mm)."""
    along_anchor = Anchored(Anchor.END if from_end else Anchor.START, SYSTEM32_FIRST_MM)
    spacing = Spacing(count, SYSTEM32_STEP_MM)
    on_u = along is SeriesDirection.U
    return Drilling(
        HoleFamily.HOLE,
        face,
        along_anchor if on_u else across,
        across if on_u else along_anchor,
        HoleParams(SYSTEM32_DIAMETER_MM, SYSTEM32_DEPTH_MM),
        Series(SeriesKind.LINE, along, spacing, spacing),
    )
