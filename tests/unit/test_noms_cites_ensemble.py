# SPDX-License-Identifier: LGPL-2.1-or-later
"""Noms que les liaisons d'un ensemble peuvent citer (``furniture_scope.py``, mineur M5)."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


@pytest.fixture(name="scope")
def scope_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.furniture_scope")


def obj(name: str) -> types.SimpleNamespace:
    return types.SimpleNamespace(Name=name)


def test_membres_sous_ensembles_et_distances_sont_cites(
    scope: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    outer, inner = obj("Bureau"), obj("Tiroir")
    member, nested, outsider = obj("WoodPart001"), obj("WoodPart002"), obj("Autre")
    document = types.SimpleNamespace(Objects=[outer, inner, member, nested, outsider])
    for item in (outer, inner, member, nested, outsider):
        item.Document = document
    parents = {"WoodPart001": [outer], "WoodPart002": [inner, outer], "Tiroir": [outer]}
    monkeypatch.setattr(scope, "furniture_of", lambda o: {"WoodPart001": outer}.get(o.Name))
    monkeypatch.setattr(scope, "ancestors", lambda o: parents.get(o.Name, []))
    monkeypatch.setattr(scope, "distances_of", lambda f: [obj("Distance")] if f is outer else [])
    names = scope.cited_names(member)
    assert names == {"WoodPart001", "WoodPart002", "Tiroir", "Distance"}
    assert "Autre" not in names


def test_orphelin_sans_ensemble_garde_la_normalisation_complete(
    scope: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scope, "furniture_of", lambda _o: None)
    assert scope.cited_names(obj("WoodPart001")) is None
