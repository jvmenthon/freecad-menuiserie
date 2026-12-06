# SPDX-License-Identifier: LGPL-2.1-or-later
"""Choix mémorisés par l'interface, lus et écrits par ``features/interface_settings`` (J11)."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


class FakeParams:
    """Groupe de paramètres de FreeCAD : ``Get*`` avec valeur par défaut, ``Set*``."""

    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    def GetBool(self, key: str, default: bool) -> bool:  # pylint: disable=invalid-name
        return bool(self.values.get(key, default))

    def GetString(self, key: str, default: str) -> str:  # pylint: disable=invalid-name
        return str(self.values.get(key, default))

    def SetBool(self, key: str, value: bool) -> None:  # pylint: disable=invalid-name
        self.values[key] = value

    def SetString(self, key: str, value: str) -> None:  # pylint: disable=invalid-name
        self.values[key] = value


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    with simulated_freecad(monkeypatch):
        module = importlib.import_module("freecad.menuiserie.features.interface_settings")
        params = FakeParams()
        paths: list[str] = []

        def param_get(path: str) -> FakeParams:
            paths.append(path)
            return params

        monkeypatch.setattr(module.App, "ParamGet", param_get)
        yield types.SimpleNamespace(module=module, params=params, paths=paths)


def test_panneau_structure_ferme_par_l_utilisateur(settings: Any) -> None:
    assert settings.module.structure_closed_by_user() is False
    settings.module.remember_structure_closed(True)
    assert settings.module.structure_closed_by_user() is True
    assert settings.params.values == {"StructureClosedByUser": True}


def test_dessin_prefere_des_chants(settings: Any) -> None:
    assert settings.module.stored_edge_view("net") == "net"
    settings.module.remember_edge_view("box")
    assert settings.module.stored_edge_view("net") == "box"
    assert settings.params.values == {"EdgeFinishView": "box"}


def test_format_de_csv_choisi(settings: Any) -> None:
    assert settings.module.stored_csv_format() == ""
    settings.module.remember_csv_format("international")
    assert settings.module.stored_csv_format() == "international"
    assert settings.params.values == {"CutListCsvFormat": "international"}


def test_chemin_des_preferences_de_l_atelier(settings: Any) -> None:
    settings.module.remember_csv_format("x")
    assert set(settings.paths) == {"User parameter:BaseApp/Preferences/Mod/Menuiserie"}
