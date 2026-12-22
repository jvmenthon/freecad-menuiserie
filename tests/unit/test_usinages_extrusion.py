# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour extrudé ``Extrusion`` comme solide des plans d'usinage (lot U-b) : changement de
repère, assemblage prolongé, conversion en solide ``Part`` (FreeCAD simulé) et plan de pièce."""

from __future__ import annotations

import math
from collections.abc import Iterator
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core.drawing import MachiningKind, machining_lines, machinings
from freecad.menuiserie.core.geometry import Axis, Box, PlacedBlock, RigidTransform, Vec3
from freecad.menuiserie.core.joints._base import JointPlan
from freecad.menuiserie.core.joints._bridge import Bridge
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    Cutout,
    CutoutFamily,
    Face,
    NotchParams,
    NotchSide,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeKind,
    ShapeParams,
    Spacing,
    cutout_solids,
)
from freecad.menuiserie.core.part_model import Dimensions
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.aides_usinages import PLATE, extrusions

SIZE = (PLATE.length, PLATE.width, PLATE.thickness)
QUARTER_TURN = RigidTransform(
    ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), Vec3(10.0, 0.0, 0.0)
)


def only_extrusion(description: Cutout) -> Extrusion:
    (solid,) = extrusions(cutout_solids(PLATE, description))
    return solid


@pytest.fixture
def solids(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """``features.solids`` sur un FreeCAD simulé."""
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import solids as module

        yield module


def test_extrusion_change_de_repere() -> None:
    solid = only_extrusion(Cutout(shape=ShapeKind.ROUND, params=ShapeParams(diameter=20.0)))
    moved = solid.moved(QUARTER_TURN)
    assert moved.section is solid.section
    assert moved.origin == Vec3(10.0 - 200.0, 300.0, 18.01)
    assert (moved.u_axis, moved.v_axis) == (Vec3(0.0, 1.0, 0.0), Vec3(-1.0, 0.0, 0.0))
    assert moved.direction == solid.direction
    assert moved.volume() == pytest.approx(solid.volume())


def test_assemblage_prolonge_ramene_la_decoupe_dans_le_repere_de_l_invitee() -> None:
    solid = only_extrusion(Cutout())
    shift = RigidTransform(RigidTransform.identity().rotation, Vec3(-40.0, 0.0, 0.0))
    guest = PlacedBlock(Dimensions(600.0, 400.0, 18.0), RigidTransform.identity())
    bridge = Bridge(guest, shift, Box(Vec3(600, 0, 0), Vec3(640, 400, 18)), 40.0)
    (carried,) = bridge.plan(JointPlan(guest_cuts=(solid,))).guest_cuts
    assert isinstance(carried, Extrusion)
    assert carried.origin.x == pytest.approx(solid.origin.x - 40.0)


def test_conversion_part_extrude_la_face_du_contour(solids: Any) -> None:
    solid = only_extrusion(Cutout(shape=ShapeKind.ROUND, params=ShapeParams(diameter=20.0)))
    shape = solids.Part.Face.return_value.extrude.return_value
    shape.isNull.return_value = False
    shape.Solids = [shape]
    shape.isValid.return_value = True
    assert solids.solid_shape(solid) is shape
    assert solids.Part.Arc.call_count == 2  # deux demi-cercles exacts, par trois points
    (vector,) = solids.Part.Face.return_value.extrude.call_args.args
    assert vector is solids.App.Vector.return_value
    assert solids.App.Vector.call_args.args == (0.0, 0.0, pytest.approx(-solid.length))


def test_conversion_d_un_solide_inconnu_refusee(solids: Any) -> None:
    with pytest.raises(TypeError):
        solids.solid_shape(object())


def test_conversion_d_une_boite_reste_make_box(solids: Any) -> None:
    solids.solid_shape(Box(Vec3(0, 0, 0), Vec3(1, 1, 1)))
    solids.Part.makeBox.assert_called_once()


def test_plan_de_piece_lit_la_lumiere_comme_un_enlevement() -> None:
    solid = only_extrusion(Cutout(shape=ShapeKind.ROUND, params=ShapeParams(diameter=60.0)))
    (item,) = machinings([("Lumière", solid, MachiningKind.CUT)], SIZE)
    assert item.kind is MachiningKind.CUT
    assert item.face == (2, 1)
    assert item.depth == pytest.approx(PLATE.thickness)  # écrêtée à la pièce
    assert item.size == pytest.approx((60.0, 60.0, PLATE.thickness))
    assert (item.low[0], item.low[1]) == pytest.approx((270.0, 170.0))


def test_plan_de_piece_lit_l_encoche_au_coin() -> None:
    solid = only_extrusion(
        Cutout(family=CutoutFamily.NOTCH, notch=NotchParams(50.0, 30.0, 0.0, NotchSide.END_END))
    )
    ((template, values),) = machining_lines(
        machinings([("Encoche", solid, MachiningKind.CUT)], SIZE)
    )
    assert "{size}" in template
    assert values["size"] == "50 \u00d7 30"
    assert values["positions"] == "x 550 y 370"


def test_plan_de_piece_regroupe_les_lumieres_d_une_serie() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(3, 100.0))
    description = Cutout(
        shape=ShapeKind.ROUND,
        params=ShapeParams(diameter=20.0),
        u=Anchored(Anchor.START, 100.0),
        series=series,
    )
    items = machinings(
        [("Lumières", solid, MachiningKind.CUT) for solid in cutout_solids(PLATE, description)],
        SIZE,
    )
    ((_, values),) = machining_lines(items)
    assert values["count"] == "3"
    assert math.isclose(float(values["depth"]), PLATE.thickness)


def test_axes_de_l_extrusion_d_une_face_de_bout() -> None:
    solid = only_extrusion(Cutout(face=Face.X_POS))
    assert solid.direction == Axis.X_NEG.unit()
    assert (solid.u_axis, solid.v_axis) == (Vec3(0.0, 1.0, 0.0), Vec3(0.0, 0.0, 1.0))
