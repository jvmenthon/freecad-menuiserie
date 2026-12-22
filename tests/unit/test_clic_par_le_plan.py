# SPDX-License-Identifier: LGPL-2.1-or-later
"""Clics sur les étiquettes et les poignées lus par le point de la face sous le curseur, comme
le glissement (``LocalPixels``) : justes même quand la projection vers l'écran (``to_screen``)
s'écarte de l'image dessinée (traces de jv du 2026-12-16 et du 2026-12-17, Windows à 150 %)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.machining import ContourEditor, DimKey
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from freecad.menuiserie.core.machining._shape_editor import ShapeEditor
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import pentagon
from tests.unit.test_usinage_forme_vue_etiquettes import LABEL, SIZE, Loin, petite_lumiere

MIDDLE_Y = 100.0  # milieu de la face de 800 x 200 en vue de dessus
STRETCH = 1.32  # écart relevé chez jv : image étirée en hauteur autour du milieu


class ProjectionFausse(Dessus):
    """Point sous le curseur juste, projection vers l'écran étirée en hauteur (comme chez jv)."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at[0], MIDDLE_Y + (at[1] - MIDDLE_Y) / STRETCH


class Tournee(Dessus):
    """Face tournée de 30° et vue à 2 pixels par mm, décalée."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        x, y = (pixel[0] - 40.0) / 2.0, (pixel[1] - 10.0) / 2.0
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        return c * x + s * y, -s * x + c * y


class DeChant(Dessus):
    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return None


class Ecrasee(Dessus):
    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel[0], 0.0  # toute la hauteur de l'écran sur une seule ligne de la face


def test_ecart_exact_dans_une_vue_tournee() -> None:
    vue = Tournee()
    curseur = (300.0, 220.0)
    local = LocalPixels(vue, curseur)
    cible = vue.to_plane((312.0, 211.0))
    assert cible is not None
    gap = local.offset(cible)
    assert gap is not None
    assert gap == pytest.approx((12.0, -9.0))
    assert local.distance(cible) == pytest.approx(15.0)
    assert local.within(cible, 12.5, 9.5) and not local.within(cible, 11.5, 9.5)


@pytest.mark.parametrize("vue", [DeChant(), Ecrasee()])
def test_face_illisible_sous_le_curseur_aucun_ecart(vue: Dessus) -> None:
    local = LocalPixels(vue, (10.0, 10.0))
    assert local.offset((10.0, 10.0)) is None
    assert local.distance((10.0, 10.0)) == math.inf
    assert not local.within((10.0, 10.0), 1e9, 1e9)


@pytest.mark.parametrize("key", [DimKey.TOP, DimKey.BOTTOM, DimKey.LEFT, DimKey.RIGHT])
def test_clic_sur_l_etiquette_malgre_une_projection_etiree(key: DimKey) -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda k, _value: ouvertes.append(k)
    vue = ProjectionFausse()
    layout = edit.layout(vue)
    assert layout is not None
    dimension = dict(layout.dims)[key]
    assert edit.press(vue, dimension.label)  # vue de dessus : 1 pixel par mm, là où c'est dessiné
    assert ouvertes == [key]


def test_poignee_saisie_malgre_une_projection_etiree() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    edit.edit = lambda _k, _value: pytest.fail("la poignée l'emporte sur l'étiquette")
    vue = ProjectionFausse()
    layout = edit.layout(vue)
    assert layout is not None
    side = max(layout.sides, key=lambda entry: entry[1][1])[1]  # côté du haut, loin du milieu
    assert edit.press(vue, side)


def test_point_du_contour_saisi_malgre_une_projection_etiree() -> None:
    cut = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _c: None)
    vue = ProjectionFausse()
    haut = max(cut.points(), key=lambda point: point[1])
    assert cut.press(vue, haut)
    assert cut.points()[cut.active] == haut


def test_seuil_relatif_au_zoom_extreme() -> None:
    class Microscope(Dessus):
        def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
            return pixel[0] * 1e-6, pixel[1] * 1e-6  # 1 µm par pixel : déterminant 1e-12

    local = LocalPixels(Microscope(), (100.0, 100.0))
    assert local.offset((100e-6 + 5e-6, 100e-6)) == pytest.approx((5.0, 0.0))
    assert local.at == pytest.approx((100e-6, 100e-6))


def test_vue_de_chant_rend_le_clic_a_la_vue() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    edit.edit = lambda _k, _value: pytest.fail("aucune saisie de chant")
    layout = edit.layout(Dessus())
    assert layout is not None
    assert not edit.press(DeChant(), layout.centre)


def test_second_clic_apres_un_zoom_vise_l_etiquette_dessinee() -> None:
    """Retour de jv du 2026-12-17 : après un zoom, l'ouverture de la saisie recalculait la
    disposition au zoom du moment et le clic suivant visait là où rien n'est dessiné."""
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda k, _value: ouvertes.append(k)
    dessinee = edit.layout(Dessus())
    assert dessinee is not None
    zoomee = Loin()
    assert edit.shown_layout(zoomee) is dessinee  # le champ se pose sur l'étiquette dessinée
    for key, dimension in dessinee.dims:
        assert edit.press(zoomee, zoomee.to_screen(dimension.label)), key
        edit.shown_layout(zoomee)  # ce que fait l'ouverture de la saisie (ShapeHandles.ask)
    assert ouvertes == [key for key, _dimension in dessinee.dims]


class Inclinee(Dessus):
    """Face très inclinée : 1 pixel vaut 1 mm en u mais 4 mm en v."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at[0], at[1] / 4

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel[0], pixel[1] * 4

    def mm(self, pixels: float) -> float:
        return pixels  # échelle unique, fausse en v : ce que le double-clic ne lit plus


def test_double_clic_sur_un_cote_mesure_en_pixels_sur_une_face_inclinee() -> None:
    vue = Inclinee()
    cut = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _c: None)
    bas = vue.to_screen((300.0, 0.0))  # milieu du côté du bas
    assert not cut.double_click(vue, (bas[0], bas[1] + 8.0))  # 8 px : trop loin
    assert cut.double_click(vue, (bas[0], bas[1] + 2.0))  # 2 px (8 mm) : sur le côté
