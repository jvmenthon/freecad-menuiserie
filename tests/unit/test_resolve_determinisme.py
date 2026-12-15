# SPDX-License-Identifier: LGPL-2.1-or-later
"""Déterminisme et isolement du résolveur générique (``kit/resolve``, ADR 0074)."""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import TypeVar

import pytest

from freecad.menuiserie.kit.resolve import LoopPolicy, Problem
from tests.unit.aides import ROOT, imported_modules
from tests.unit.aides_resolve import caisson_problem, run, tablette_problem

T = TypeVar("T")
RESOLVE = ROOT / "freecad" / "menuiserie" / "kit" / "resolve"
OWN = "freecad.menuiserie.kit.resolve"
FORBIDDEN = {"FreeCAD", "FreeCADGui", "Part", "pivy", "PySide", "PySide2", "PySide6", "shiboken6"}


def _shuffled(problem: Problem, seed: int) -> Problem:
    rng = random.Random(seed)  # noqa: S311 - ordre de test, pas de sécurité

    def mix(items: tuple[T, ...]) -> tuple[T, ...]:
        copy = list(items)
        rng.shuffle(copy)
        return tuple(copy)

    return Problem(
        pieces=mix(problem.pieces),
        links=mix(problem.links),
        welds=mix(problem.welds),
        rigidities=mix(problem.rigidities),
        blocks=mix(problem.blocks),
        imposed=mix(problem.imposed),
    )


@pytest.mark.parametrize("policy", [None, LoopPolicy.KEEP_OUTSIDE, LoopPolicy.KEEP_INSIDE])
@pytest.mark.parametrize("build", [tablette_problem, caisson_problem])
def test_ordre_d_entree_sans_effet(build: Callable[[], Problem], policy: LoopPolicy | None) -> None:
    """Données mélangées : même résultat, actions dans le même ordre."""
    problem = build()
    expected = run(problem, policy)
    for seed in range(20):
        assert run(_shuffled(problem, seed), policy) == expected


def test_actions_triees_par_piece() -> None:
    """Les actions sont triées par identifiant de pièce."""
    solution = run(caisson_problem(), LoopPolicy.KEEP_OUTSIDE)
    pieces = [a.piece for a in solution.actions]
    assert pieces == sorted(pieces)


def test_resolve_n_importe_que_lui_meme() -> None:
    """``kit/resolve`` : ni FreeCAD, ni Qt, ni ``freecad.menuiserie`` hors de lui (plus strict
    que ``kit/config``)."""
    files = sorted(RESOLVE.rglob("*.py"))
    assert files
    for path in files:
        modules = imported_modules(path)
        assert not {m.split(".")[0] for m in modules} & FORBIDDEN, path.name
        outside = [m for m in modules if m.split(".")[0] == "freecad" and not m.startswith(OWN)]
        assert not outside, (path.name, outside)
        assert len(path.read_text(encoding="utf-8").splitlines()) < 400, path.name
