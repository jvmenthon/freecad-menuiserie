# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exécution par paquets d'une vérification dans la boucle d'événements de Qt (ADR 0085).

Pas de fil d'exécution : OpenCASCADE et le document ne sont pas sûrs entre fils. Une minuterie
appelle :meth:`InterferenceCheck.step` pendant un budget de temps, puis rend la main à Qt
(progression, bouton « Annuler »). Le document est lu une fois, au départ de la vérification.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Final

import FreeCAD as App
from PySide import QtCore

from freecad.menuiserie.core.interference import DEFAULT_BUDGET_S, InterferenceCheck, Progress

__all__ = ["CheckRunner"]

_INTERVAL_MS: Final = 0  # paquet suivant dès que Qt a traité ses événements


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
        """Lance ``check`` (celle en cours est abandonnée)."""
        self._current = (doc_name, check)
        self._on_progress(check.progress)
        self._timer.start()

    def cancel(self) -> None:
        """Abandonne la vérification en cours (sans rapport)."""
        self._timer.stop()
        self._current = None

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
