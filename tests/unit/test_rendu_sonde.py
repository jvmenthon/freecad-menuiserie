# SPDX-License-Identifier: LGPL-2.1-or-later
"""Projection relue pendant le rendu (``core.render_frame``, traces de jv du 2026-12-16 : sous
Windows, ``getPointOnScreen`` s'écarte de l'image dessinée)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.render_frame import RenderFrame, invert

IDENTITE = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def ortho(demi_largeur: float, demi_hauteur: float) -> tuple[float, ...]:
    """Caméra orthogonale vue de dessus, centrée sur l'origine, profondeur ±1000 mm."""
    return (
        1.0 / demi_largeur, 0.0, 0.0, 0.0,
        0.0, 1.0 / demi_hauteur, 0.0, 0.0,
        0.0, 0.0, -1.0 / 1000.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )  # fmt: skip


def cadre(matrice: tuple[float, ...] = IDENTITE) -> RenderFrame:
    return RenderFrame(matrice, (0.0, 0.0), (1200.0, 800.0), (1200.0, 800.0))


def test_inverse_d_une_matrice_et_matrice_singuliere() -> None:
    matrice = ortho(600.0, 400.0)
    inverse = invert(matrice)
    assert inverse is not None
    assert inverse[0] == pytest.approx(600.0) and inverse[5] == pytest.approx(400.0)
    assert invert((0.0,) * 16) is None


def test_centre_de_la_vue_au_milieu_de_l_image() -> None:
    assert cadre(ortho(600.0, 400.0)).to_unit(Vec3(0.0, 0.0, 0.0)) == pytest.approx((0.5, 0.5))


def test_image_etiree_en_hauteur_comme_chez_jv() -> None:
    """Rendu dont la hauteur couvre moins de mm que FreeCAD ne le croit : un point haut est
    dessiné plus haut que ``getPointOnScreen`` ne l'annonce, le milieu ne bouge pas."""
    etire = cadre(ortho(600.0, 400.0 / 1.3))
    haut = etire.to_unit(Vec3(0.0, 100.0, 0.0))
    assert haut is not None
    assert (haut[1] - 0.5) * 800.0 == pytest.approx(1.3 * 100.0)


def test_aller_retour_entre_scene_et_image() -> None:
    frame = cadre(ortho(600.0, 400.0))
    point = Vec3(120.0, -80.0, 0.0)
    unit = frame.to_unit(point)
    assert unit is not None
    ends = frame.from_unit(unit)
    assert ends is not None
    near, far = ends
    assert (near.x, near.y) == pytest.approx((120.0, -80.0))
    assert (far.x, far.y) == pytest.approx((120.0, -80.0))
    assert near.z > far.z  # du plus près au plus loin, vue de dessus


def test_zone_d_affichage_decalee_dans_la_fenetre() -> None:
    frame = RenderFrame(ortho(600.0, 400.0), (100.0, 0.0), (1000.0, 800.0), (1200.0, 800.0))
    assert frame.to_unit(Vec3(0.0, 0.0, 0.0)) == pytest.approx((600.0 / 1200.0, 0.5))
    ends = frame.from_unit((600.0 / 1200.0, 0.5))
    assert ends is not None and ends[0].x == pytest.approx(0.0)


@pytest.mark.parametrize(
    "frame",
    [
        RenderFrame(IDENTITE[:15], (0.0, 0.0), (10.0, 10.0), (10.0, 10.0)),
        RenderFrame(IDENTITE, (0.0, 0.0), (0.0, 10.0), (10.0, 10.0)),
        RenderFrame((math.nan, *IDENTITE[1:]), (0.0, 0.0), (10.0, 10.0), (10.0, 10.0)),
    ],
)
def test_rendu_invalide(frame: RenderFrame) -> None:
    assert not frame.valid()


def test_projection_impossible_et_place_non_finie() -> None:
    plat = cadre((1.0, 0.0, 0.0, 0.0) * 3 + (0.0, 0.0, 0.0, 0.0))  # w toujours nul
    assert plat.to_unit(Vec3(1.0, 2.0, 3.0)) is None
    assert plat.from_unit((0.5, 0.5)) is None
    assert cadre(ortho(600.0, 400.0)).from_unit((math.nan, 0.5)) is None
