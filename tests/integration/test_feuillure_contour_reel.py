# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feuillure d'une écharpe convertie (pièce en bois non rectangulaire) dans une joue : la joue
perd la trace réelle de l'écharpe, pas sa boîte d'encombrement (ADR 0077, recette de jv du
2026-12-02)."""

from __future__ import annotations

from typing import Any

import pytest

from tests.integration.cadre import stale_or_invalid
from tests.integration.pieces_galbees import machined_volume, shaped, wood_at
from tests.integration.test_piece_en_bois import imported

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = pytest.importorskip("freecad.menuiserie.api")

THICKNESS = 18.0
DEPTH = 6.0  # l'écharpe s'enfonce de 6 mm dans la joue


def brace(doc: Any, points: list[tuple[float, float]], z: float) -> Any:
    """Écharpe : prisme de ``THICKNESS`` mm sur le contour ``points`` (plan XY), posé à ``z``."""
    wire = Part.makePolygon([App.Vector(x, y, z) for x, y in [*points, points[0]]])
    return imported(doc, Part.Face(wire).extrude(App.Vector(0, 0, THICKNESS)), name="Echarpe")


def side_with_brace(document: Any, points: list[tuple[float, float]]) -> tuple[Any, Any, float]:
    """Joue 800 x 600 x 22 et écharpe convertie qui la chevauche de ``DEPTH`` mm ; renvoie la
    joue, la pièce en bois et l'aire réelle de l'écharpe."""
    side = wood_at(document, (800.0, 600.0, 22.0), App.Placement(), "J")
    source = brace(document, points, 22.0 - DEPTH)
    area = Part.Face(Part.makePolygon([App.Vector(x, y, 0) for x, y in [*points, points[0]]]))
    return side, shaped(source, "E"), float(area.Area)


@pytest.mark.parametrize(
    "points",
    [
        # bande d'équerre dans sa boîte : bouts droits, côtés en diagonale (repère de la boîte)
        [
            (100.0, 100.0),
            (140.0, 100.0),
            (500.0, 360.0),
            (500.0, 400.0),
            (460.0, 400.0),
            (100.0, 140.0),
        ],
        # écharpe en biais : bouts coupés d'équerre aux traverses, repère calé sur la diagonale
        [(100.0, 100.0), (160.0, 100.0), (560.0, 500.0), (500.0, 500.0)],
    ],
)
def test_feuillure_suit_la_trace_de_l_echarpe(document: Any, points: list[Any]) -> None:
    side, piece, area = side_with_brace(document, points)
    joint = api.make_rabbet(side, piece)
    assert joint.isValid()
    removed = side.Shape.Volume - machined_volume(side)
    assert removed == pytest.approx(area * DEPTH, rel=0.02)
    assert stale_or_invalid(document) == []
