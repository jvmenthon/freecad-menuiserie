# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse dans un vrai document, suite (lot U-f, ADR 0083) : texte du plan et
résumé du débit, annulation, réouverture et migration de l'usinage de la version 3 à la
version 4."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.test_usinages_esquisse import (
    BOARD_VOLUME,
    THICKNESS,
    machined_of,
    not_broken,
    rectangle_sketch,
    removed,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]


# --- plan, débit, annulation, persistance ---------------------------------------------------------


def test_plan_et_debit(document: Any, board: Any) -> None:
    from freecad.menuiserie.core.machining import ToolingKind, machining_text
    from freecad.menuiserie.features.cutlist_parts import machining_counts_of
    from freecad.menuiserie.features.part_machining import description_of_machining

    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = api.make_sketch_cut(blank, sketch, depth=6.0)
    assert machining_text(description_of_machining(cut)) == (
        "découpe d'après esquisse Rosace, prof. 6 (Parement)"
    )
    [count] = machining_counts_of(blank)
    assert (count.kind, count.count) == (ToolingKind.SKETCH, 1)


def test_annuler_la_decoupe(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    api.make_sketch_cut(blank, sketch)
    document.undo()
    document.recompute()
    assert machined_of(blank) is None
    document.redo()
    document.recompute()
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = api.make_sketch_cut(blank, sketch, depth=8.0)
    volume = machined_of(blank).Shape.Volume
    names = (blank.Name, sketch.Name, cut.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[2])
    assert restored.Version == 5 and restored.Family == "sketch"
    assert restored.Sketch == doc.getObject(names[1]) and restored.Depth.Value == 8.0
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    api.set_sketch_datum(restored, "largeur", 200.0)  # elle suit encore l'esquisse
    assert BOARD_VOLUME - machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(
        200.0 * 60.0 * 8.0, rel=1e-6
    )
    assert not_broken(doc)


def test_usinage_de_version_3_migre_sans_perte(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 40.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    volume = machined_of(blank).Shape.Volume
    drilling.removeProperty("Sketch")
    drilling.Version = 3
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == 5
    assert "Sketch" in restored.PropertiesList and restored.Sketch is None
    assert "sketch" in restored.getEnumerationsOfProperty("Family")
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not_broken(doc)
    sketch = rectangle_sketch(doc, 300.0, 50.0, 100.0, 50.0)
    api.make_sketch_cut(doc.getObject(names[0]), sketch)  # une découpe se pose après migration
    assert machined_of(doc.getObject(names[0])).Shape.Volume < volume
