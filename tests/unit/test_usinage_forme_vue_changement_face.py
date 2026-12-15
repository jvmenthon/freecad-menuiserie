# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites des étiquettes de cote écartées et de la forme ramenée sur sa nouvelle face
(retours de jv du 2026-12-10) : vue tournée, étiquettes impossibles à écarter, série répartie,
forme tournée, rond plus grand que la face, face inchangée."""

from __future__ import annotations

import itertools
import math
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
    fitted_on_face,
)
from freecad.menuiserie.core.machining._label_spread import (
    MAX_STEPS,
    LabelSlot,
    spread_labels,
)
from freecad.menuiserie.core.machining._shape_box import shape_box
from tests.unit.aides_freecad import imported_with_stubs
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)
_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


class Tournee(Dessus):
    """Vue de dessus tournée de 90° : x écran = -y plan, y écran = x plan."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return (-at[1], at[0])

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (pixel[1], -pixel[0])


def valeurs(**values: Any) -> dict[str, Any]:
    base = default_values(Mode.CUT)
    base.update(ShapeLength=50.0, ShapeWidth=20.0)
    base.update(values)
    return base


def _disjoint(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return abs(a[0] - b[0]) >= LABEL[0] or abs(a[1] - b[1]) >= LABEL[1]


# --- vue tournée de 90 degrés ------------------------------------------------------------


def test_vue_tournee_etiquettes_disjointes_en_pixels() -> None:
    edit = ShapeEditor(valeurs(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    vue = Tournee()
    layout = edit.layout(vue)
    assert layout is not None
    pixels = [vue.to_screen(dimension.label) for _key, dimension in layout.dims]
    assert len(pixels) == 7
    for first, second in itertools.combinations(pixels, 2):
        assert _disjoint(first, second), (first, second)


def test_vue_tournee_clic_sur_etiquette_ecartee() -> None:
    edit = ShapeEditor(valeurs(), SIZE, lambda _v: None)
    edit.label_size = lambda _key, _text: LABEL
    ouvertes: list[DimKey] = []
    edit.edit = lambda key, _value: ouvertes.append(key)
    vue = Tournee()
    layout = edit.layout(vue)
    assert layout is not None
    moved = [(key, dim) for key, dim in layout.dims if dim.at is not None]
    assert moved
    for key, dimension in moved:
        ouvertes.clear()
        assert edit.press(vue, vue.to_screen(dimension.label))
        assert len(ouvertes) == 1  # la plus proche l'emporte
        del key


# --- étiquettes impossibles à écarter --------------------------------------------------------


def test_obstacle_immense_pose_l_etiquette_au_dela_du_bout_sans_planter() -> None:
    slot = LabelSlot("a", (10.0, 10.0), (1.0, 0.0), LABEL)
    placed = spread_labels([slot], [((0.0, 0.0), 1e9)])
    assert placed["a"] == (10.0 + 0.5 + LABEL[0] / 2 + 4.0, 10.0)  # collée au bout de la ligne


def test_nombreuses_etiquettes_confondues_toutes_placees_et_finies() -> None:
    slots = [LabelSlot(i, (0.0, 0.0), (1.0, 0.0), LABEL) for i in range(200)]
    placed = spread_labels(slots)
    assert set(placed) == set(range(200))
    assert all(math.isfinite(x) and math.isfinite(y) for x, y in placed.values())
    # au plus MAX_STEPS pas de chaque côté, dans les deux directions
    assert all(
        max(abs(x), abs(y)) <= MAX_STEPS * (LABEL[0] + 4.0) + 1e-9 for x, y in placed.values()
    )


def test_etiquette_de_taille_nulle_ou_negative_ne_plante_pas() -> None:
    slots = [
        LabelSlot("z", (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)),
        LabelSlot("n", (0.0, 0.0), (1.0, 1.0), (-5.0, -5.0)),
    ]
    placed = spread_labels(slots)
    assert set(placed) == {"z", "n"}


def test_ligne_de_cote_infinie_ou_nan_garde_le_milieu() -> None:
    slot = LabelSlot("i", (1.0, 2.0), (float("inf"), 0.0), LABEL)
    assert spread_labels([slot])["i"] == (1.0, 2.0)


def test_obstacle_non_fini_est_ignore() -> None:
    slot = LabelSlot("a", (0.0, 0.0), (1.0, 0.0), LABEL)
    placed = spread_labels([slot], [((float("nan"), 0.0), 11.0), ((0.0, 0.0), float("inf"))])
    assert placed["a"] == (0.0, 0.0)


# --- forme qui change de face ----------------------------------------------------------------


def test_rond_plus_grand_que_la_face_tient_sur_les_deux_axes() -> None:
    """Rond Ø 100 sur un bout de 30 x 18 : il doit tenir (Ø <= 18) sans devenir minuscule."""
    taille = PartSize(30.0, 18.0, 18.0)
    values = valeurs(Face="Y+", ShapeKind="round", ShapeDiameter=100.0)
    fitted = fitted_on_face(values, taille)
    box = shape_box(fitted, taille)
    assert box is not None
    assert box.size(0) <= box.extents[0] and box.size(1) <= box.extents[1]
    # la moitié de la face sur l'axe qui déborde (15 mm), qui tient aussi sur l'autre ; jamais
    # réduit deux fois (1,35 mm avant la revue)
    assert fitted["ShapeDiameter"] == pytest.approx(15.0)


def test_rond_plus_grand_sur_un_seul_axe_prend_la_moitie_du_chant() -> None:
    values = valeurs(Face="Y+", ShapeKind="round", ShapeDiameter=100.0)
    assert fitted_on_face(values, SIZE)["ShapeDiameter"] == pytest.approx(9.0)


def test_forme_tournee_plus_grande_que_la_face_tient_apres_changement() -> None:
    values = valeurs(Face="Y+", ShapeLength=100.0, ShapeWidth=72.0, ShapeRotation=30.0)
    fitted = fitted_on_face(values, SIZE)
    box = shape_box(fitted, SIZE)
    assert box is not None
    # boîte de la forme tournée (ShapeBox.size) : doit tenir dans le chant de 18 mm
    assert box.size(1) <= box.extents[1]


def test_forme_tournee_posee_hors_de_la_face_revient_au_milieu() -> None:
    values = valeurs(Face="Y+", ShapeRotation=30.0, VReference="start", VOffset=150.0)
    fitted = fitted_on_face(values, SIZE)
    box = shape_box(fitted, SIZE)
    assert box is not None
    assert 0.0 <= box.centre[1] <= box.extents[1]


def test_serie_repartie_garde_ses_marges_en_changeant_de_face() -> None:
    values = valeurs(
        Face="Z+",
        ShapeLength=100.0,
        ShapeWidth=72.0,
        SeriesKind="line",
        SeriesDirection="u",
        CountU=3,
        MarginStartU=50.0,
        MarginEndU=50.0,
    )
    fitted = fitted_on_face({**values, "Face": "Y+"}, SIZE)
    assert (fitted["MarginStartU"], fitted["MarginEndU"]) == (50.0, 50.0)
    assert fitted["CountU"] == 3
    box = shape_box(fitted, SIZE)
    assert box is not None and box.spread(0)
    assert box.size(1) <= box.extents[1]  # l'axe non réparti est ramené sur le chant


def test_serie_repartie_dont_la_boite_deborde_la_face_est_ramenee() -> None:
    """Série de 3 lumières de 100 entre marges de 50 sur un bout de 200 : elle sort de la face."""
    values = valeurs(
        Face="Z+",
        ShapeLength=100.0,
        SeriesKind="line",
        SeriesDirection="u",
        CountU=3,
        MarginStartU=50.0,
        MarginEndU=50.0,
    )
    fitted = fitted_on_face({**values, "Face": "X+"}, SIZE)
    box = shape_box(fitted, SIZE)
    assert box is not None
    assert box.edge(0, False) >= 0.0 and box.edge(0, True) <= box.extents[0]


def test_face_inchangee_ne_touche_a_rien_meme_si_la_forme_deborde() -> None:
    stubs = {name: MagicMock() for name in _STUBS}
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_shape", stubs) as module:
        outil = module.ShapeTool.__new__(module.ShapeTool)
        values = valeurs(Face="Y+", ShapeLength=100.0, ShapeWidth=72.0)
        outil.editor = ShapeEditor(values, SIZE, lambda _v: None)
        chargees: list[Any] = []
        assert outil.on_new_face(values, {**values}, chargees.append) is values
        assert not chargees
        # première écriture (rien d'appliqué avant) : pas d'ajustement non plus
        assert outil.on_new_face(values, None, chargees.append) is values
        assert not chargees


def test_changement_de_face_recharge_le_formulaire_une_seule_fois() -> None:
    stubs = {name: MagicMock() for name in _STUBS}
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_shape", stubs) as module:
        outil = module.ShapeTool.__new__(module.ShapeTool)
        avant = valeurs(Face="Z+", ShapeLength=100.0, ShapeWidth=72.0)
        apres = {**avant, "Face": "Y+"}
        outil.editor = ShapeEditor(avant, SIZE, lambda _v: None)
        chargees: list[Any] = []
        resultat = outil.on_new_face(apres, avant, chargees.append)
        assert chargees == [resultat] and resultat["ShapeWidth"] <= 18.0
        # une forme qui tient : pas de rechargement
        chargees.clear()
        petit = valeurs(Face="Z+", ShapeWidth=10.0)
        outil.on_new_face({**petit, "Face": "Y+"}, petit, chargees.append)
        assert not chargees


def test_fitted_on_face_valeurs_refusees_inchangees() -> None:
    values = valeurs(Face="nope")
    assert fitted_on_face(values, SIZE) == values
    values = valeurs(Family="groove")
    assert fitted_on_face(values, SIZE) == values
