# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lecture unique de la scène Coin de la vue 3D (``gui/camera.scene_graph``, audit J10)."""

from __future__ import annotations

import types
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs


@pytest.fixture
def camera() -> Iterator[types.SimpleNamespace]:
    pyside = types.ModuleType("PySide")
    pyside.QtCore = MagicMock()  # type: ignore[attr-defined]
    gui = MagicMock()
    stubs: dict[str, Any] = {"PySide": pyside, "FreeCADGui": gui, "FreeCAD": MagicMock()}
    with imported_with_stubs("freecad.menuiserie.gui.camera", stubs) as module:
        yield types.SimpleNamespace(module=module, gui=gui)


def test_racine_de_la_vue_active(camera: Any) -> None:
    root = object()
    view = types.SimpleNamespace(getSceneGraph=lambda: root)
    camera.gui.getDocument.return_value = types.SimpleNamespace(ActiveView=view)
    assert camera.module.scene_graph("Doc") is root


@pytest.mark.parametrize(
    "error", [AttributeError, RuntimeError, KeyError, NameError], ids=lambda e: e.__name__
)
def test_document_ferme_sans_exception(camera: Any, error: type[Exception]) -> None:
    camera.gui.getDocument.side_effect = error("Unknown document")
    assert camera.module.scene_graph("Doc") is None


def test_sans_document_ou_sans_vue_3d(camera: Any) -> None:
    camera.gui.getDocument.return_value = None
    assert camera.module.scene_graph("Doc") is None
    camera.gui.getDocument.return_value = types.SimpleNamespace(ActiveView=None)
    assert camera.module.scene_graph("Doc") is None
    camera.gui.getDocument.return_value = types.SimpleNamespace(ActiveView=object())
    assert camera.module.scene_graph("Doc") is None


def test_camera_tournee_vers_la_face_seulement_si_la_vue_existe(
    camera: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vrai seulement si la caméra a tourné : le panneau retente sinon (revue sécurité PR #300)."""
    part = MagicMock()
    camera.gui.getDocument.return_value = None
    assert camera.module.face_camera(part, camera.module.Face("Z+")) is False
    view = MagicMock()
    camera.gui.getDocument.return_value = types.SimpleNamespace(ActiveView=view)
    monkeypatch.setattr(camera.module, "face_rotation", lambda _face: MagicMock())
    assert camera.module.face_camera(part, camera.module.Face("Z+")) is True
    view.setCameraOrientation.assert_called_once()
    view.setCameraOrientation.side_effect = RuntimeError("vue fermée")
    assert camera.module.face_camera(part, camera.module.Face("Z+")) is False
