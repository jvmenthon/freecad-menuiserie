# SPDX-License-Identifier: LGPL-2.1-or-later
"""Tronc de cône ``Cone`` des plans d'usinage (pointe de foret, fraisure) : validation, repère,
conversion en solide ``Part`` (FreeCAD simulé) et lecture par le plan de pièce."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from freecad.menuiserie.core._polyhedron import Cone, SlantedCylinder
from freecad.menuiserie.core.drawing import MachiningKind, machinings
from freecad.menuiserie.core.drawing._solid_points import widest_radius
from freecad.menuiserie.core.geometry import Axis, Cylinder, RigidTransform, Vec3
from tests.unit.aides_freecad import simulated_freecad

SIZE = (100.0, 80.0, 22.0)
COUNTERSINK = Cone(Vec3(50.0, 40.0, 22.0), Axis.Z_NEG, 5.0, 2.5, 2.5)


@pytest.fixture
def solids(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """``features.solids`` sur un FreeCAD simulé."""
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import solids as module

        yield module


def test_cone_valide_pointe_et_tronc() -> None:
    assert Cone(Vec3(0, 0, 0), Axis.X_POS, 4.0, 0.0, 2.4).widest_radius == 4.0
    assert Cone(Vec3(0, 0, 0), Axis.X_POS, 0.0, 3.0, 2.0).widest_radius == 3.0
    assert Cone(Vec3(0, 0, 0), Axis.X_POS, 4.0, 4.0, 2.0).top_radius == 4.0


@pytest.mark.parametrize(
    "values",
    [
        (-1.0, 2.0, 3.0),
        (2.0, -0.1, 3.0),
        (0.0, 0.0, 3.0),
        (2.0, 1.0, 0.0),
        (2.0, 1.0, -1.0),
        (float("nan"), 1.0, 1.0),
        (2.0, float("inf"), 1.0),
    ],
)
def test_cone_invalide(values: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError, match="cône"):
        Cone(Vec3(0, 0, 0), Axis.Z_NEG, *values)


def test_cone_a_base_non_finie_refuse() -> None:
    with pytest.raises(ValueError, match="cône"):
        Cone(Vec3(float("nan"), 0, 0), Axis.Z_NEG, 1.0, 1.0, 1.0)


def test_cone_change_de_repere() -> None:
    quarter_turn = RigidTransform(
        ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), Vec3(10.0, 0.0, 0.0)
    )
    moved = Cone(Vec3(1.0, 2.0, 3.0), Axis.X_POS, 4.0, 1.0, 5.0).moved(quarter_turn)
    assert moved == Cone(Vec3(8.0, 1.0, 3.0), Axis.Y_POS, 4.0, 1.0, 5.0)


def test_conversion_part_utilise_make_cone(solids: Any) -> None:
    solids.solid_shape(COUNTERSINK)
    solids.Part.makeCone.assert_called_once()
    radius_base, radius_top, height, base, direction = solids.Part.makeCone.call_args.args
    assert (radius_base, radius_top, height) == (5.0, 2.5, 2.5)
    assert solids.App.Vector.call_args_list[-2].args == (50.0, 40.0, 22.0)
    assert solids.App.Vector.call_args_list[-1].args == (0.0, 0.0, -1.0)
    assert base is not None and direction is not None


def test_plan_de_piece_traite_le_cone_comme_un_percage() -> None:
    (item,) = machinings([("Fraisure", COUNTERSINK, MachiningKind.HOLE)], SIZE)
    assert item.kind is MachiningKind.HOLE
    assert item.face == (2, 1)  # s'ouvre sur la face
    assert item.diameter == pytest.approx(10.0)  # par son grand diamètre
    assert item.depth == pytest.approx(2.5)
    assert item.entry == (50.0, 40.0)


def test_plan_de_piece_cone_hors_matiere_ignore() -> None:
    outside = Cone(Vec3(500.0, 40.0, 22.0), Axis.Z_NEG, 5.0, 2.5, 2.5)
    assert machinings([("Fraisure", outside, MachiningKind.HOLE)], SIZE) == []


def test_widest_radius_du_cylindre_et_du_cylindre_en_biais() -> None:
    assert widest_radius(Cylinder(Vec3(0, 0, 0), Axis.of(2, 1), 3.0, 5.0)) == 3.0
    assert widest_radius(SlantedCylinder(Vec3(0, 0, 0), Vec3(0, 0, 1), 2.0, 5.0)) == 2.0
