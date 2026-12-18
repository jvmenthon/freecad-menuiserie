# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes ancrées : une référence (début, centre, fin) et un décalage sur un axe (spéc. § 5)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Final

from freecad.menuiserie.core.machining._errors import (
    OFFSET_TOO_LARGE,
    MachiningError,
    mm_text,
    require_finite,
)

__all__ = ["MAX_OFFSET_MM", "Anchor", "Anchored"]

MAX_OFFSET_MM: Final = 10_000.0  # décalages, marges et pas (spécification § 10)


class Anchor(str, Enum):
    """Référence d'une cote sur un axe ; les valeurs sont persistées : jamais renommées."""

    START = "start"
    CENTER = "center"
    END = "end"


@dataclass(frozen=True)
class Anchored:
    """Position sur un axe de la face : ``offset`` mm depuis ``reference``.

    ``START`` : le décalage se mesure depuis le début vers l'intérieur ; ``END`` : depuis la fin
    vers l'intérieur (position = étendue - décalage, « 50 mm de la fin » reste à 50 mm du bout
    quand la pièce s'allonge) ; ``CENTER`` : positif dans le sens de l'axe (milieu + décalage).
    """

    reference: Anchor = Anchor.CENTER
    offset: float = 0.0

    def __post_init__(self) -> None:
        require_finite(self.offset)
        if abs(self.offset) > MAX_OFFSET_MM:
            raise MachiningError(OFFSET_TOO_LARGE, {"maximum": mm_text(MAX_OFFSET_MM)})

    def resolve(self, extent: float) -> float:
        """Position (mesurée depuis le début de l'axe) pour une étendue de ``extent`` mm."""
        if self.reference is Anchor.START:
            return self.offset
        if self.reference is Anchor.END:
            return extent - self.offset
        return extent / 2 + self.offset

    @property
    def direction(self) -> int:
        """Sens (+1 ou -1) dans lequel une série s'éloigne de la référence vers l'intérieur."""
        return -1 if self.reference is Anchor.END else 1
