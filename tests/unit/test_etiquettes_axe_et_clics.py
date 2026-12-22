# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites du retour de jv « la cote doit être dans l'axe, il y a toujours des clics non
fonctionnels » : glissement des étiquettes le long de leur ligne, et clic sur une étiquette."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.machining import DimKey, PartSize, ShapeEditor
from freecad.menuiserie.core.machining._label_spread import (
    MAX_STEPS,
    LabelSlot,
    spread_labels,
)
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_forme_vue_etiquettes import petite_lumiere

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)


def editeur(**values: Any) -> tuple[ShapeEditor, list[DimKey]]:
    edit = ShapeEditor(petite_lumiere(**values), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda key, _value: ouvertes.append(key)
    return edit, ouvertes


def _distance_a_la_droite(
    point: tuple[float, float], origine: tuple[float, float], direction: tuple[float, float]
) -> float:
    norme = math.hypot(*direction)
    return abs(
        (point[0] - origine[0]) * direction[1] / norme
        - (point[1] - origine[1]) * direction[0] / norme
    )


class Tournee:
    """Vue tournée de 90 degrés (x écran = -v, y écran = u), échelle 1 pixel par mm."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return (-at[1], at[0])

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (pixel[1], -pixel[0])

    def mm(self, pixels: float) -> float:
        return pixels


class Oblique:
    """Vue tournée de 30 degrés."""

    C, S = math.cos(math.radians(30)), math.sin(math.radians(30))

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return (self.C * at[0] - self.S * at[1], self.S * at[0] + self.C * at[1])

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (self.C * pixel[0] + self.S * pixel[1], -self.S * pixel[0] + self.C * pixel[1])

    def mm(self, pixels: float) -> float:
        return pixels


# --- Glissement le long de la ligne ---------------------------------------------------------


@pytest.mark.parametrize("vue", [Dessus(), Tournee(), Oblique()], ids=["dessus", "90", "30"])
def test_etiquettes_restent_sur_la_droite_de_leur_ligne_en_vue_tournee(vue: Any) -> None:
    edit, _ = editeur()
    layout = edit.layout(vue)
    assert layout is not None
    for key, dim in layout.dims:
        if key is DimKey.ANGLE or dim.start == dim.end:
            continue
        a, b = vue.to_screen(dim.start), vue.to_screen(dim.end)
        direction = (b[0] - a[0], b[1] - a[1])
        ecart = _distance_a_la_droite(vue.to_screen(dim.label), a, direction)
        assert ecart < 1e-6, (key, ecart)


def test_deux_etiquettes_identiques_se_separent_sur_la_meme_ligne() -> None:
    fentes = [LabelSlot(i, (100.0, 100.0), (1.0, 1.0), LABEL) for i in range(3)]
    placees = spread_labels(fentes)
    for point in placees.values():
        assert _distance_a_la_droite(point, (100.0, 100.0), (1.0, 1.0)) < 1e-9
    assert len({tuple(round(c, 6) for c in p) for p in placees.values()}) == 3


def test_etiquette_cachee_sous_une_autre_sur_une_ligne_courte() -> None:
    """Ligne de 0,001 px : la direction vient de la ligne, sans division par zéro."""
    fentes = [
        LabelSlot("a", (0.0, 0.0), (1e-3, 0.0), LABEL),
        LabelSlot("b", (0.0, 0.0), (1e-3, 0.0), LABEL),
    ]
    placees = spread_labels(fentes)
    assert placees["a"] == (0.0, 0.0)
    assert placees["b"][1] == 0.0 and abs(placees["b"][0]) >= LABEL[0] / 2


@pytest.mark.parametrize("along", [(0.0, 0.0), (1e-9, 1e-9), (math.nan, 0.0), (math.inf, 1.0)])
def test_ligne_nulle_ou_non_finie_ne_plante_pas(along: tuple[float, float]) -> None:
    fentes = [LabelSlot("a", (0.0, 0.0), along, LABEL), LabelSlot("b", (0.0, 0.0), along, LABEL)]
    placees = spread_labels(fentes)
    assert all(math.isfinite(c) for p in placees.values() for c in p)


def test_ligne_nulle_glisse_a_la_verticale() -> None:
    fentes = [
        LabelSlot("a", (5.0, 5.0), (0.0, 0.0), LABEL),
        LabelSlot("b", (5.0, 5.0), (0.0, 0.0), LABEL),
    ]
    assert spread_labels(fentes)["b"][0] == 5.0


@pytest.mark.parametrize("valeur", [math.nan, math.inf, -math.inf])
def test_taille_ou_position_non_finie_laisse_l_etiquette_en_place(valeur: float) -> None:
    fentes = [
        LabelSlot("a", (1.0, 2.0), (1.0, 0.0), (valeur, 20.0)),
        LabelSlot("b", (valeur, 2.0), (1.0, 0.0), LABEL),
    ]
    placees = spread_labels(fentes)
    assert placees["a"] == (1.0, 2.0)
    assert placees["b"][1] == 2.0


def test_trop_d_etiquettes_le_cout_reste_borne_et_tout_est_place() -> None:
    fentes = [LabelSlot(i, (0.0, 0.0), (1.0, 0.0), LABEL) for i in range(200)]
    placees = spread_labels(fentes, [((0.0, 0.0), 12.0)] * 50)
    assert len(placees) == 200
    portee = (MAX_STEPS * (LABEL[0] + 4.0)) / 2 + 1e-6
    assert all(abs(p[0]) <= portee and p[1] == 0.0 for p in placees.values())


def test_taille_negative_ou_nulle_ne_plante_pas() -> None:
    fentes = [
        LabelSlot(0, (0.0, 0.0), (1.0, 0.0), (-10.0, 0.0)),
        LabelSlot(1, (0.0, 0.0), (1.0, 0.0), (0.0, 0.0)),
    ]
    assert len(spread_labels(fentes)) == 2


def test_etiquette_poussee_hors_de_la_face_reste_sur_sa_ligne_et_pres_du_milieu() -> None:
    """Forme collée au bord : l'étiquette peut sortir de la face mais pas de sa ligne, et pas de
    plus de MAX_STEPS demi-pas."""
    edit, _ = editeur(UReference="start", UOffset=0.0, ShapeLength=20.0)
    layout = edit.layout(Dessus())
    assert layout is not None
    for key, dim in layout.dims:
        if key is DimKey.ANGLE or dim.start == dim.end:
            continue
        milieu = ((dim.start[0] + dim.end[0]) / 2, (dim.start[1] + dim.end[1]) / 2)
        assert math.dist(dim.label, milieu) <= MAX_STEPS * (max(LABEL) + 4.0) / 2 + 1e-6, key


def test_etiquette_hors_face_garde_un_milieu_si_la_vue_ne_ramene_pas_sur_la_face() -> None:
    class Chant(Dessus):
        def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
            return None

    edit, _ = editeur()
    layout = edit.layout(Chant())
    assert layout is not None
    for key, dim in layout.dims:
        if key is DimKey.ANGLE or dim.start == dim.end:
            continue
        milieu = ((dim.start[0] + dim.end[0]) / 2, (dim.start[1] + dim.end[1]) / 2)
        assert dim.label == pytest.approx(milieu), key


# --- Clic sur une étiquette ---------------------------------------------------------------


def _centre_etiquette(edit: ShapeEditor, vue: Any, cle: DimKey) -> tuple[float, float]:
    layout = edit.layout(vue)
    assert layout is not None
    centre: tuple[float, float] = vue.to_screen(dict(layout.dims)[cle].label)
    return centre


def test_clic_au_bord_de_la_marge_est_pris_et_juste_au_dela_ne_l_est_pas() -> None:
    edit, ouvertes = editeur()
    vue = Dessus()
    x, y = _centre_etiquette(edit, vue, DimKey.LEFT)
    limite = LABEL[0] / 2 + 3.0
    assert edit.press(vue, (x + limite, y))
    assert ouvertes == [DimKey.LEFT]
    ouvertes.clear()
    edit.press(vue, (x + limite + 0.5, y))
    assert DimKey.LEFT not in ouvertes


@pytest.mark.parametrize("vue", [Tournee(), Oblique()], ids=["90", "30"])
def test_clic_au_centre_de_chaque_etiquette_en_vue_tournee(vue: Any) -> None:
    edit, ouvertes = editeur()
    layout = edit.layout(vue)
    assert layout is not None
    for key, dim in layout.dims:
        ouvertes.clear()
        x, y = vue.to_screen(dim.label)
        assert edit.press(vue, (x, y)), key
        assert ouvertes and not edit.dragging, key
        # le centre exact d'une étiquette ouvre la sienne (ou une voisine qui la recouvre)
        assert ouvertes[0] is key or _recouvre(layout, vue, key, ouvertes[0], (x, y)), key


def _recouvre(layout: Any, vue: Any, a: DimKey, b: DimKey, pixel: tuple[float, float]) -> bool:
    centres = {k: vue.to_screen(d.label) for k, d in layout.dims}
    return math.dist(centres[b], pixel) <= math.dist(centres[a], pixel)


def test_etiquette_cachee_sous_une_autre_la_plus_proche_l_emporte() -> None:
    edit, ouvertes = editeur()
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None
    # même taille énorme pour toutes : le clic va à l'étiquette dont le centre est le plus proche
    edit.label_size = lambda _key, _text: (2000.0, 2000.0)
    cible = DimKey.LEFT
    x, y = vue.to_screen(dict(layout.dims)[cible].label)
    assert edit.press(vue, (x + 0.1, y))
    assert ouvertes == [cible]


def test_clic_loin_de_tout_ne_s_ouvre_pas_et_revient_a_la_vue() -> None:
    edit, ouvertes = editeur()
    assert edit.press(Dessus(), (5000.0, 5000.0)) is False
    assert not ouvertes


@pytest.mark.parametrize("pixel", [(math.nan, 0.0), (0.0, math.nan), (math.inf, math.inf)])
def test_clic_non_fini_ne_plante_pas_et_n_ouvre_rien(pixel: tuple[float, float]) -> None:
    edit, ouvertes = editeur()
    edit.press(Dessus(), pixel)
    assert not ouvertes and not edit.dragging


@pytest.mark.parametrize("taille", [(0.0, 0.0), (-50.0, -20.0), (math.nan, math.nan)])
def test_etiquette_de_taille_degeneree_n_avale_pas_les_poignees(
    taille: tuple[float, float],
) -> None:
    """Une étiquette mesurée à zéro, négative ou NaN ne doit pas voler le clic sur la poignée du
    centre (seule la marge de 3 px reste, sauf si elle est absente)."""
    edit, ouvertes = editeur()
    vue = Dessus()
    edit.layout(vue)
    edit.label_size = lambda _key, _text: taille
    layout = edit.layout(vue)
    assert layout is not None
    centre = layout.centre
    assert edit.press(vue, centre)
    assert edit.dragging, ouvertes


def test_poignee_du_centre_reste_atteignable_quand_une_etiquette_la_recouvre_a_moitie() -> None:
    """Évènement avalé à tort : un clic sur la poignée du centre, hors de toute étiquette."""
    edit, ouvertes = editeur()
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None
    libres = [
        p
        for p in [
            (layout.centre[0] + dx, layout.centre[1] + dy)
            for dx in range(-6, 7)
            for dy in range(-6, 7)
        ]
        if all(
            abs(p[0] - d.label[0]) > LABEL[0] / 2 + 3 or abs(p[1] - d.label[1]) > LABEL[1] / 2 + 3
            for _k, d in layout.dims
        )
    ]
    if not libres:
        pytest.skip("le centre est entièrement recouvert par des étiquettes")
    assert edit.press(vue, libres[0])
    assert edit.dragging and not ouvertes


def test_place_sur_la_ligne_qui_touche_moins_l_emporte_sur_le_bout() -> None:
    """Au-delà des bouts, deux obstacles ; sur la ligne, un seul : l'étiquette reste au milieu."""
    slot = LabelSlot("cote", (0.0, 0.0), (100.0, 0.0), (20.0, 10.0))
    obstacles = [((0.0, 0.0), 110.0), ((65.0, 0.0), 5.0), ((-65.0, 0.0), 5.0)]
    assert spread_labels([slot], obstacles) == {"cote": (0.0, 0.0)}


def test_a_egalite_le_bout_de_la_ligne_l_emporte() -> None:
    """Toutes les places touchent un obstacle : l'étiquette part au-delà d'un bout."""
    slot = LabelSlot("cote", (0.0, 0.0), (100.0, 0.0), (20.0, 10.0))
    assert spread_labels([slot], [((0.0, 0.0), 300.0)]) == {"cote": (64.0, 0.0)}
