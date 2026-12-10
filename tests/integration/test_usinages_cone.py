# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conversion du tronc de cône des plans d'usinage en solide ``Part`` (lot U-a, FreeCAD réel).

Une fraisure et une pointe de foret retirées d'une pièce doivent donner un solide valide dont le
volume est celui de la boîte moins celui des troncs de cône qui entrent dans la matière.
"""

from __future__ import annotations

import math

import pytest

pytestmark = pytest.mark.integration

Part = pytest.importorskip("Part")
solids = pytest.importorskip("freecad.menuiserie.features.solids")
polyhedron = pytest.importorskip("freecad.menuiserie.core._polyhedron")
geometry = pytest.importorskip("freecad.menuiserie.core.geometry")


def frustum_volume(base: float, top: float, height: float) -> float:
    return math.pi * height * (base * base + base * top + top * top) / 3


def test_cone_donne_un_solide_valide_de_bon_volume() -> None:
    cone = polyhedron.Cone(geometry.Vec3(50.0, 40.0, 22.0), geometry.Axis.Z_NEG, 5.0, 2.5, 2.5)
    shape = solids.solid_shape(cone)
    assert shape.isValid()
    assert shape.Volume == pytest.approx(frustum_volume(5.0, 2.5, 2.5), rel=1e-6)
    box = shape.BoundBox
    assert (box.ZMin, box.ZMax) == (pytest.approx(19.5), pytest.approx(22.0))  # axe -Z


def test_pointe_de_foret_retiree_d_une_planche() -> None:
    tip = polyhedron.Cone(geometry.Vec3(50.0, 40.0, 10.0), geometry.Axis.Z_NEG, 4.0, 0.0, 2.4)
    board = Part.makeBox(100.0, 80.0, 22.0)
    cut = board.cut(solids.solid_shape(tip))
    assert cut.isValid()
    assert cut.Volume == pytest.approx(board.Volume - frustum_volume(4.0, 0.0, 2.4), rel=1e-6)
