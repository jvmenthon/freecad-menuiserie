# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre de crochets des proxys de base (ADR 0081, audit du 2026-12-06, F2, F3, F10)."""

from __future__ import annotations

import importlib
import importlib.util
import sys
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


# --- Crochets isolés (restauration), réinitialisation, composition (revue de la PR #303) ------


def test_crochet_isole_appelle_les_suivants_et_consigne_l_erreur(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with simulated_freecad(monkeypatch) as report:
        hook_class = importlib.import_module("freecad.menuiserie.features.hooks").Hook
        calls: list[str] = []

        def failing(_obj: object) -> None:
            raise ValueError("document retouché")

        hook = hook_class(isolated=True)
        hook.register(failing, priority=-1)
        hook.register(lambda _obj: calls.append("suite"))
        hook.run(object())
        assert calls == ["suite"]
        assert len(report) == 1
        assert "failing" in report[0] and "ValueError" in report[0] and "retouché" in report[0]


def test_crochet_isole_laisse_passer_les_interruptions(hook_class: Any) -> None:
    def interrupted() -> None:
        raise KeyboardInterrupt

    hook = hook_class(isolated=True)
    hook.register(interrupted)
    with pytest.raises(KeyboardInterrupt):
        hook.run()


def test_les_crochets_de_restauration_sont_isoles_les_autres_non(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with simulated_freecad(monkeypatch):
        hooks = importlib.import_module("freecad.menuiserie.features.hooks")
        for registry in (hooks.PARTS, hooks.FURNITURE, hooks.REPEATS, hooks.JOINTS):
            assert registry.restored.isolated is True
            assert not any(
                getattr(registry, name).isolated for name in ("changed", "executed", "removed")
            )


def test_reinitialisation_et_restauration_des_registres(monkeypatch: pytest.MonkeyPatch) -> None:
    with simulated_freecad(monkeypatch):
        importlib.import_module("freecad.menuiserie.features")
        hooks = importlib.import_module("freecad.menuiserie.features.hooks")
        before = hooks.FURNITURE.removed.handlers()
        assert before
        with hooks.isolated_registries():
            hooks.reset_registries()
            assert hooks.FURNITURE.removed.handlers() == ()
            hooks.PARTS.changed.register(lambda *_: None)
        assert hooks.FURNITURE.removed.handlers() == before
        assert len(hooks.PARTS.changed.handlers()) == 1  # l'inscrit du test a disparu


def counts(registry: Any) -> dict[str, int]:
    names = ("restored", "changed", "executed", "removed", "released")
    return {name: len(getattr(registry, name).handlers()) for name in names}


EXPECTED_REGISTRATIONS = {
    "PARTS": {"restored": 1, "changed": 1, "executed": 0, "removed": 2, "released": 0},
    "SHAPED_PARTS": {"restored": 1, "changed": 0, "executed": 0, "removed": 0, "released": 0},
    "FURNITURE": {"restored": 1, "changed": 1, "executed": 0, "removed": 2, "released": 1},
    "REPEATS": {"restored": 1, "changed": 0, "executed": 1, "removed": 1, "released": 0},
    "DISTANCES": {"restored": 0, "changed": 0, "executed": 0, "removed": 1, "released": 0},
    "JOINTS": {"restored": 1, "changed": 0, "executed": 0, "removed": 1, "released": 0},
    "MACHININGS": {"restored": 1, "changed": 0, "executed": 0, "removed": 1, "released": 0},
}


def test_le_paquet_inscrit_les_regles_dans_chaque_crochet(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un module ``*_hooks`` oublié dans ``features/__init__.py`` change ces nombres (audit de la
    PR #303, testeur M1)."""
    with simulated_freecad(monkeypatch):
        importlib.import_module("freecad.menuiserie.features")
        hooks = importlib.import_module("freecad.menuiserie.features.hooks")
        found = {name: counts(getattr(hooks, name)) for name in EXPECTED_REGISTRATIONS}
        assert found == EXPECTED_REGISTRATIONS


def test_sans_freecad_rien_n_est_inscrit(monkeypatch: pytest.MonkeyPatch) -> None:
    before = set(sys.modules)
    monkeypatch.delitem(sys.modules, "FreeCAD", raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda *_a, **_k: None)
    try:
        importlib.import_module("freecad.menuiserie.features")
        loaded = set(sys.modules) - before
        assert not {name for name in loaded if name.endswith("_hooks")}
        assert "freecad.menuiserie.features.hooks" not in loaded
    finally:
        for name in set(sys.modules) - before:
            if name.startswith("freecad.menuiserie.features"):
                del sys.modules[name]
        parent = sys.modules.get("freecad.menuiserie")
        if parent is not None and hasattr(parent, "features"):
            delattr(parent, "features")
