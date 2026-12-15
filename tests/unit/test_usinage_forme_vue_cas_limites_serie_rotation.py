# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites de la série glissée et de la rotation à la souris (revue testeur, PR 300) :
grille, série tournée, marges d'un seul côté, pas fixe, forme ancrée par la fin qui tourne,
triangle, oblong, face étroite."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import DimKey, Mode, PartSize, ShapeEditor, default_values
from freecad.menuiserie.core.machining._shape_box import shape_box
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(600.0, 400.0, 18.0)


def lumiere(**values: Any) -> dict[str, Any]:
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def serie_u(**values: Any) -> dict[str, Any]:
    base = {"StepU": 0.0, "MarginStartU": 0.0, "MarginEndU": 0.0}
    return lumiere(SeriesKind="line", SeriesDirection="u", CountU=3, **{**base, **values})


def editeur(
    values: dict[str, Any], size: PartSize = SIZE
) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values, size, written.append), written


def centre_de(values: dict[str, Any]) -> tuple[float, float]:
    box = shape_box(values, SIZE)
    assert box is not None
    return box.centre


def test_grille_repartie_se_deplace_sur_les_deux_axes() -> None:
    grille = lumiere(
        SeriesKind="grid", CountU=3, CountV=2, StepU=0.0, StepV=0.0,
        MarginStartU=0.0, MarginEndU=0.0, MarginStartV=0.0, MarginEndV=0.0,
    )  # fmt: skip
    box = shape_box(grille, SIZE)
    assert box is not None and box.spread(0) and box.spread(1)
    edit, written = editeur(grille)
    vue = Dessus()
    assert edit.press(vue, box.centre)
    edit.move(vue, (box.centre[0] + 20, box.centre[1] + 20))
    last = written[-1]
    assert (last["MarginStartU"], last["MarginEndU"]) == (145.0, 105.0)
    assert (last["MarginStartV"], last["MarginEndV"]) == (145.0, 105.0)


def test_serie_tournee_garde_son_ecart_et_sa_tige() -> None:
    edit, written = editeur(serie_u(ShapeRotation=30.0))
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None and layout.stem is not None
    assert edit.press(vue, layout.stem[1])
    edit.move(vue, (layout.centre[0] + 200.0, layout.centre[1]))  # vers 0 degré
    assert written[-1]["ShapeRotation"] == -90.0


def test_serie_tournee_se_deplace_sans_changer_d_ecart() -> None:
    values = serie_u(MarginStartU=150.0, MarginEndU=100.0, ShapeRotation=45.0)
    before = shape_box(values, SIZE)
    assert before is not None
    edit, written = editeur(values)
    vue = Dessus()
    edit.press(vue, before.centre)
    edit.move(vue, (before.centre[0] + 10.0, before.centre[1]))
    after = shape_box(written[-1], SIZE)
    assert after is not None and after.span == pytest.approx(before.span)
    assert after.rotation == 45.0


def test_marge_d_un_seul_cote_devient_explicite_aux_deux() -> None:
    edit, written = editeur(serie_u(MarginStartU=100.0, MarginEndU=0.0))
    vue = Dessus()
    edit.press(vue, (100.0, 250.0))
    edit.move(vue, (130.0, 250.0))
    last = written[-1]
    assert last["MarginStartU"] == 130.0 and last["MarginEndU"] > 0.0
    box = shape_box(last, SIZE)
    assert box is not None and box.centre[0] == 130.0


def test_marges_qui_se_croisent_ne_cassent_pas_le_glisser() -> None:
    values = serie_u(MarginStartU=500.0, MarginEndU=500.0)
    edit, written = editeur(values)
    box = edit.box()
    assert box is not None and box.spread(0) and box.span[0] < 0  # se placer par les marges
    vue = Dessus()
    assert edit.press(vue, box.centre)
    assert edit.move(vue, (box.centre[0] + 5.0, box.centre[1]))
    assert edit.release()
    assert written and written[-1]["UOffset"] == values["UOffset"]  # la cote ancrée ne sert pas


@pytest.mark.parametrize("reference", ["center", "end"])
def test_pas_fixe_avec_reference_centre_ou_fin(reference: str) -> None:
    values = serie_u(StepU=100.0, UReference=reference, UOffset=0.0)
    edit, written = editeur(values)
    box = edit.box()
    assert box is not None and not box.spread(0)
    vue = Dessus()
    edit.press(vue, box.centre)
    edit.move(vue, (box.centre[0] - 30.0, box.centre[1]))
    last = written[-1]
    assert last["UReference"] == reference and last["MarginStartU"] == 0.0
    assert centre_de(last)[0] == pytest.approx(box.centre[0] - 30.0)


@pytest.mark.parametrize("reference", ["start", "center", "end"])
def test_rotation_ne_deplace_pas_le_point_de_pose(reference: str) -> None:
    values = lumiere(UReference=reference, UOffset=40.0, VReference=reference, VOffset=40.0)
    before = centre_de(values)
    edit, written = editeur(values)
    assert edit.type_value(DimKey.ANGLE, 45.0)
    assert centre_de(written[-1]) == pytest.approx(before)


@pytest.mark.parametrize("shape", ["triangle", "oblong"])
def test_triangle_et_oblong_tournent_et_gardent_leur_tige(shape: str) -> None:
    edit, written = editeur(lumiere(ShapeKind=shape))
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None and layout.stem is not None
    assert edit.press(vue, layout.stem[1])
    edit.move(vue, (layout.centre[0] - 200.0, layout.centre[1]))
    assert written[-1]["ShapeRotation"] == 90.0
    turned = edit.layout(vue)
    assert turned is not None and turned.stem is not None and not turned.sides
    assert not edit.type_value(DimKey.SIZE_U, 50.0)  # taille non modifiable une fois tournée


@pytest.mark.parametrize("tape", [360.0, -360.0, 0.0, 180.0, -180.0])
def test_angle_aux_bornes(tape: float) -> None:
    edit, written = editeur(lumiere())
    assert edit.type_value(DimKey.ANGLE, tape)
    assert -180.0 < written[-1]["ShapeRotation"] <= 180.0


@pytest.mark.parametrize("tape", [360.001, -360.001, float("nan"), float("inf")])
def test_angle_hors_bornes_refuse_avec_message(tape: float) -> None:
    edit, written = editeur(lumiere())
    annonces: list[str] = []
    edit.changed = lambda: annonces.append(edit.message)
    assert not edit.type_value(DimKey.ANGLE, tape)
    assert not written and edit.message and annonces == [edit.message]


def test_chant_etroit_aimantation_bornee_au_dixieme() -> None:
    values = lumiere(Face="Y+", VOffset=9.0, ShapeKind="round", ShapeDiameter=6.0)
    edit, written = editeur(values)
    box = edit.box()
    assert box is not None and box.extents == (600.0, 18.0)
    vue = Dessus()
    edit.press(vue, box.centre)
    edit.move(vue, (box.centre[0], 11.0))  # à 2 mm du milieu : au-delà de 18 / 10, pas aimanté
    assert written[-1]["VOffset"] == 11.0
    edit.move(vue, (box.centre[0], 9.5))  # à 0,5 mm du milieu : aimanté
    assert written[-1]["VOffset"] == 9.0
