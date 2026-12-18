# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Structure » : perçage et découpe sous leur pièce (demande de jv du 2026-12-18)."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
structure_source = importlib.import_module("freecad.menuiserie.features.structure_source")
tree_module = importlib.import_module("freecad.menuiserie.core.structure.tree")
icons = importlib.import_module("freecad.menuiserie.core.structure.icons")

NodeKind = tree_module.NodeKind


def test_percage_et_decoupe_sous_la_piece_usinee(document: Any, board: Callable[..., Any]) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    cutout = api.make_cutout(blank)
    document.recompute()
    roots = structure_source.structure_of(document)
    nodes = [node for root in roots for node in root.walk()]
    piece = next(node for node in nodes if node.kind is NodeKind.PIECE)
    assert [child.key for child in piece.children] == [drilling.Name, cutout.Name]
    assert [child.kind for child in piece.children] == [NodeKind.MACHINING] * 2
    assert piece.children[0].subtype == icons.DRILL_SUBTYPE
    assert piece.children[1].subtype == ""
    assert not any(node.kind is NodeKind.LEFTOVERS for node in roots)
    assert [node.key for node in nodes].count(drilling.Name) == 1
