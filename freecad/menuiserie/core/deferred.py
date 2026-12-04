# SPDX-License-Identifier: LGPL-2.1-or-later
"""Report d'un travail après l'opération en cours de FreeCAD (ADR 0078).

L'interface pose un ordonnanceur (un ``QTimer.singleShot(0, …)``) au chargement de l'atelier ;
sans interface (script, ``freecadcmd``), il n'y en a pas et l'appelant agit tout de suite. Ce
module ne connaît ni FreeCAD ni Qt : il garde seulement l'ordonnanceur.
"""

from __future__ import annotations

from collections.abc import Callable

__all__ = ["Scheduler", "defer_with", "scheduler"]

Scheduler = Callable[[Callable[[], None]], None]

_current: list[Scheduler | None] = [None]


def defer_with(new: Scheduler | None) -> None:
    """``new(fn)`` appellera ``fn`` une fois l'opération en cours finie ; ``None`` : aucun."""
    _current[0] = new


def scheduler() -> Scheduler | None:
    """Ordonnanceur posé par l'interface, ``None`` sans interface."""
    return _current[0]
