# SPDX-License-Identifier: LGPL-2.1-or-later
"""Relecture d'un profil d'arête : une famille inconnue n'est pas remplacée en silence (c3)."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


@pytest.fixture(name="module")
def edge_profile(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    with simulated_freecad(monkeypatch) as report:
        module = importlib.import_module("freecad.menuiserie.features.edge_profile")
        yield types.SimpleNamespace(module=module, report=report)


class FakeProfile:
    """Profil dont l'énumération ``Family`` est celle de l'ancien code (autre liste)."""

    Label = "Chant avant"
    PropertiesList = ("Family",)

    def __init__(self, family: str, enumerations: object) -> None:
        self.Family = family
        self._enumerations = enumerations

    def getEnumerationsOfProperty(self, _name: str) -> object:
        return self._enumerations

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "Family" and isinstance(value, list):  # nouvelle liste de choix
            object.__setattr__(self, "_enumerations", value)
            return
        object.__setattr__(self, name, value)


def test_famille_inconnue_remplacee_avec_avertissement(module: types.SimpleNamespace) -> None:
    choices = module.module.CHOICES["Family"]
    profile = FakeProfile("Ancienne", ["Ancienne"])
    module.module.restore_choices(profile)
    assert profile.Family == choices[0]
    assert len(module.report) == 1 and "Ancienne" in module.report[0]


def test_famille_connue_gardee_sans_avertissement(module: types.SimpleNamespace) -> None:
    choices = module.module.CHOICES["Family"]
    profile = FakeProfile(choices[1], ["Autre", choices[1]])
    module.module.restore_choices(profile)
    assert profile.Family == choices[1]
    assert module.report == []


def test_liste_deja_a_jour_ne_change_rien(module: types.SimpleNamespace) -> None:
    choices = module.module.CHOICES["Family"]
    profile = FakeProfile(choices[2], choices)
    module.module.restore_choices(profile)
    assert profile.Family == choices[2] and module.report == []
