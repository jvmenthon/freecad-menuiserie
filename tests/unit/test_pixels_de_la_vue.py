# SPDX-License-Identifier: LGPL-2.1-or-later
"""Point Qt d'un clic converti en pixels de FreeCAD (``view_pixels.render_ratio``) : la taille du
rendu de la vue fait foi, même quand le widget annonce un rapport de pixels faux (Windows à 150 %,
trace de jv du 2026-12-14)."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs

_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


@pytest.fixture(scope="module")
def module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in _STUBS}
    with imported_with_stubs("freecad.menuiserie.gui.view_pixels", stubs) as loaded:
        yield loaded


def widget(width: int, height: int, ratio: float = 1.0) -> Any:
    return SimpleNamespace(
        width=lambda: width, height=lambda: height, devicePixelRatioF=lambda: ratio
    )


def view_of(viewport: Any, size: Any) -> Any:
    return SimpleNamespace(
        graphicsView=lambda: SimpleNamespace(viewport=lambda: viewport), getSize=lambda: size
    )


def test_taille_du_rendu_fait_foi_quand_le_widget_annonce_un(module: Any) -> None:
    zone = widget(1000, 640)  # Windows à 150 % : le widget annonce 1
    vue = view_of(zone, (1500, 960))
    assert module.render_ratio(zone, vue) == pytest.approx((1.5, 1.5))
    # clic en (571, 500) points Qt : (856, 960 - 750 - 1) pixels de FreeCAD
    assert module.view_point(zone, 571.0, 500.0, vue) == (856, 209)


def test_ecran_ordinaire_inchange(module: Any) -> None:
    zone = widget(1534, 840)
    assert module.view_point(zone, 10.0, 20.0, view_of(zone, (1534, 840))) == (10, 819)


def test_autre_vue_rapport_du_widget(module: Any) -> None:
    zone = widget(1000, 600, 2.0)
    autre = view_of(widget(10, 10), (1, 1))
    assert module.render_ratio(zone, autre) == (2.0, 2.0)
    assert module.view_point(zone, 10.0, 20.0, autre) == (20, 1159)


@pytest.mark.parametrize("size", [(0, 960), (1501, -1), ("x", 2), None])
def test_taille_illisible_rapport_du_widget(module: Any, size: Any) -> None:
    zone = widget(1001, 640, 1.25)
    assert module.render_ratio(zone, view_of(zone, size)) == (1.25, 1.25)


def test_vue_fermee_rapport_du_widget(module: Any) -> None:
    zone = widget(800, 600, 1.0)

    def fermee() -> Any:
        raise RuntimeError("objet C++ détruit")

    assert module.render_ratio(zone, SimpleNamespace(graphicsView=fermee)) == (1.0, 1.0)


def test_widget_detruit_point_qt_tel_quel(module: Any) -> None:
    def detruit() -> int:
        raise RuntimeError("objet C++ détruit")

    zone = SimpleNamespace(width=detruit, height=detruit, devicePixelRatioF=lambda: 1.0)
    assert module.view_point(zone, 3.0, 4.0, view_of(zone, (10, 10))) == (3, 4)


def test_point_qt_inverse_du_point_de_freecad(module: Any) -> None:
    """Le champ de saisie se pose là où le clic a été lu, même si le widget annonce 1."""
    zone = widget(1000, 640)
    vue = view_of(zone, (1500, 960))
    pixel = module.view_point(zone, 571.0, 500.0, vue)
    assert module.qt_point(zone, pixel, vue) == pytest.approx((571.0, 500.0), abs=1.0)


def test_vue_retrouvee_par_son_widget(module: Any) -> None:
    zone = widget(10, 10)
    vue = view_of(zone, (10, 10))
    assert module.view_of(zone, vue) is vue
    module.Gui.activeView.return_value = None
    assert module.view_of(widget(5, 5)) is None
