# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ordonnanceur des travaux reportés (ADR 0078) : posé par l'interface, absent sans elle."""

from __future__ import annotations

from collections.abc import Callable

from freecad.menuiserie.core import deferred


def test_aucun_ordonnanceur_par_defaut() -> None:
    assert deferred.scheduler() is None


def test_ordonnanceur_pose_puis_retire() -> None:
    runs: list[Callable[[], None]] = []
    deferred.defer_with(runs.append)
    schedule = deferred.scheduler()
    assert schedule is not None
    done: list[int] = []
    schedule(lambda: done.append(1))
    assert done == [] and len(runs) == 1  # rien avant que l'interface ne le lance
    runs[0]()
    assert done == [1]
    deferred.defer_with(None)
    assert deferred.scheduler() is None


def test_l_ordonnanceur_pose_par_un_test_est_retire_par_la_fixture_commune_1() -> None:
    deferred.defer_with(lambda run: run())
    assert deferred.scheduler() is not None


def test_l_ordonnanceur_pose_par_un_test_est_retire_par_la_fixture_commune_2() -> None:
    """Joue après le précédent (ordre du fichier) : ``tests/conftest.py`` a remis ``None``."""
    assert deferred.scheduler() is None
