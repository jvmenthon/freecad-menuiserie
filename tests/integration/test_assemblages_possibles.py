# SPDX-License-Identifier: LGPL-2.1-or-later
"""``kind_problem`` (menu « Assembler… ») dans le document : types possibles ou grisés, sans rien
créer ni modifier."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.integration.types_assemblages import wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
availability = importlib.import_module("freecad.menuiserie.features.joints.availability")
MENU_KINDS = (
    JointKind.MORTISE_TENON,
    JointKind.TONGUE_GROOVE,
    JointKind.RABBET,
    JointKind.DOWELS,
    JointKind.HALF_LAP,
    JointKind.DOVETAIL,
    JointKind.MITER,
    JointKind.LOOSE_TENON,
    JointKind.BISCUIT,
    JointKind.GLUE,
)


def problems(document: Any, host: Any, guest: Any) -> dict[JointKind, str | None]:
    """Raisons par type, en vérifiant que le document n'a pas changé."""
    before = [(obj.Name, obj.State) for obj in document.Objects]
    undos = list(document.UndoNames)
    found = {kind: availability.kind_problem(kind, host, guest) for kind in MENU_KINDS}
    assert [(obj.Name, obj.State) for obj in document.Objects] == before
    assert list(document.UndoNames) == undos
    return found


def test_chant_contre_face_colle_mais_pas_d_onglet(document: Any) -> None:
    face = wood(document, "Face", (600, 100, 22), (0, 0, 0))
    edge = wood(document, "Chant", (600, 22, 60), (0, 40, 22))
    document.recompute()
    found = problems(document, face, edge)
    assert found[JointKind.GLUE] is None
    assert found[JointKind.MITER]
    assert problems(document, edge, face)[JointKind.GLUE] is None


def test_pieces_qui_ne_se_touchent_pas_tout_est_impossible(document: Any) -> None:
    first = wood(document, "A", (600, 100, 22), (0, 0, 0))
    second = wood(document, "B", (600, 100, 22), (0, 0, 200))
    document.recompute()
    found = problems(document, first, second)
    assert all(found.values()), found


def test_piece_disparue_message_general(document: Any) -> None:
    first = wood(document, "A", (600, 100, 22), (0, 0, 0))
    document.recompute()
    assert availability.kind_problem(JointKind.GLUE, first, None)
