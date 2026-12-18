# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites des pointes de cote pleines (revue testeur de la PR #300) : échelle absurde, cote
plus courte que sa pointe, cote d'angle, cote de référence, nombre de faces, forme ronde."""

from __future__ import annotations

import math
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import DimKey, Mode, PartSize, ShapeEditor, default_values
from tests.unit.aides_freecad import imported_with_stubs
from tests.unit.aides_vue_forme import Dessus

_NAMES = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


@pytest.fixture(name="shapes", scope="module")
def shapes_fixture() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in _NAMES}
    with imported_with_stubs("freecad.menuiserie.gui.shape_handles", stubs) as module:
        yield module


def face(scale: float = 1.0, mm_per_px: float = 1.0) -> Any:
    return SimpleNamespace(
        axes=(0, 1),
        to_global=lambda at: at,
        scale=lambda: scale,
        mm=lambda pixels: pixels * mm_per_px,
    )


def layout_with(**values: Any) -> Any:
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=100.0, VReference="center", VOffset=0.0)
    base.update(ShapeLength=50.0, ShapeWidth=20.0)
    base.update(values)
    layout = ShapeEditor(base, PartSize(800.0, 200.0, 18.0), lambda _v: None).layout(Dessus())
    assert layout is not None
    return layout


@pytest.mark.parametrize("scale", [0.0, float("nan"), float("inf")])
def test_echelle_nulle_ou_non_finie_ne_donne_aucune_pointe(shapes: Any, scale: float) -> None:
    layout = layout_with()
    assert shapes._dimension_heads(layout, face(scale)) == ()  # pylint: disable=protected-access
    assert shapes.shape_drawing(layout, face(scale)).solids == ()


def test_pointes_proportionnelles_a_l_echelle(shapes: Any) -> None:
    layout = layout_with()
    sizes = []
    for scale in (1.0, 2.0):
        solids = shapes._dimension_heads(layout, face(scale))  # pylint: disable=protected-access
        left, tip, _right = solids[0].faces[0]
        sizes.append(math.dist(left, tip))
    assert sizes[1] == pytest.approx(2 * sizes[0])


def test_pointe_triangulaire_non_degeneree(shapes: Any) -> None:
    for solid in shapes._dimension_heads(layout_with(), face()):  # pylint: disable=protected-access
        for left, tip, right in solid.faces:
            area = abs(
                (left[0] - tip[0]) * (right[1] - tip[1]) - (left[1] - tip[1]) * (right[0] - tip[0])
            )
            assert area > 0


def test_pointe_dans_le_plan_de_la_cote_et_sur_ses_bouts(shapes: Any) -> None:
    layout = layout_with()
    ends = {p for _key, dim in layout.dims for p in (dim.start, dim.end)}
    tips = {f[1] for s in shapes._dimension_heads(layout, face()) for f in s.faces}  # pylint: disable=protected-access
    assert tips <= ends and tips


def test_cote_d_angle_seule_ne_donne_pas_de_pointe(shapes: Any) -> None:
    layout = layout_with(Angle=45.0)
    solids = shapes._dimension_heads(layout, face())  # pylint: disable=protected-access
    angle = dict(layout.dims)[DimKey.ANGLE]
    tips = {f[1] for s in solids for f in s.faces}
    assert angle.start not in tips or angle.start in {
        p for k, d in layout.dims if k is not DimKey.ANGLE for p in (d.start, d.end)
    }


def test_nombre_de_faces_stable_apres_rotation_de_la_forme(shapes: Any) -> None:
    flat = shapes._dimension_heads(layout_with(), face())  # pylint: disable=protected-access
    turned = shapes._dimension_heads(layout_with(Angle=30.0), face())  # pylint: disable=protected-access
    assert sum(len(s.faces) for s in turned) >= sum(len(s.faces) for s in flat) - 2


def test_cote_de_reference_a_ses_pointes_comme_les_autres(shapes: Any) -> None:
    layout = layout_with()
    assert layout.references
    count = sum(len(s.faces) for s in shapes._dimension_heads(layout, face()))  # pylint: disable=protected-access
    assert count == 2 * len([k for k, _d in layout.dims if k is not DimKey.ANGLE])


def test_forme_ronde_a_des_pointes(shapes: Any) -> None:
    layout = layout_with(ShapeKind="round", ShapeLength=40.0)
    assert layout.diameter
    assert shapes._dimension_heads(layout, face())  # pylint: disable=protected-access


def test_cote_plus_courte_que_la_pointe_reste_finie(shapes: Any) -> None:
    layout = layout_with(ShapeLength=1.0, ShapeWidth=1.0)
    for solid in shapes._dimension_heads(layout, face(3.0)):  # pylint: disable=protected-access
        assert all(math.isfinite(c) for f in solid.faces for p in f for c in p)


def test_vue_tres_dezoomee_pointe_finie(shapes: Any) -> None:
    solids = shapes._dimension_heads(layout_with(), face(1.0, 1e9))  # pylint: disable=protected-access
    assert all(math.isfinite(c) for s in solids for f in s.faces for p in f for c in p)


def test_lignes_sans_pointes(shapes: Any) -> None:
    layout = layout_with()
    key, dim = layout.dims[0]
    lines = shapes._dimension_lines(key, dim, layout, face(), 1.0)  # pylint: disable=protected-access
    assert all(len(line) == 2 for line in lines)
