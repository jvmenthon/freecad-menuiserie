# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exécution par paquets d'une vérification dans la boucle d'événements de Qt (ADR 0085).

Pas de fil d'exécution : OpenCASCADE et le document ne sont pas sûrs entre fils. Une minuterie
appelle :meth:`InterferenceCheck.step` pendant un budget de temps, puis rend la main à Qt
(progression, bouton « Annuler »). La lecture du document fait partie des paquets : elle est
annulable et montre sa progression comme les mesures. :class:`Debounce` regroupe une rafale de
demandes (recalculs du document) en une seule, après une pause.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Final

import FreeCAD as App
from PySide import QtCore

from freecad.menuiserie.core.interference import DEFAULT_BUDGET_S, InterferenceCheck, Progress

__all__ = ["CheckRunner", "Debounce"]

_INTERVAL_MS: Final = 0  # paquet suivant dès que Qt a traité ses événements


class Debounce:
    """Exécute ``action`` une fois, ``delay_ms`` après la dernière demande : chaque demande
    relance la minuterie, donc une rafale (recalculs en série d'un glissement) n'en déclenche
    qu'une, après la pause. La minuterie appartient à ``parent`` : détruite avec lui, jamais
    rappelée après sa destruction."""

    def __init__(self, parent: QtCore.QObject, delay_ms: int, action: Callable[[], None]) -> None:
        self._timer = QtCore.QTimer(parent)
        self._timer.setSingleShot(True)
        self._timer.setInterval(delay_ms)
        self._timer.timeout.connect(action)

    @property
    def pending(self) -> bool:
        """Vrai si l'action est attendue."""
        return bool(self._timer.isActive())

    def request(self) -> None:
        """Demande l'action, après une pause de ``delay_ms`` sans nouvelle demande."""
        self._timer.start()

    def cancel(self) -> None:
        """Annule l'action attendue."""
        self._timer.stop()


class CheckRunner:
    """Fait avancer une vérification à la fois ; une nouvelle remplace celle en cours.

    ``on_progress(progress)`` après chaque paquet ; ``on_done(doc_name, check)`` quand le rapport
    est prêt ; ``on_failed(doc_name)`` si le calcul lève une erreur (écrite dans la vue rapport,
    jamais relancée dans la boucle de Qt)."""

    def __init__(
        self,
        parent: QtCore.QObject,
        on_progress: Callable[[Progress], None],
        on_done: Callable[[str, InterferenceCheck], None],
        on_failed: Callable[[str], None],
    ) -> None:
        self._on_progress = on_progress
        self._on_done = on_done
        self._on_failed = on_failed
        self._timer = QtCore.QTimer(parent)
        self._timer.setInterval(_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)
        self._current: tuple[str, InterferenceCheck] | None = None

    @property
    def doc_name(self) -> str | None:
        """Document de la vérification en cours, ``None`` si aucune."""
        return None if self._current is None else self._current[0]

    @property
    def running(self) -> bool:
        """Vrai tant qu'une vérification avance."""
        return self._current is not None

    def start(self, doc_name: str, check: InterferenceCheck) -> None:
        """Lance ``check`` ; celle en cours est d'abord annulée explicitement (ses générateurs
        sont fermés : plus aucune étape, plus de lecture du document)."""
        self.cancel()
        self._current = (doc_name, check)
        self._on_progress(check.progress)
        self._timer.start()

    def cancel(self) -> None:
        """Abandonne la vérification en cours (sans rapport)."""
        self._timer.stop()
        current, self._current = self._current, None
        if current is not None:
            current[1].cancel()

    def _tick(self) -> None:
        if self._current is None:
            self._timer.stop()
            return
        doc_name, check = self._current
        try:
            finished = check.step(DEFAULT_BUDGET_S)
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())
            self.cancel()
            self._on_failed(doc_name)
            return
        self._on_progress(check.progress)
        if finished:
            self.cancel()
            self._on_done(doc_name, check)
