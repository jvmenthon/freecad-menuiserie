# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exécuteur par paquets du tableau de vérification (ADR 0085) sur un Qt simulé : une nouvelle
vérification annule explicitement la précédente, une rafale de demandes n'en fait qu'une, les
infobulles ne sont jamais lues comme du HTML."""

from __future__ import annotations

import types
from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs
from tests.unit.aides_verification import FakeOracle, check_of, plank


class FakeSignal:
    def __init__(self) -> None:
        self.slots: list[Callable[[], None]] = []

    def connect(self, slot: Callable[[], None]) -> None:
        self.slots.append(slot)

    def emit(self) -> None:
        for slot in list(self.slots):
            slot()


class FakeTimer:
    """``QTimer`` : ne tourne pas, se déclenche à la main (``fire``)."""

    def __init__(self, parent: object = None) -> None:
        self.parent = parent
        self.timeout = FakeSignal()
        self.active = False
        self.starts = 0
        self.interval = 0
        self.single = False

    def setInterval(self, value: int) -> None:
        self.interval = value

    def setSingleShot(self, value: bool) -> None:
        self.single = value

    def start(self) -> None:
        self.active = True
        self.starts += 1

    def stop(self) -> None:
        self.active = False

    def isActive(self) -> bool:
        return self.active

    def fire(self) -> None:
        if self.single:
            self.active = False
        self.timeout.emit()


class FakeCheck:
    """Vérification témoin : n'avance qu'à la demande, note son annulation."""

    def __init__(self, steps: int = 2, *, fails: bool = False) -> None:
        self.remaining = steps
        self.fails = fails
        self.cancelled = 0
        self.progress = types.SimpleNamespace(fraction=0.0)

    def step(self, _budget: float) -> bool:
        if self.fails:
            raise RuntimeError("échec simulé")
        self.remaining -= 1
        return self.remaining <= 0

    def cancel(self) -> None:
        self.cancelled += 1


@pytest.fixture
def executor() -> Iterator[Any]:
    """``gui.interference_runner`` sur un FreeCAD et un Qt simulés."""
    qt_core = types.SimpleNamespace(QTimer=FakeTimer, QObject=object)
    stubs: dict[str, Any] = {
        "FreeCAD": MagicMock(),
        "PySide": types.SimpleNamespace(QtCore=qt_core),
    }
    with imported_with_stubs("freecad.menuiserie.gui.interference_runner", stubs) as module:
        yield module


class Witness:
    """Rappels de l'exécuteur, enregistrés."""

    def __init__(self) -> None:
        self.progress: list[object] = []
        self.done: list[tuple[str, object]] = []
        self.failed: list[str] = []


def runner_of(executor: Any) -> tuple[Any, Witness, FakeTimer]:
    witness = Witness()
    runner = executor.CheckRunner(
        object(),
        witness.progress.append,
        lambda name, check: witness.done.append((name, check)),
        witness.failed.append,
    )
    return runner, witness, runner._timer  # pylint: disable=protected-access


def test_une_nouvelle_verification_annule_explicitement_la_precedente(executor: Any) -> None:
    runner, _witness, _timer = runner_of(executor)
    first, second = FakeCheck(), FakeCheck()
    runner.start("A", first)
    assert (first.cancelled, runner.doc_name) == (0, "A")
    runner.start("B", second)
    assert first.cancelled == 1  # annulée, pas seulement oubliée
    assert (second.cancelled, runner.doc_name) == (0, "B")


def test_la_verification_remplacee_ne_calcule_plus_rien(executor: Any) -> None:
    """Avec un vrai moteur : la lecture et les mesures de l'ancienne s'arrêtent."""
    runner, witness, timer = runner_of(executor)
    oracle = FakeOracle()
    old = check_of([plank("a", 0, raw=False), plank("b", 0, 0, 20, raw=False)], oracle=oracle)
    runner.start("A", old)
    runner.start("B", FakeCheck(steps=1))
    timer.fire()
    assert witness.done[0][0] == "B"
    assert not old.step(1.0)
    assert oracle.calls == {"distance": 0, "common": 0, "area": 0}
    with pytest.raises(RuntimeError):
        old.report()


def test_annuler_ferme_la_verification_en_cours(executor: Any) -> None:
    runner, witness, timer = runner_of(executor)
    check = FakeCheck()
    runner.start("A", check)
    runner.cancel()
    assert check.cancelled == 1
    assert not runner.running and not timer.active
    runner.cancel()  # sans effet quand rien ne tourne
    assert check.cancelled == 1
    assert witness.done == [] and witness.failed == []


def test_les_paquets_avancent_puis_le_rapport_est_rendu(executor: Any) -> None:
    runner, witness, timer = runner_of(executor)
    check = FakeCheck(steps=2)
    runner.start("A", check)
    timer.fire()
    assert runner.running and witness.done == []
    timer.fire()
    assert witness.done == [("A", check)]
    assert not runner.running


def test_une_erreur_de_calcul_est_ecrite_et_signalee_sans_remonter(executor: Any) -> None:
    runner, witness, timer = runner_of(executor)
    runner.start("A", FakeCheck(fails=True))
    timer.fire()  # ne lève pas dans la boucle de Qt
    assert witness.failed == ["A"]
    assert not runner.running
    executor.App.Console.PrintError.assert_called_once()


def test_une_rafale_de_demandes_n_en_fait_qu_une_apres_la_pause(executor: Any) -> None:
    calls: list[int] = []
    debounce = executor.Debounce(object(), 300, lambda: calls.append(1))
    timer = debounce._timer  # pylint: disable=protected-access
    assert (timer.interval, timer.single) == (300, True)
    assert not debounce.pending
    for _ in range(3):  # trois recalculs en série : la minuterie repart à chaque fois
        debounce.request()
    assert timer.starts == 3 and debounce.pending
    assert calls == []  # rien tant que la pause n'a pas eu lieu
    timer.fire()
    assert calls == [1] and not debounce.pending


def test_demande_annulee_ne_declenche_rien(executor: Any) -> None:
    calls: list[int] = []
    debounce = executor.Debounce(object(), 300, lambda: calls.append(1))
    debounce.request()
    debounce.cancel()
    assert not debounce.pending and calls == []
