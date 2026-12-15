# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pose des ViewProviders par l'api (``_api/_views.attach``, audit du 2026-12-06, F4)."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any, ClassVar

import pytest

from tests.unit.aides_freecad import simulated_freecad


class FakeProvider:
    """ViewProvider simulé : se pose lui-même comme ``Proxy`` de la vue."""

    created: ClassVar[list[object]] = []

    def __init__(self, view_object: Any) -> None:
        view_object.Proxy = self
        self.created.append(view_object)


@pytest.fixture
def views(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    """``_api._views`` sur un FreeCAD simulé, avec un module de ViewProvider factice."""
    FakeProvider.created = []
    with simulated_freecad(monkeypatch):
        module = importlib.import_module("freecad.menuiserie._api._views")
        fake = types.SimpleNamespace(FakeProvider=FakeProvider)
        asked: list[str] = []

        def import_module(name: str) -> Any:
            asked.append(name)
            return fake

        monkeypatch.setattr(module.importlib, "import_module", import_module)
        yield types.SimpleNamespace(module=module, asked=asked)


def part(view: object | None) -> Any:
    return types.SimpleNamespace(ViewObject=view)


def test_sans_interface_rien_n_est_pose_ni_importe(views: Any) -> None:
    views.module.App.GuiUp = False
    views.module.attach(part(types.SimpleNamespace(Proxy=None)), "wood_part", "FakeProvider")
    assert FakeProvider.created == [] and views.asked == []


def test_sans_vue_rien_n_est_pose(views: Any) -> None:
    views.module.App.GuiUp = True
    views.module.attach(part(None), "wood_part", "FakeProvider")
    assert FakeProvider.created == []


def test_le_provider_est_pose_une_seule_fois(views: Any) -> None:
    views.module.App.GuiUp = True
    view = types.SimpleNamespace(Proxy=None)
    views.module.attach(part(view), "wood_part", "FakeProvider")
    views.module.attach(part(view), "wood_part", "FakeProvider")
    assert FakeProvider.created == [view]
    assert views.asked == [
        "freecad.menuiserie.gui.view_providers.wood_part",
        "freecad.menuiserie.gui.view_providers.wood_part",
    ]


def test_module_hors_de_la_liste_fermee_refuse(views: Any) -> None:
    views.module.App.GuiUp = True
    with pytest.raises(ValueError, match="inconnu"):
        views.module.attach(part(types.SimpleNamespace(Proxy=None)), "os", "FakeProvider")
    assert FakeProvider.created == [] and views.asked == []


def test_liste_fermee_couvre_les_modules_de_view_providers() -> None:
    """Chaque module de la liste existe dans ``gui/view_providers`` (refus sinon à l'exécution)."""
    from pathlib import Path  # pylint: disable=import-outside-toplevel

    with pytest.MonkeyPatch.context() as monkeypatch, simulated_freecad(monkeypatch):
        module = importlib.import_module("freecad.menuiserie._api._views")
        folder = Path(str(module.__file__)).resolve().parents[1] / "gui" / "view_providers"
        assert all((folder / f"{name}.py").is_file() for name in module._MODULES)  # pylint: disable=protected-access
