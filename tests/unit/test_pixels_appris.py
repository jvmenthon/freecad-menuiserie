# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pixels de la vue appris des mouvements de FreeCAD (``core.pixel_fit``, retour de jv du
2026-12-15 : la conversion d'un clic ne dépend plus de l'échelle annoncée par Qt)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.pixel_fit import MAX_SAMPLES, PixelFit


def ecran_150(point: tuple[float, float]) -> tuple[float, float]:
    """Écran à 150 %, vue posée à (200, 100) de l'écran, rendu de 960 pixels de haut."""
    return (point[0] - 200.0) * 1.5, 959.0 - (point[1] - 100.0) * 1.5


def appris(*points: tuple[float, float]) -> PixelFit:
    fit = PixelFit()
    for point in points:
        fit.add(point, ecran_150(point))
    return fit


def test_sans_mouvement_rien_n_est_appris() -> None:
    assert PixelFit().pixel((300.0, 300.0)) is None
    assert PixelFit().point((10.0, 10.0)) is None


def test_meme_point_que_le_dernier_mouvement_donne_son_pixel_exact() -> None:
    fit = PixelFit()
    fit.add((300.0, 200.0), (151.0, 808.0))
    assert fit.pixel((300.2, 200.1)) == (151.0, 808.0)
    assert fit.pixel((320.0, 200.0)) is None  # un seul point : pas de droite


def test_deux_mouvements_ecartes_suffisent_pour_convertir_tout_point() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0))
    x, y = fit.pixel((571.0, 500.0))  # type: ignore[misc]
    assert (x, y) == pytest.approx(ecran_150((571.0, 500.0)))
    assert fit.point((x, y)) == pytest.approx((571.0, 500.0))


def test_mouvements_trop_proches_ne_donnent_pas_de_droite() -> None:
    fit = appris((300.0, 200.0), (303.0, 202.0))
    assert fit.pixel((400.0, 300.0)) is None


def test_vue_deplacee_les_anciens_couples_sont_oublies() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0), (500.0, 400.0))
    deplace = ((350.0, 260.0), (50.0, 300.0))  # la vue a bougé de 100 points
    fit.add(*deplace)
    assert fit.pixel((350.0, 260.0)) == (50.0, 300.0)
    assert fit.pixel((600.0, 600.0)) is None  # un seul couple depuis le déplacement


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_couple_ou_point_non_fini_ignore(bad: float) -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0))
    fit.add((bad, 1.0), (1.0, 1.0))
    assert fit.pixel((bad, 3.0)) is None
    assert fit.point((bad, 3.0)) is None
    assert fit.pixel((300.0, 200.0)) == ecran_150((300.0, 200.0))


def test_pente_invraisemblable_refusee() -> None:
    fit = PixelFit()
    fit.add((0.0, 0.0), (0.0, 0.0))
    fit.add((100.0, 100.0), (2000.0, 2000.0))  # 20 pixels par point
    assert fit.pixel((50.0, 50.0)) is None


def test_seuls_les_derniers_couples_sont_gardes() -> None:
    fit = appris(*((float(200 + i), float(100 + 2 * i)) for i in range(MAX_SAMPLES * 2)))
    assert fit.pixel((900.0, 900.0)) == pytest.approx(ecran_150((900.0, 900.0)))


def test_oublier_efface_tout() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0))
    fit.clear()
    assert fit.pixel((300.0, 200.0)) is None
