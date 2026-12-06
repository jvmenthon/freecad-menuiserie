# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre de crochets des proxys de base (ADR 0081, audit du 2026-12-06, F2, F3, F10)."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


@pytest.fixture
def hook_class(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """``Hook`` importé sur un FreeCAD simulé (les modules importés sont retirés ensuite)."""
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.hooks").Hook


def test_les_inscrits_sont_appeles_par_priorite_puis_par_ordre(hook_class: Any) -> None:
    calls: list[str] = []
    hook = hook_class()
    hook.register(lambda _: calls.append("b"))
    hook.register(lambda _: calls.append("a"), priority=-1)
    hook.register(lambda _: calls.append("c"))
    hook.run("x")
    assert calls == ["a", "b", "c"]


def test_reinscrire_la_meme_fonction_est_sans_effet(hook_class: Any) -> None:
    calls: list[int] = []

    def handler() -> None:
        calls.append(1)

    hook = hook_class()
    hook.register(handler)
    assert hook.register(handler) is handler
    hook.run()
    assert calls == [1]


def test_un_crochet_sans_inscrit_ne_fait_rien(hook_class: Any) -> None:
    hook_class().run(1)


def test_une_exception_d_un_inscrit_remonte_et_arrete_les_suivants(hook_class: Any) -> None:
    calls: list[str] = []

    def failing() -> None:
        raise ValueError("boum")

    hook = hook_class()
    hook.register(failing)
    hook.register(lambda: calls.append("suite"))
    with pytest.raises(ValueError, match="boum"):
        hook.run()
    assert calls == []


@pytest.fixture
def reference(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    """``shaped_hooks`` sur un FreeCAD simulé, avec ``shaped_form`` remplaçable."""
    with simulated_freecad(monkeypatch) as report:
        shaped_hooks = importlib.import_module("freecad.menuiserie.features.shaped_hooks")

        monkeypatch.setattr(shaped_hooks, "read_bounds", lambda *_: None)
        monkeypatch.setattr(shaped_hooks, "is_copy", lambda _obj: False)
        yield types.SimpleNamespace(module=shaped_hooks, report=report)


@pytest.mark.parametrize("error", [ValueError("refusée"), TypeError("non pris en charge")])
def test_source_refusee_silencieuse(
    reference: Any, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def refuse(_obj: object) -> None:
        raise error

    monkeypatch.setattr(reference.module, "shaped_form", refuse)
    assert reference.module.initialize_reference(object()) is False
    assert reference.report == []


def test_erreur_inattendue_visible_sans_bloquer_la_reouverture(
    reference: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_obj: object) -> None:
        raise KeyError("bug")

    monkeypatch.setattr(reference.module, "shaped_form", broken)
    assert reference.module.initialize_reference(object()) is False
    assert len(reference.report) == 1 and "KeyError" in reference.report[0]
