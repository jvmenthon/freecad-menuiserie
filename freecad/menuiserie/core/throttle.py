# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cadence d'application d'un geste (au plus N fois par seconde), sans FreeCAD ni Qt.

Utilitaire pur, partagé par le glissement (``gui/drag``) et les panneaux de tâche : l'appelant
fournit l'heure (``now``, en secondes), le module ne lit aucune horloge.
"""

from __future__ import annotations

from typing import Final

__all__ = ["MAX_RATE", "Throttle"]

MAX_RATE: Final = 30  # recalculs de la brute par seconde (poignée)


class Throttle:
    """Cadence : au plus ``rate`` applications par seconde. :meth:`ready` dit s'il est temps
    d'appliquer (à l'instant ``now``, en secondes) et le note ; :meth:`wait` donne le délai
    restant avant la prochaine."""

    def __init__(self, rate: int = MAX_RATE) -> None:
        if rate <= 0:
            raise ValueError("Throttle.rate : valeur strictement positive attendue")
        self._interval = 1.0 / rate
        self._last: float | None = None

    def ready(self, now: float) -> bool:
        """Vrai (et l'instant est noté) si la dernière application date d'au moins un intervalle."""
        if self._last is not None and now - self._last < self._interval:
            return False
        self._last = now
        return True

    def wait(self, now: float) -> float:
        """Secondes à attendre avant la prochaine application (0 si l'on peut déjà appliquer)."""
        if self._last is None:
            return 0.0
        return max(0.0, self._interval - (now - self._last))
