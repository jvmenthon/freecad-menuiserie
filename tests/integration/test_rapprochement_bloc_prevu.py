# SPDX-License-Identifier: LGPL-2.1-or-later
"""Le bloc prévu par ``closing_reshape`` (menu « Assembler… ») est celui que ``close_gap``
obtient dans le document (ADR 0039)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
base = importlib.import_module("freecad.menuiserie.features.joints.base")
near_gap = importlib.import_module("freecad.menuiserie.features.near_gap")

GAP = 8.0
THICKNESS = 22.0


def stack(doc: Any) -> tuple[Any, Any]:
    """Deux planches superposées, écartées de ``GAP``."""
    lower = api.make_wood_part(400, 60, THICKNESS, "chene", mark="A", doc=doc)
    upper = api.make_wood_part(400, 60, THICKNESS, "chene", mark="B", doc=doc)
    upper.Placement = App.Placement(App.Vector(0, 0, THICKNESS + GAP), App.Rotation())
    return lower, upper


def frame(doc: Any) -> tuple[Any, Any]:
    """Montant, et traverse tournée de 90° dont un bout est à ``GAP`` de son chant."""
    stile = api.make_wood_part(600, 60, THICKNESS, "chene", mark="M", doc=doc)
    rail = api.make_wood_part(280, 60, THICKNESS, "chene", mark="T", doc=doc)
    rotation = App.Rotation(App.Vector(0, 0, 1), 90)
    rail.Placement = App.Placement(App.Vector(60, 60 + GAP, 0), rotation)
    return stile, rail


def flat(block: Any) -> list[float]:
    """Cotes, rotation et position d'un bloc, à plat (comparaison approchée)."""
    size, placement = block.dimensions, block.placement
    return [
        size.length,
        size.width,
        size.thickness,
        *(value for row in placement.rotation for value in row),
        *(placement.translation.component(axis) for axis in range(3)),
    ]


@pytest.mark.parametrize(
    ("build", "how", "swapped", "expected"),
    [
        (stack, "move", False, (None, False)),
        (stack, "grow", True, (2, False)),
        (stack, "grow", False, (2, True)),
        (frame, "move", False, (None, False)),
        (frame, "grow", False, (0, True)),
    ],
    ids=["move", "grow", "face_basse", "piece_tournee_move", "piece_tournee_grow"],
)
def test_bloc_prevu_egal_au_bloc_rapproche(
    document: Any, build: Any, how: str, swapped: bool, expected: tuple[int | None, bool]
) -> None:
    host, guest = build(document)
    document.recompute()
    if swapped:  # la planche du bas devient l'invitée : elle grandit par sa face haute
        host, guest = guest, host
    reshape = near_gap.closing_reshape(host, guest, how)
    assert reshape.piece.Name == guest.Name
    assert (reshape.axis, reshape.lowered) == expected
    before = base.placed_blank(reshape.piece)
    api.close_gap(host, guest, how)
    after = base.placed_blank(reshape.piece)
    assert flat(reshape.applied(before)) == pytest.approx(flat(after), abs=1e-6)
    assert flat(before) != pytest.approx(flat(after), abs=1e-6)
