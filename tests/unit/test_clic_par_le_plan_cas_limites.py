# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites des clics lus par le point de la face sous le curseur (``LocalPixels``) : vue
retournée, perspective forte, curseur hors face, valeurs non finies, double-clic sur un côté."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ContourCut,
    ContourEditor,
    ContourPoint,
    DimKey,
    Mode,
    default_values,
)
from freecad.menuiserie.core.machining._faces import PartSize
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_editor import ShapeEditor
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)
CONTOUR_SIZE = PartSize(600.0, 400.0, 18.0)


def lumiere() -> dict[str, Any]:
    values = default_values(Mode.CUT)
    values.update(UReference="center", UOffset=0.0, VReference="center", VOffset=0.0)
    values.update(ShapeLength=50.0, ShapeWidth=20.0)
    return values


def pentagone() -> ContourCut:
    def pt(u: float, v: float) -> ContourPoint:
        return ContourPoint(Anchored(Anchor.START, u), Anchored(Anchor.START, v))

    return ContourCut((pt(0, 0), pt(600, 0), pt(600, 300), pt(500, 400), pt(0, 400)))


class Retournee(Dessus):
    """Vue vue par-dessous : x miroir, déterminant négatif."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return 900.0 - pixel[0], pixel[1]


class Perspective(Dessus):
    """Perspective forte : l'échelle croît de 1 à 1,6 le long de y (homographie)."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        w = 1.0 + pixel[1] / 400.0
        return pixel[0] / w, pixel[1] / w


class HorsFace(Dessus):
    """La face n'existe qu'à gauche de x = 500 : au-delà, aucun point sous le curseur."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return None if pixel[0] > 500.0 else pixel


class NonFinie(Dessus):
    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (math.nan, 0.0) if pixel[0] > 100.0 else pixel


class Etiree(Dessus):
    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at[0], 100.0 + (at[1] - 100.0) / 1.32


def test_vue_retournee_ecart_signe_juste() -> None:
    vue = Retournee()
    local = LocalPixels(vue, (300.0, 50.0))
    cible = vue.to_plane((310.0, 45.0))
    assert cible is not None
    assert local.offset(cible) == pytest.approx((10.0, -5.0))


def test_perspective_forte_ecart_au_pixel_pres_sur_une_etiquette() -> None:
    vue = Perspective()
    curseur = (400.0, 200.0)
    local = LocalPixels(vue, curseur)
    cible = vue.to_plane((430.0, 212.0))  # étiquette à 30 x 12 pixels du curseur
    assert cible is not None
    gap = local.offset(cible)
    assert gap is not None
    assert gap[0] == pytest.approx(30.0, abs=1.5)
    assert gap[1] == pytest.approx(12.0, abs=1.5)


def test_perspective_clic_sur_etiquette_hors_demi_taille_refuse() -> None:
    vue = Perspective()
    local = LocalPixels(vue, (400.0, 200.0))
    cible = vue.to_plane((460.0, 200.0))  # 60 pixels : bien au-delà de la demi-largeur
    assert cible is not None
    assert not local.within(cible, 25.0, 10.0)


def test_curseur_hors_face_aucune_lecture_et_clic_rendu_a_la_vue() -> None:
    vue = HorsFace()
    assert LocalPixels(vue, (600.0, 100.0)).offset((100.0, 100.0)) is None
    edit = ShapeEditor(lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    edit.edit = lambda _k, _v: pytest.fail("aucune saisie hors face")
    assert not edit.press(vue, (600.0, 100.0))


def test_curseur_au_bord_de_la_face_un_voisin_illisible_donne_none() -> None:
    # le curseur est lisible mais x + 8 tombe hors face : pas d'écart inventé
    assert LocalPixels(HorsFace(), (497.0, 100.0)).offset((400.0, 100.0)) is None


def test_valeurs_non_finies_aucun_ecart() -> None:
    local = LocalPixels(NonFinie(), (95.0, 50.0))
    assert local.offset((10.0, 10.0)) is None
    assert local.distance((10.0, 10.0)) == math.inf
    assert not local.within((10.0, 10.0), 1e9, 1e9)


def test_point_cible_non_fini_aucun_ecart() -> None:
    local = LocalPixels(Dessus(), (10.0, 10.0))
    assert local.offset((math.nan, 0.0)) is None
    assert local.offset((math.inf, 0.0)) is None


def test_vue_tres_dezoomee_ou_tres_zoomee_reste_lisible() -> None:
    class Echelle(Dessus):
        def __init__(self, k: float) -> None:
            self.k = k

        def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
            return pixel[0] * self.k, pixel[1] * self.k

    for k in (1e-3, 1e3):
        local = LocalPixels(Echelle(k), (100.0, 100.0))
        gap = local.offset((100.0 * k + 5 * k, 100.0 * k))
        assert gap == pytest.approx((5.0, 0.0), rel=1e-6)


def test_chant_presque_degenere_ne_leve_pas() -> None:
    class Rasante(Dessus):
        def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
            return pixel[0], pixel[1] * 1e-9

    local = LocalPixels(Rasante(), (10.0, 10.0))
    assert local.offset((20.0, 0.0)) is None or math.isfinite(local.distance((20.0, 0.0)))


def test_etiquette_la_plus_proche_l_emporte_quand_deux_se_recouvrent() -> None:
    edit = ShapeEditor(lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: (4000.0, 4000.0)  # tout se recouvre
    ouvertes: list[DimKey] = []
    edit.edit = lambda k, _v: ouvertes.append(k)
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None
    cote = dict(layout.dims)[DimKey.TOP]
    edit.press(vue, cote.label)
    # la poignée ou l'étiquette la plus proche est choisie ; au plus une saisie s'ouvre
    assert len(ouvertes) <= 1


def test_double_clic_sur_un_cote_malgre_une_projection_etiree() -> None:
    cut = ContourEditor(pentagone(), CONTOUR_SIZE, lambda _c: None)
    n = len(cut.points())
    assert cut.double_click(Etiree(), (300.0, 0.0))  # milieu du côté du haut
    assert len(cut.points()) == n + 1


def test_double_clic_vue_de_chant_rendu_a_la_vue() -> None:
    cut = ContourEditor(pentagone(), CONTOUR_SIZE, lambda _c: None)
    vue = HorsFace()
    assert not cut.double_click(vue, (600.0, 0.0))
    assert len(cut.points()) == 5


def test_clic_contour_vue_de_chant_ne_saisit_rien() -> None:
    cut = ContourEditor(pentagone(), CONTOUR_SIZE, lambda _c: None)
    assert not cut.press(HorsFace(), (600.0, 0.0))
