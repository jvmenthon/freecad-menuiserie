# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes de longueur et de largeur d'une forme tournée (retour de jv du 2026-12-18, issue #317) :
elles se voient le long des côtés tournés de la forme, se tapent et ne laissent aucune poignée."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
    fitted_on_face,
)
from freecad.menuiserie.core.machining._shape_box import shape_box
from freecad.menuiserie.core.machining.relative import read_relative, relative_plan
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(600.0, 400.0, 18.0)


def lumiere(**values: Any) -> dict[str, Any]:
    """Lumière 100 x 50 posée par son centre à (220, 250) depuis le début."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any]) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values, SIZE, written.append), written


class Ecran(Dessus):
    """Vue de dessus à 1 pixel par mm (``Dessus``) : l'écart des cotes de taille vaut 30 mm."""


def test_a_quatre_vingt_dix_degres_les_lignes_sont_verticales_et_horizontales() -> None:
    edit, _written = editeur(lumiere(ShapeRotation=90.0))
    layout = edit.layout()  # sans écran : lignes collées aux côtés
    assert layout is not None
    dims = dict(layout.dims)
    length, width = dims[DimKey.SIZE_U], dims[DimKey.SIZE_V]
    assert length.start[0] == pytest.approx(195.0) and length.end[0] == pytest.approx(195.0)
    assert {round(length.start[1]), round(length.end[1])} == {200, 300}  # 100 de long, vertical
    assert width.start[1] == pytest.approx(300.0)
    assert math.dist(width.start, width.end) == pytest.approx(50.0)
    assert width.start[1] == pytest.approx(width.end[1])  # la largeur devient horizontale


@pytest.mark.parametrize("angle", [30.0, -45.0, 90.0, 135.0, 180.0])
def test_les_lignes_sont_paralleles_aux_cotes_tournes_et_ecartees(angle: float) -> None:
    edit, _written = editeur(lumiere(ShapeRotation=angle))
    layout = edit.layout(Ecran())
    assert layout is not None
    dims = dict(layout.dims)
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    for key, size, direction, away in (
        (DimKey.SIZE_U, 100.0, (cos, sin), (-sin, cos)),
        (DimKey.SIZE_V, 50.0, (-sin, cos), (cos, sin)),
    ):
        start, end = dims[key].start, dims[key].end
        assert math.dist(start, end) == pytest.approx(size)
        delta = ((end[0] - start[0]) / size, (end[1] - start[1]) / size)
        assert abs(delta[0] * direction[1] - delta[1] * direction[0]) < 1e-9  # parallèles
        middle = dims[key].middle
        outward = (middle[0] - 220.0) * away[0] + (middle[1] - 250.0) * away[1]
        assert outward > 30.0  # au-delà du côté (demi-côté + écart de 30 mm)


def test_les_valeurs_sont_celles_de_la_longueur_et_de_la_largeur() -> None:
    edit, _written = editeur(lumiere(ShapeRotation=30.0, ShapeLength=120.0, ShapeWidth=40.0))
    assert (edit.value(DimKey.SIZE_U), edit.value(DimKey.SIZE_V)) == (120.0, 40.0)
    layout = edit.layout(Ecran())
    assert layout is not None
    assert dict(layout.dims)[DimKey.SIZE_U].text == "120"


def test_la_boite_dessinee_reste_celle_de_la_forme_tournee() -> None:
    box = shape_box(lumiere(ShapeRotation=90.0), SIZE)
    assert box is not None and box.turned and box.size(0) == pytest.approx(50.0)
    assert box.own(0) == 100.0 and box.own(1) == 50.0
    straight = shape_box(lumiere(), SIZE)
    assert straight is not None and not straight.turned and straight.plain is None


def test_une_forme_tournee_n_a_aucune_poignee_de_cote() -> None:
    edit, _written = editeur(lumiere(ShapeRotation=30.0))
    layout = edit.layout(Ecran())
    assert layout is not None and layout.sides == () and layout.stem is not None


@pytest.mark.parametrize(
    ("key", "prop", "other"),
    [
        (DimKey.SIZE_U, "ShapeLength", "ShapeWidth"),
        (DimKey.SIZE_V, "ShapeWidth", "ShapeLength"),
    ],
)
def test_taper_la_longueur_ou_la_largeur_d_une_forme_tournee(
    key: DimKey, prop: str, other: str
) -> None:
    start = lumiere(ShapeRotation=30.0)
    edit, written = editeur(start)
    assert edit.type_value(key, 80.0)
    new = written[-1]
    assert new[prop] == 80.0 and new[other] == start[other]
    assert (new["UOffset"], new["VOffset"], new["ShapeRotation"]) == (220.0, 250.0, 30.0)
    assert prop in new["FixedDimensions"]


def test_cliquer_la_cote_d_une_forme_tournee_ouvre_sa_saisie() -> None:
    edit, _written = editeur(lumiere(ShapeRotation=30.0))
    asked: list[tuple[DimKey, float]] = []
    edit.edit = lambda key, value: asked.append((key, value))
    vue = Ecran()
    layout = edit.layout(vue)
    assert layout is not None
    assert edit.press(vue, dict(layout.dims)[DimKey.SIZE_U].label)
    assert asked == [(DimKey.SIZE_U, 100.0)]


def test_une_part_se_tape_sur_la_longueur_d_une_forme_tournee() -> None:
    part = read_relative("1/3")
    assert part is not None
    plan = relative_plan(lumiere(ShapeRotation=30.0), SIZE, "ShapeLength", part)
    assert plan.values["ShapeLength"] == 200.0 and plan.values["ShapeRotation"] == 30.0


def test_une_forme_tournee_trop_grande_pour_sa_face_garde_ses_proportions() -> None:
    values = lumiere(ShapeRotation=30.0, ShapeLength=700.0, ShapeWidth=350.0)
    fitted = fitted_on_face(values, SIZE)
    assert fitted["ShapeLength"] / fitted["ShapeWidth"] == pytest.approx(2.0)
    box = shape_box(fitted, SIZE)
    assert box is not None and box.size(0) <= 600.0 and box.size(1) <= 400.0
