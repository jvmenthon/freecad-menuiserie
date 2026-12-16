# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre des rendus sondés et projection de ``ViewPort`` qui s'en sert (traces de jv du
2026-12-16)."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.render_frame import RenderFrame
from tests.unit.aides_freecad import imported_with_stubs

IDENTITE = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


@pytest.fixture
def view_module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in _STUBS}
    with imported_with_stubs("freecad.menuiserie.gui.drag.view", stubs) as loaded:
        yield loaded


def cadre(echelle_y: float = 1.0) -> RenderFrame:
    """Vue de 400 x 200 mm sur une image de 800 x 400 pixels, étirée de ``echelle_y`` en hauteur."""
    matrice = list(IDENTITE)
    matrice[0], matrice[5] = 1.0 / 200.0, echelle_y / 100.0
    return RenderFrame(tuple(matrice), (0.0, 0.0), (800.0, 400.0), (800.0, 400.0))


def vue(racine: Any, taille: tuple[int, int] = (800, 400)) -> Any:
    return SimpleNamespace(
        getSceneGraph=lambda: racine,
        getSize=lambda: taille,
        getPointOnScreen=lambda _v: (-1.0, -1.0),  # faux, comme sous Windows : jamais lu
        getPoint=lambda _x, _y: (0.0, 0.0, 0.0),
        getViewDirection=lambda: (0.0, 0.0, -1.0),
        getCameraType=lambda: "Orthographic",
    )


def test_registre_par_noeud(view_module: Any) -> None:
    frames = view_module.frames
    racine = SimpleNamespace(this=1234)
    assert frames.node_key(racine) == 1234
    assert frames.node_key(object()) is None
    frames.record(1234, cadre())
    assert frames.latest(1234) == cadre()
    frames.record(None, cadre())
    frames.record(99, RenderFrame(IDENTITE, (0.0, 0.0), (0.0, 0.0), (1.0, 1.0)))
    assert frames.latest(99) is None  # invalide : ignoré
    frames.forget(1234)
    assert frames.latest(1234) is None


def test_projection_et_rayon_d_apres_le_rendu(view_module: Any) -> None:
    racine = SimpleNamespace(this=4321)
    view_module.frames.record(4321, cadre(1.3))
    port = view_module.ViewPort(vue(racine))
    x, y = port.project(Vec3(100.0, 50.0, 0.0))
    assert (x, y) == pytest.approx((600.0, 200.0 + 0.65 * 200.0))
    rayon = port.ray((x, y))
    assert (rayon.origin.x, rayon.origin.y) == pytest.approx((100.0, 50.0))
    view_module.frames.forget(4321)


def test_sans_rendu_sonde_freecad_sert_de_repli(view_module: Any) -> None:
    port = view_module.ViewPort(vue(SimpleNamespace(this=777)))
    assert port.project(Vec3(1.0, 2.0, 3.0)) == (-1.0, -1.0)


def test_vue_sans_taille_freecad_sert_de_repli(view_module: Any) -> None:
    racine = SimpleNamespace(this=888)
    view_module.frames.record(888, cadre())
    port = view_module.ViewPort(vue(racine, (0, 0)))
    assert port.project(Vec3(1.0, 2.0, 3.0)) == (-1.0, -1.0)
    view_module.frames.forget(888)


def test_nouvelle_taille_retenue_au_second_rendu(view_module: Any) -> None:
    frames = view_module.frames
    vue_800 = cadre()
    vignette = RenderFrame(IDENTITE, (0.0, 0.0), (128.0, 128.0), (128.0, 128.0))
    frames.record(55, vue_800)
    frames.record(55, vignette)  # rendu isolé hors écran : ignoré
    assert frames.latest(55) == vue_800
    frames.record(55, vue_800)  # la vue reprend : la vignette en attente est oubliée
    frames.record(55, vignette)
    assert frames.latest(55) == vue_800
    frames.record(55, vignette)  # seconde fois de suite : fenêtre redimensionnée
    assert frames.latest(55) == vignette
    frames.forget(55)


def test_rendu_oublie_au_retrait_de_la_derniere_incrustation(view_module: Any) -> None:
    frames = view_module.frames
    frames.hold(66)
    frames.hold(66)
    frames.record(66, cadre())
    frames.release(66)
    assert frames.latest(66) == cadre()  # une incrustation sonde encore la racine
    frames.release(66)
    assert frames.latest(66) is None
    frames.release(66)  # retrait de trop : sans effet
    frames.hold(None)
    frames.release(None)
    assert frames.latest(66) is None


def test_point_derriere_la_camera_sans_place() -> None:
    perspective = list(IDENTITE)
    perspective[11], perspective[15] = -1.0, 0.0  # w = -z : devant la caméra si z < 0
    rendu = RenderFrame(tuple(perspective), (0.0, 0.0), (800.0, 400.0), (800.0, 400.0))
    assert rendu.to_unit(Vec3(1.0, 1.0, -5.0)) is not None
    assert rendu.to_unit(Vec3(1.0, 1.0, 5.0)) is None
