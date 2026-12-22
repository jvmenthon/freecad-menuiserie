# SPDX-License-Identifier: LGPL-2.1-or-later
"""Étiquettes de cote écartées et forme ramenée sur sa nouvelle face (retours de jv du
2026-12-10 : « les labels se superposent », « bug sur la tranche »)."""

from __future__ import annotations

import itertools
from typing import Any

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
    fitted_on_face,
)
from freecad.menuiserie.core.machining._label_spread import LabelSlot, spread_labels
from freecad.menuiserie.core.machining._shape_box import shape_box
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)


def petite_lumiere(**values: Any) -> dict[str, Any]:
    """Lumière 50 x 20 au milieu d'une face de 800 x 200 (capture de jv)."""
    base = default_values(Mode.CUT)
    base.update(UReference="center", UOffset=0.0, VReference="center", VOffset=0.0)
    base.update(ShapeLength=50.0, ShapeWidth=20.0)
    base.update(values)
    return base


def _rect(at: tuple[float, float]) -> tuple[float, float, float, float]:
    return (at[0] - LABEL[0] / 2, at[1] - LABEL[1] / 2, at[0] + LABEL[0] / 2, at[1] + LABEL[1] / 2)


def _disjoint(a: tuple[float, float], b: tuple[float, float]) -> bool:
    ra, rb = _rect(a), _rect(b)
    return ra[2] <= rb[0] or rb[2] <= ra[0] or ra[3] <= rb[1] or rb[3] <= ra[1]


def test_etiquettes_de_la_forme_ne_se_touchent_plus() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    layout = edit.layout(Dessus())
    assert layout is not None
    labels = [dimension.label for _key, dimension in layout.dims]
    assert len(labels) == 7  # quatre positions, deux tailles, l'angle
    for first, second in itertools.combinations(labels, 2):
        assert _disjoint(first, second), (first, second)


def test_etiquette_d_une_cote_libre_reste_au_milieu() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    layout = edit.layout(Dessus())
    assert layout is not None
    left = dict(layout.dims)[DimKey.LEFT]
    assert left.label == left.middle and left.at is None


def test_clic_sur_une_etiquette_ecartee_ouvre_sa_saisie() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda key, _value: ouvertes.append(key)
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None
    moved = [(key, dim) for key, dim in layout.dims if dim.at is not None]
    assert moved
    key, dimension = moved[0]
    assert edit.press(vue, dimension.label)
    assert ouvertes == [key]


def test_spread_garde_la_premiere_et_ecarte_la_suivante() -> None:
    slots = [
        LabelSlot("a", (100.0, 100.0), (1.0, 0.0), LABEL),
        LabelSlot("b", (110.0, 100.0), (1.0, 0.0), LABEL),
    ]
    placed = spread_labels(slots)
    assert placed["a"] == (100.0, 100.0)
    assert _disjoint(placed["a"], placed["b"])


def test_spread_evite_une_poignee_et_ignore_les_valeurs_non_finies() -> None:
    slot = LabelSlot("a", (0.0, 0.0), (0.0, 0.0), LABEL)
    placed = spread_labels([slot], [((0.0, 0.0), 11.0)])
    assert placed["a"] != (0.0, 0.0)
    nan = LabelSlot("n", (float("nan"), 0.0), (1.0, 0.0), LABEL)
    assert spread_labels([nan])["n"] is nan.at


def test_forme_passee_sur_un_chant_y_revient_et_y_tient() -> None:
    """Capture de jv : lumière 100 x 72, posée à -43 du centre, passée sur le chant (18 mm)."""
    values = petite_lumiere(
        Face="Y+", ShapeLength=100.0, ShapeWidth=72.0, UOffset=-27.0, VOffset=-43.0
    )
    fitted = fitted_on_face(values, SIZE)
    box = shape_box(fitted, SIZE)
    assert box is not None
    assert box.size(1) <= box.extents[1]
    assert 0.0 <= box.centre[1] <= box.extents[1]
    assert fitted["UOffset"] == -27.0  # l'axe où elle tient garde sa cote


def test_forme_qui_tient_sur_sa_nouvelle_face_ne_change_pas() -> None:
    values = petite_lumiere(Face="Z-")
    assert fitted_on_face(values, SIZE) == values


class Loin(Dessus):
    """Même face vue de deux fois plus loin : les étiquettes s'écarteraient autrement."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at[0] / 2, at[1] / 2

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel[0] * 2, pixel[1] * 2


def test_clic_sur_l_etiquette_dessinee_meme_si_la_vue_a_bouge() -> None:
    """Retour de jv : le clic sur une cote ne marchait pas avant d'avoir bougé la vue."""
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda key, _value: ouvertes.append(key)
    dessinee = edit.layout(Dessus())
    assert dessinee is not None
    key, dimension = next((k, d) for k, d in dessinee.dims if d.at is not None)
    loin = Loin()
    assert edit.press(loin, loin.to_screen(dimension.label))
    assert ouvertes == [key]


def test_disposition_dessinee_oubliee_quand_la_forme_change() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.layout(Dessus())
    edit.reset(petite_lumiere(UOffset=100.0))
    layout = edit.layout()
    assert layout is not None and layout.centre[0] == 500.0


def test_etiquettes_restent_sur_leur_ligne_de_cote() -> None:
    """Retour de jv : « la cote doit être dans l'axe »."""
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    layout = edit.layout(Dessus())
    assert layout is not None
    for key, dimension in layout.dims:
        if key is DimKey.ANGLE:
            continue
        (u0, v0), (u1, v1) = dimension.start, dimension.end
        u, v = dimension.label
        if v0 == v1:  # ligne horizontale : l'étiquette garde sa hauteur
            assert v == v0, key
        else:
            assert u == u0 == u1, key


def test_cercle_d_une_poignee_exclu_de_la_zone_de_clic_d_une_etiquette() -> None:
    edit = ShapeEditor(petite_lumiere(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda key, _value: ouvertes.append(key)
    vue = Dessus()
    edit.layout(vue)
    edit.label_size = lambda _key, _text: (900.0, 900.0)  # zones de clic qui couvrent tout
    assert edit.press(vue, (400.0, 100.0))  # centre de la forme, sous une étiquette
    assert edit.dragging and not ouvertes  # la poignée l'emporte
    edit.release()
    assert edit.press(vue, (700.0, 190.0))  # loin des poignées : l'étiquette est cliquée
    assert ouvertes and not edit.dragging


# --- places bornées à la vue, étiquette sans place libre -------------------------------------

LIGNE = LabelSlot("a", (0.0, 0.0), (100.0, 0.0), LABEL)  # ligne de -50 à 50, milieu en (0, 0)


def test_places_essayees_bornees_a_la_vue() -> None:
    gene = [((0.0, 0.0), 12.0)]  # une poignée sur le milieu : l'étiquette doit glisser
    vue = (-200.0, -50.0, 40.0, 50.0)
    placed = spread_labels([LIGNE], gene, vue)["a"]
    assert placed[0] + LABEL[0] / 2 <= vue[2]
    sans_borne = spread_labels([LIGNE], gene)["a"]
    assert sans_borne[0] > 0 and placed[0] < 0  # le glissement vers la droite sortait de la vue


def test_sans_place_libre_etiquette_au_dela_du_bout_de_sa_ligne() -> None:
    murs = [((float(x), 0.0), 30.0) for x in range(-400, 401, 40)]
    x, y = spread_labels([LIGNE], murs)["a"]
    assert (abs(x), y) == (50.0 + LABEL[0] / 2 + 4.0, 0.0)


def test_au_dela_du_bout_reste_dans_la_vue() -> None:
    murs = [((float(x), 0.0), 30.0) for x in range(-400, 401, 40)]
    vue = (-1000.0, -50.0, 60.0, 50.0)  # le bout de droite sortirait de la vue
    assert spread_labels([LIGNE], murs, vue)["a"][0] < 0


# --- étiquette sans place sur sa ligne : elle passe devant (jv, 2026-12-18) ------------------


class VueDeJv:
    """Vue de la capture de jv du 2026-12-18 : 1,44 pixel par mm, y vers le bas."""

    scale = 1.44

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at[0] * self.scale - 130.0, 432.0 - at[1] * self.scale

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (pixel[0] + 130.0) / self.scale, (432.0 - pixel[1]) / self.scale

    def mm(self, pixels: float) -> float:
        return pixels / self.scale


def test_cote_du_haut_plus_cachee_par_la_cote_de_largeur() -> None:
    """Capture de jv : forme 160 x 50 agrandie, la cote de largeur couvrait la cote du haut."""
    edit = ShapeEditor(
        petite_lumiere(ShapeLength=160.0, ShapeWidth=50.0, UOffset=-30.0), SIZE, lambda _v: None
    )
    edit.label_size = lambda _key, _text: (55.0, 26.0)
    edit.view_bounds = lambda: (0.0, 0.0, 922.0, 582.0)
    vue = VueDeJv()
    layout = edit.layout(vue)
    assert layout is not None
    pixels = {key: vue.to_screen(dimension.label) for key, dimension in layout.dims}
    for first, second in itertools.combinations(pixels.values(), 2):
        assert abs(first[0] - second[0]) >= 55.0 or abs(first[1] - second[1]) >= 26.0


def test_etiquette_sans_place_passe_devant_et_la_premiere_glisse() -> None:
    haute = LabelSlot("haut", (0.0, 0.0), (0.0, 40.0), LABEL)  # ligne courte, bloquée
    large = LabelSlot("large", (0.0, 0.0), (400.0, 0.0), LABEL)  # ligne longue
    murs = [((0.0, y), 12.0) for y in (-36.0, 36.0)]  # poignées aux deux bouts de la courte
    placed = spread_labels([large, haute], murs, (-300.0, -40.0, 300.0, 40.0))
    assert placed["haut"] == (0.0, 0.0)  # au milieu de sa ligne, seule place libre
    assert placed["large"][1] == 0.0 and _disjoint(placed["large"], placed["haut"])


def test_sans_place_nulle_part_toutes_les_etiquettes_sont_posees() -> None:
    murs = [((float(x), 0.0), 30.0) for x in range(-400, 401, 40)]
    autre = LabelSlot("b", (0.0, 0.0), (100.0, 0.0), LABEL)
    placed = spread_labels([LIGNE, autre], murs)
    alone = spread_labels([LIGNE], murs)
    assert placed["a"] == alone["a"]  # rien de mieux ailleurs : la première garde sa pose
    assert set(placed) == {"a", "b"}
