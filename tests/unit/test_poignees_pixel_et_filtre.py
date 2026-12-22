# SPDX-License-Identifier: LGPL-2.1-or-later
"""Clic des poignées de face converti par ``FaceHandles.pixel`` (``gui/view_pixels``), champ de
saisie posé sur l'étiquette, filtre d'application qui rend l'évènement en cas d'erreur."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import SHAPE_STUBS, Qt, imported_with_stubs


@pytest.fixture
def module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["PySide"].QtCore.Qt = Qt
    stubs["PySide"].QtCore.QEvent = Qt
    stubs["PySide"].QtCore.QObject = type("QObject", (), {})  # vraie classe : le filtre en hérite
    with imported_with_stubs("freecad.menuiserie.gui.shape_handles", stubs) as loaded:
        yield loaded


def zone(width: int, height: int) -> Any:
    return SimpleNamespace(
        width=lambda: width, height=lambda: height, devicePixelRatioF=lambda: 1.0
    )


def vue(viewport: Any, size: Any) -> Any:
    return SimpleNamespace(
        graphicsView=lambda: SimpleNamespace(viewport=lambda: viewport), getSize=lambda: size
    )


def clic(x: float, y: float) -> Any:
    return SimpleNamespace(position=lambda: SimpleNamespace(x=lambda: x, y=lambda: y))


def poignees(module: Any, view: Any) -> Any:
    handles = module.ShapeHandles(SimpleNamespace(), MagicMock(), None)
    handles._port = SimpleNamespace(view=view)  # pylint: disable=protected-access
    return handles


def test_pixel_a_un(module: Any) -> None:
    viewport = zone(1534, 840)
    handles = poignees(module, vue(viewport, (1534, 840)))
    assert handles.pixel(viewport, clic(10.0, 20.0)) == (10.0, 819.0)


def test_pixel_a_un_et_demi_meme_si_le_widget_annonce_un(module: Any) -> None:
    viewport = zone(1000, 640)
    handles = poignees(module, vue(viewport, (1500, 960)))
    assert handles.pixel(viewport, clic(571.0, 500.0)) == (856.0, 209.0)


def test_pixel_sans_poignees_posees_rapport_du_widget(module: Any) -> None:
    viewport = zone(1000, 640)
    handles = module.ShapeHandles(SimpleNamespace(), MagicMock(), None)
    assert handles.pixel(viewport, clic(10.0, 20.0)) == (10.0, 619.0)


def test_pixel_evenement_qt5_sans_position(module: Any) -> None:
    viewport = zone(1000, 640)
    handles = poignees(module, vue(viewport, (1500, 960)))
    ancien = SimpleNamespace(pos=lambda: SimpleNamespace(x=lambda: 571.0, y=lambda: 500.0))
    assert handles.pixel(viewport, ancien) == (856.0, 209.0)


def test_champ_pose_sur_l_etiquette(module: Any) -> None:
    viewport = zone(1000, 640)  # rendu à 150 %
    view = vue(viewport, (1500, 960))
    view.graphicsView = lambda: SimpleNamespace(viewport=lambda: viewport)
    handles = poignees(module, view)
    handles._host = SimpleNamespace(Document=SimpleNamespace(Name="D"))  # pylint: disable=W0212
    handles.editor = SimpleNamespace(
        shown_layout=lambda _port: SimpleNamespace(dims=[("w", SimpleNamespace(label=(1.0, 2.0)))]),
        relative_text=lambda _key: "",
    )
    handles._port.to_screen = lambda _point: (856.0, 209.0)  # pylint: disable=protected-access
    vars(module)["QtCore"].QTimer = MagicMock()
    fields: list[Any] = []

    def field(parent: Any, _callback: Any) -> Any:
        created = MagicMock()
        fields.append(created)
        return created

    vars(module)["ValueField"] = field
    handles._view = lambda: view  # pylint: disable=protected-access
    handles.ask("w", 12.0)
    # étiquette en (856, 209) pixels de FreeCAD = (570,67 ; 500) points Qt arrondis, champ
    # décalé de (48, 12)
    fields[0].move.assert_called_once_with(571 - 48, 500 - 12)


def test_filtre_rend_l_evenement_en_cas_d_erreur(module: Any) -> None:
    filtre_module = __import__(module.FaceHandles.__module__, fromlist=["_Filter"])
    handles = MagicMock()
    handles.handle.side_effect = RuntimeError("boum")
    filtre = filtre_module._Filter(handles)  # pylint: disable=protected-access
    assert filtre.eventFilter(object(), object()) is False
    handles.cancel.assert_called_once()
    handles.handle.side_effect = None
    handles.handle.return_value = True
    assert filtre.eventFilter(object(), object()) is True
