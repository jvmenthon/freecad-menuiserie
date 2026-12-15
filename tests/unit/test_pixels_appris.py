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


def test_trois_mouvements_ecartes_suffisent_pour_convertir_tout_point() -> None:
    assert appris((300.0, 200.0), (420.0, 330.0)).pixel((571.0, 500.0)) is None  # deux : non
    fit = appris((300.0, 200.0), (420.0, 330.0), (500.0, 400.0))
    x, y = fit.pixel((571.0, 500.0))  # type: ignore[misc]
    assert (x, y) == pytest.approx(ecran_150((571.0, 500.0)))
    assert fit.point((x, y)) == pytest.approx((571.0, 500.0))


def test_mouvements_trop_proches_ne_donnent_pas_de_droite() -> None:
    fit = appris((300.0, 200.0), (303.0, 202.0))
    assert fit.pixel((400.0, 300.0)) is None


def deplace(point: tuple[float, float]) -> tuple[float, float]:
    """La vue a bougé de 100 points vers la droite."""
    return ecran_150((point[0] - 100.0, point[1]))


def test_vue_deplacee_trois_couples_concordants_remplacent_les_anciens() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0), (500.0, 400.0))
    fit.add((350.0, 260.0), deplace((350.0, 260.0)))
    fit.add((450.0, 300.0), deplace((450.0, 300.0)))
    assert fit.pixel((600.0, 600.0)) == pytest.approx(ecran_150((600.0, 600.0)))  # pas encore
    fit.add((520.0, 410.0), deplace((520.0, 410.0)))
    assert fit.pixel((600.0, 600.0)) == pytest.approx(deplace((600.0, 600.0)))


def test_couple_faux_appris_avant_toute_droite_est_oublie() -> None:
    fit = PixelFit()
    fit.add((380.0, 300.0), (10.0, 10.0))  # mal apparié, premier de tous
    for point in ((300.0, 200.0), (420.0, 330.0), (500.0, 400.0)):
        fit.add(point, ecran_150(point))
    assert fit.pixel((450.0, 350.0)) == pytest.approx(ecran_150((450.0, 350.0)))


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


def test_arrondi_des_pixels_ne_fait_pas_oublier_la_droite() -> None:
    """Coin donne des pixels entiers : l'arrondi ne doit pas passer pour un déplacement."""
    fit = PixelFit()
    for i in range(200):
        point = (300.0 + 3.7 * i % 400, 200.0 + 5.3 * i % 300)
        brut = ecran_150(point)
        fit.add(point, (float(round(brut[0])), float(round(brut[1]))))
    assert len(fit._samples) > 20  # pylint: disable=protected-access
    x, y = fit.pixel((555.5, 444.5))  # type: ignore[misc]
    assert (x, y) == pytest.approx(ecran_150((555.5, 444.5)), abs=1.0)


def test_couple_aberrant_isole_ne_fausse_pas_la_conversion() -> None:
    """Un seul couple faux (mouvement mal apparié) ne doit ni effacer ce qui est appris ni
    fausser la conversion qui suit : au pire ``None`` (repli), jamais un pixel faux."""
    fit = appris((300.0, 200.0), (420.0, 330.0), (500.0, 400.0), (350.0, 250.0))
    fit.add((380.0, 300.0), (10.0, 10.0))  # aberrant
    fit.add((600.0, 500.0), ecran_150((600.0, 500.0)))  # bon
    resultat = fit.pixel((450.0, 350.0))
    assert resultat is None or resultat == pytest.approx(ecran_150((450.0, 350.0)), abs=1.0)


def test_couple_aberrant_ne_detruit_pas_la_droite_apprise() -> None:
    fit = appris(*((300.0 + 11 * i, 200.0 + 7 * i) for i in range(12)))
    fit.add((380.0, 300.0), (10.0, 10.0))  # aberrant
    assert fit.pixel((450.0, 350.0)) == pytest.approx(ecran_150((450.0, 350.0)), abs=1.0)


def test_mouvement_horizontal_seul_donne_au_moins_le_pixel_exact() -> None:
    fit = appris(*((300.0 + 20 * i, 200.0) for i in range(10)))
    assert fit.pixel((320.0, 200.0)) == pytest.approx(ecran_150((320.0, 200.0)))
    assert fit.pixel((320.0, 260.0)) is None  # pas de pente verticale : repli du pointeur


def plus_haut(p: tuple[float, float]) -> tuple[float, float]:
    return ecran_150(p)[0], ecran_150(p)[1] + 300.0


def test_vue_redimensionnee_la_droite_se_reapprend() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0), (500.0, 400.0))
    for p in ((310.0, 210.0), (450.0, 380.0), (520.0, 300.0)):
        fit.add(p, plus_haut(p))
    assert fit.pixel((400.0, 250.0)) == pytest.approx(plus_haut((400.0, 250.0)), abs=1.0)


@pytest.mark.parametrize("grand", [1e12, -1e12, 1e300])
def test_coordonnees_tres_grandes_sans_erreur(grand: float) -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0))
    fit.add((grand, grand), (grand, grand))
    resultat = fit.pixel((grand, 0.0))
    assert resultat is None or all(math.isfinite(v) for v in resultat)
    fit.point((grand, grand))


def test_point_jamais_vu_apres_oubli_reste_none() -> None:
    fit = appris((300.0, 200.0), (420.0, 330.0))
    fit.clear()
    fit.add((300.0, 200.0), ecran_150((300.0, 200.0)))
    assert fit.point((0.0, 0.0)) is None
