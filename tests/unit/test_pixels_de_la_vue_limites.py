# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites de ``view_pixels.render_ratio`` / ``view_point`` et de ``ViewPort.scale`` (revue
testeur de la PR #300) : vue non active, rapports différents en largeur et en hauteur, tailles
absurdes, import sans cycle de ``gui.drag.view``."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs

_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


def _stubs() -> dict[str, Any]:
    return {name: MagicMock() for name in _STUBS}


@pytest.fixture(scope="module")
def module() -> Iterator[Any]:
    with imported_with_stubs("freecad.menuiserie.gui.double_click", _stubs()) as loaded:
        yield loaded


def widget(width: int, height: int, ratio: float = 1.0) -> Any:
    return SimpleNamespace(
        width=lambda: width, height=lambda: height, devicePixelRatioF=lambda: ratio
    )


def view_of(viewport: Any, size: Any) -> Any:
    return SimpleNamespace(
        graphicsView=lambda: SimpleNamespace(viewport=lambda: viewport), getSize=lambda: size
    )


def test_rapports_differents_en_largeur_et_en_hauteur(module: Any) -> None:
    zone = widget(1000, 500)
    vue = view_of(zone, (1500, 1000))
    assert module.render_ratio(zone, vue) == pytest.approx((1.5, 2.0))
    assert module.view_point(zone, 100.0, 100.0, vue) == (150, 1000 - 200 - 1)


@pytest.mark.parametrize("dims", [(0, 600), (800, 0)])
def test_widget_de_taille_nulle_rapport_du_widget(module: Any, dims: tuple[int, int]) -> None:
    zone = widget(*dims, ratio=1.5)
    assert module.render_ratio(zone, view_of(zone, (1200, 900))) == (1.5, 1.5)
    assert module.view_point(zone, 0.0, 0.0, view_of(zone, (1200, 900))) is not None


@pytest.mark.parametrize("size", [(float("nan"), 600), (800, float("nan")), (), (1,), 5])
def test_taille_absurde_rapport_du_widget(module: Any, size: Any) -> None:
    zone = widget(800, 600, 1.0)
    assert module.render_ratio(zone, view_of(zone, size)) == (1.0, 1.0)


def test_vue_non_active_sans_vue_donnee_rapport_du_widget(module: Any) -> None:
    """Sans ``view``, la vue active est consultée ; si ce n'est pas celle du widget, repli."""
    zone = widget(1000, 640)
    module.Gui.activeView.return_value = view_of(widget(5, 5), (1500, 960))
    assert module.render_ratio(zone) == (1.0, 1.0)
    module.Gui.activeView.return_value = view_of(zone, (1500, 960))
    assert module.render_ratio(zone) == pytest.approx((1.5, 1.5))


def test_aucune_vue_active(module: Any) -> None:
    module.Gui.activeView.return_value = None
    assert module.render_ratio(widget(10, 10, 2.0)) == (2.0, 2.0)


@pytest.mark.parametrize("size", [(float("inf"), 600), (10**400, 600), (800, 10**6)])
def test_taille_infinie_ou_enorme_ne_leve_pas(module: Any, size: Any) -> None:
    zone = widget(800, 600, 1.0)
    assert module.view_point(zone, 1.0, 1.0, view_of(zone, size)) == (1, 598)


def test_rapport_du_widget_absurde_donne_un(module: Any) -> None:
    module.Gui.activeView.return_value = None
    assert module.render_ratio(widget(10, 10, float("inf"))) == (1.0, 1.0)


def test_vue_cliquee_non_active_trouvee_par_son_widget(module: Any) -> None:
    zone = widget(1000, 640)
    module.Gui.activeView.return_value = view_of(widget(5, 5), (1, 1))
    module.App.listDocuments.return_value = {"Autre": None}
    module.Gui.getDocument.return_value.mdiViewsOfType.return_value = [view_of(zone, (1500, 960))]
    try:
        assert module.render_ratio(zone) == pytest.approx((1.5, 1.5))
    finally:
        module.App.listDocuments.return_value = {}


def test_import_de_drag_view_sans_cycle_et_scale() -> None:
    with imported_with_stubs("freecad.menuiserie.gui.drag.view", _stubs()) as loaded:
        zone = widget(1000, 640)
        graphics = SimpleNamespace(viewport=lambda: zone, devicePixelRatioF=lambda: 1.0)
        vue = SimpleNamespace(graphicsView=lambda: graphics, getSize=lambda: (1500, 960))
        port = loaded.ViewPort.__new__(loaded.ViewPort)
        port.view = vue
        assert port.scale() == pytest.approx(1.5)
        vue.getSize = lambda: (1000, 640 * 100)  # absurde (> MAX_RATIO) : repli sur le widget
        assert port.scale() == 1.0
