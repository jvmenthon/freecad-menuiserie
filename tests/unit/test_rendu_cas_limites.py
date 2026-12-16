# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites de la projection relue pendant le rendu : perspective, matrice singulière, zone
d'affichage décalée, plusieurs rendus sur la même racine, vue fermée, rayon dégénéré."""

from __future__ import annotations

import math
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.render_frame import RenderFrame, invert
from tests.unit.aides_freecad import imported_with_stubs

_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")
PRES, LOIN = 10.0, 1000.0


def perspective(rapport: float = 2.0, focale: float = 2.0) -> tuple[float, ...]:
    """Caméra en perspective à l'origine regardant -z, en vecteurs lignes comme Coin."""
    return (
        focale / rapport, 0.0, 0.0, 0.0,
        0.0, focale, 0.0, 0.0,
        0.0, 0.0, (PRES + LOIN) / (PRES - LOIN), -1.0,
        0.0, 0.0, 2 * PRES * LOIN / (PRES - LOIN), 0.0,
    )  # fmt: skip


def cadre(matrice: tuple[float, ...], origine: tuple[float, float] = (0.0, 0.0)) -> RenderFrame:
    return RenderFrame(matrice, origine, (800.0, 400.0), (800.0 + origine[0], 400.0 + origine[1]))


@pytest.fixture
def view_module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in _STUBS}
    with imported_with_stubs("freecad.menuiserie.gui.drag.view", stubs) as loaded:
        yield loaded


def vue(racine: Any, taille: Any = (800, 400)) -> Any:
    def getsize() -> Any:
        if isinstance(taille, Exception):
            raise taille
        return taille

    def graphe() -> Any:
        if isinstance(racine, Exception):
            raise racine
        return racine

    return SimpleNamespace(
        getSceneGraph=graphe,
        getSize=getsize,
        getPointOnScreen=lambda _v: (-1.0, -1.0),
        getPoint=lambda _x, _y: SimpleNamespace(x=5.0, y=6.0, z=7.0),
        getViewDirection=lambda: SimpleNamespace(x=0.0, y=0.0, z=-1.0),
        getCameraType=lambda: "Orthographic",
    )


def test_perspective_aller_retour_et_rayon_par_la_camera() -> None:
    frame = cadre(perspective())
    point = Vec3(30.0, -20.0, -200.0)
    unit = frame.to_unit(point)
    assert unit is not None
    ends = frame.from_unit(unit)
    assert ends is not None
    near, far = ends
    # le rayon passe par le point et par la caméra (origine) : near, point, far alignés
    for bout in (near, far):
        assert bout.x / bout.z == pytest.approx(point.x / point.z)
        assert bout.y / bout.z == pytest.approx(point.y / point.z)
    assert near.z == pytest.approx(-PRES) and far.z == pytest.approx(-LOIN)


def test_perspective_point_sur_l_axe_au_milieu() -> None:
    assert cadre(perspective()).to_unit(Vec3(0.0, 0.0, -300.0)) == pytest.approx((0.5, 0.5))


def test_perspective_point_dans_le_plan_de_la_camera_sans_projection() -> None:
    assert cadre(perspective()).to_unit(Vec3(10.0, 10.0, 0.0)) is None


def test_matrice_singuliere_pas_d_inverse_ni_de_rayon() -> None:
    singuliere = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    assert invert(singuliere) is None
    frame = cadre(singuliere)
    assert frame.valid()
    assert frame.from_unit((0.5, 0.5)) is None


def test_inverse_de_la_perspective_est_un_inverse() -> None:
    matrice = perspective()
    inverse = invert(matrice)
    assert inverse is not None
    produit = [
        sum(matrice[4 * r + k] * inverse[4 * k + c] for k in range(4))
        for r in range(4)
        for c in range(4)
    ]
    attendu = [1.0 if r == c else 0.0 for r in range(4) for c in range(4)]
    assert produit == pytest.approx(attendu, abs=1e-9)


def test_zone_decalee_aller_retour_en_perspective() -> None:
    frame = cadre(perspective(), origine=(120.0, 60.0))
    point = Vec3(-40.0, 25.0, -500.0)
    unit = frame.to_unit(point)
    assert unit is not None
    ends = frame.from_unit(unit)
    assert ends is not None
    assert ends[0].x / ends[0].z == pytest.approx(point.x / point.z)


def test_place_hors_image_reste_finie_et_inversible() -> None:
    frame = cadre(perspective())
    ends = frame.from_unit((3.0, -2.0))
    assert ends is not None and all(math.isfinite(v) for v in (ends[0].x, ends[1].y))


def test_rayon_avec_proche_egal_au_loin_retombe_sur_freecad(view_module: Any) -> None:
    """Matrice dont la profondeur est écrasée : near == far, le rayon vient de getPoint."""
    aplatie = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    racine = SimpleNamespace(this=5001)
    view_module.frames.record(5001, cadre(aplatie))
    rayon = view_module.ViewPort(vue(racine)).ray((400.0, 200.0))
    view_module.frames.forget(5001)
    assert (rayon.origin.x, rayon.origin.y, rayon.origin.z) == pytest.approx((5.0, 6.0, 7.0))


def test_rayon_sans_inverse_retombe_sur_freecad(view_module: Any) -> None:
    racine = SimpleNamespace(this=5002)
    view_module.frames.record(5002, cadre((0.0,) * 15 + (1.0,)))
    rayon = view_module.ViewPort(vue(racine)).ray((10.0, 10.0))
    view_module.frames.forget(5002)
    assert rayon.origin.x == pytest.approx(5.0)


@pytest.mark.parametrize(
    "erreur", [RuntimeError("vue fermée"), AttributeError("x"), TypeError("x"), ValueError("x")]
)
def test_vue_fermee_projection_de_repli(view_module: Any, erreur: Exception) -> None:
    racine = SimpleNamespace(this=5003)
    view_module.frames.record(5003, cadre(perspective()))
    try:
        assert view_module.ViewPort(vue(racine, erreur)).project(Vec3(0.0, 0.0, -9.0)) == (
            -1.0,
            -1.0,
        )
        assert view_module.ViewPort(vue(erreur)).project(Vec3(0.0, 0.0, -9.0)) == (-1.0, -1.0)
    finally:
        view_module.frames.forget(5003)


def test_taille_negative_ou_non_finie_retombe_sur_freecad(view_module: Any) -> None:
    racine = SimpleNamespace(this=5004)
    view_module.frames.record(5004, cadre(perspective()))
    try:
        for taille in ((-800, 400), (800, 0), (math.nan, 400)):
            port = view_module.ViewPort(vue(racine, taille))
            assert port.project(Vec3(0.0, 0.0, -9.0)) == (-1.0, -1.0)
    finally:
        view_module.frames.forget(5004)


def test_rendu_non_fini_ne_remplace_pas_le_dernier_rendu(view_module: Any) -> None:
    frames = view_module.frames
    bon = cadre(perspective())
    frames.record(5005, bon)
    frames.record(5005, cadre((math.inf, *perspective()[1:])))
    frames.record(5005, RenderFrame(perspective(), (0.0, 0.0), (800.0, 400.0), (0.0, 400.0)))
    assert frames.latest(5005) == bon
    frames.forget(5005)


def test_deux_incrustations_meme_racine_oubli_puis_nouveau_rendu(view_module: Any) -> None:
    """Retirer une incrustation oublie le rendu de la racine : repli jusqu'au rendu suivant,
    que la sonde de l'autre incrustation réenregistre."""
    frames = view_module.frames
    racine = SimpleNamespace(this=5006)
    port = view_module.ViewPort(vue(racine))
    frames.record(5006, cadre(perspective()))
    frames.forget(5006)  # retrait de la première
    assert port.project(Vec3(0.0, 0.0, -9.0)) == (-1.0, -1.0)
    frames.record(5006, cadre(perspective()))  # rendu suivant, sonde restante
    assert port.project(Vec3(0.0, 0.0, -300.0)) == pytest.approx((400.0, 200.0))
    frames.forget(5006)
    frames.forget(5006)  # oubli répété sans effet
    assert frames.latest(5006) is None


def test_oubli_et_lecture_sans_cle(view_module: Any) -> None:
    view_module.frames.forget(None)
    assert view_module.frames.latest(None) is None
    assert view_module.frames.node_key(SimpleNamespace(this="pas un entier")) is None


def test_fenetre_redimensionnee_apres_le_rendu_garde_les_fractions(view_module: Any) -> None:
    racine = SimpleNamespace(this=5007)
    view_module.frames.record(5007, cadre(perspective()))
    try:
        port = view_module.ViewPort(vue(racine, (1600, 800)))
        assert port.project(Vec3(0.0, 0.0, -300.0)) == pytest.approx((800.0, 400.0))
    finally:
        view_module.frames.forget(5007)
