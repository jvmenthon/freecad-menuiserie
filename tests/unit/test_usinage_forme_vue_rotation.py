# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rotation de la forme à la souris (retour de jv du 2026-12-10 : « ajoute la gestion de la
rotation avec la souris », maquette E : poignée ronde au bout d'une tige)."""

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
    with_shape,
)
from freecad.menuiserie.core.machining._shape_rotation import (
    angle_text,
    dragged_angle,
    grab_offset,
    normalized,
)
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(600.0, 400.0, 18.0)
CENTRE = (220.0, 250.0)


def lumiere(**values: Any) -> dict[str, Any]:
    """Lumière rectangulaire 100 x 50 posée par son centre à (220, 250)."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values or lumiere(), SIZE, written.append), written


def vers(angle: float, distance: float = 80.0) -> tuple[float, float]:
    """Point à ``distance`` du centre, dans la direction de la tige d'une forme tournée de
    ``angle`` degrés."""
    radians = math.radians(90.0 + angle)
    return CENTRE[0] + distance * math.cos(radians), CENTRE[1] + distance * math.sin(radians)


def test_tige_au_dessus_de_la_forme() -> None:
    edit, _written = editeur()
    layout = edit.layout(Dessus())
    assert layout is not None and layout.stem is not None
    foot, tip = layout.stem
    assert foot == pytest.approx((220.0, 300.0)) and tip == pytest.approx((220.0, 336.0))
    angle = dict(layout.dims)[DimKey.ANGLE]
    assert angle.text == "0°" and angle.middle[1] > tip[1]


def test_tirer_la_poignee_tourne_tous_les_15_degres() -> None:
    edit, written = editeur()
    vue = Dessus()
    assert edit.press(vue, (220.0, 336.0)) and edit.dragging
    assert edit.move(vue, vers(20.0))
    assert written[-1]["ShapeRotation"] == 15.0
    edit.move(vue, vers(-50.0))
    assert written[-1]["ShapeRotation"] == -45.0
    assert edit.release()


def test_maj_tourne_au_degre() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (220.0, 336.0))
    edit.move(vue, vers(20.4), fine=True)
    assert written[-1]["ShapeRotation"] == 20.0


def test_forme_tournee_garde_sa_tige_et_tourne_encore() -> None:
    edit, written = editeur(lumiere(ShapeRotation=30.0))
    vue = Dessus()
    layout = edit.layout(vue)
    assert layout is not None and layout.stem is not None and not layout.sides
    assert layout.stem[1] == pytest.approx(vers(30.0, 86.0))
    assert edit.press(vue, layout.stem[1])
    edit.move(vue, vers(60.0))
    assert written[-1]["ShapeRotation"] == 60.0


def test_echap_rend_l_angle() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (220.0, 336.0))
    edit.move(vue, vers(45.0))
    assert edit.escape()
    assert written[-1]["ShapeRotation"] == 0.0


@pytest.mark.parametrize(("tape", "attendu"), [(30.0, 30.0), (-45.0, -45.0), (270.0, -90.0)])
def test_angle_tape(tape: float, attendu: float) -> None:
    edit, written = editeur()
    assert edit.type_value(DimKey.ANGLE, tape)
    assert written[-1]["ShapeRotation"] == attendu
    assert edit.value(DimKey.ANGLE) == attendu


def test_rond_et_trou_sans_rotation() -> None:
    rond = lumiere(ShapeKind="round", ShapeDiameter=40.0)
    edit, _written = editeur(rond)
    layout = edit.layout()
    assert layout is not None and layout.stem is None
    assert DimKey.ANGLE not in dict(layout.dims)
    assert not edit.type_value(DimKey.ANGLE, 30.0)
    assert not editeur()[0].type_value(DimKey.ANGLE, 361.0)  # bornes du champ Rotation
    trou = default_values(Mode.DRILL)
    trou.update(UOffset=100.0, VOffset=100.0)
    layout = ShapeEditor(trou, SIZE, lambda _v: None).layout()
    assert layout is not None and layout.stem is None


def test_angles_de_base() -> None:
    assert normalized(190.0) == -170.0 and normalized(-180.0) == 180.0 and normalized(360.0) == 0
    assert dragged_angle(CENTRE, CENTRE, 0.0, False) is None
    assert grab_offset(CENTRE, vers(10.0), 0.0) == pytest.approx(-10.0)
    assert dragged_angle(CENTRE, vers(10.0), -10.0, False) == 0.0
    assert (angle_text(15.0), angle_text(7.54), angle_text(-0.01)) == ("15°", "7.5°", "0°")


@pytest.mark.parametrize("forme", ["polygon", "arc", "sector"])
def test_forme_d_un_ancien_document_se_tourne_encore(forme: str) -> None:
    """Formes retirées des vignettes (jv, 2026-12-10) : un ancien document les garde."""
    edit, written = editeur(with_shape(lumiere(), forme))
    layout = edit.layout()
    assert layout is not None and layout.stem is not None and not layout.diameter
    assert edit.type_value(DimKey.ANGLE, 30.0)
    assert written[-1]["ShapeKind"] == forme and written[-1]["ShapeRotation"] == 30.0
