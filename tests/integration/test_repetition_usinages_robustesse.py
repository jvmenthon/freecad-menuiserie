# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages recopiés par une répétition (ADR 0090) : répétitions imbriquées, références perdues,
liens changés dans l'éditeur, copie supprimée, annulation d'une dissociation, contour déjà posé,
nombre limité et documents abîmés (revue de la PR #323)."""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from tests.integration.cadre import placement
from tests.integration.test_repetition_usinages import (
    board,
    broken,
    cut_centre,
    hole,
    removed,
    row,
    same_cut,
    sketch_on,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = importlib.import_module("Part")
api = importlib.import_module("freecad.menuiserie.api")
deferred = importlib.import_module("freecad.menuiserie.core.deferred")
link = importlib.import_module("freecad.menuiserie.features.repeat_machining_link")
machinings = importlib.import_module("freecad.menuiserie.features.repeat_machinings")
part_machining = importlib.import_module("freecad.menuiserie.features.part_machining")
pending = importlib.import_module("freecad.menuiserie.features.repeat_machinings_removed")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")
limit = importlib.import_module("freecad.menuiserie.features.repeat_machinings_limit")


@pytest.fixture
def queue() -> Iterator[list[Callable[[], None]]]:
    """Travaux reportés, comme dans l'interface."""
    found: list[Callable[[], None]] = []
    deferred.defer_with(found.append)
    try:
        yield found
    finally:
        deferred.defer_with(None)
        pending.reset()


def contour(cut: float) -> Any:
    """Face entière, un coin rentré de ``cut`` mm."""
    start, end = api.Anchor.START, api.Anchor.END
    points = ((start, 0, start, 0), (end, 0, start, 0), (end, cut, end, 0), (start, 0, end, 0))
    return api.ContourCut(
        points=tuple(
            api.ContourPoint(api.Anchored(u, du), api.Anchored(v, dv)) for u, du, v, dv in points
        )
    )


def nested(doc: Any) -> tuple[Any, Any, Any, list[Any]]:
    """Tablette découpée par une esquisse, répétée sur Y dans un ensemble répété sur X :
    (tablette, sa copie, la répétition intérieure, les deux copies extérieures)."""
    first = board(doc, "Tablette")
    side = board(doc, "Cote", (20, 200, 600), placement(400, 0, 0))
    api.make_sketch_cut(first, sketch_on(doc, first))
    inner = api.make_repeat([first], row(1, 250.0))
    (shelf,) = repeat.copies_of(inner)
    furniture, _notices = api.make_furniture([first, side, shelf])
    outer = api.make_repeat([furniture], row(1, 1000.0, "X"))
    found = [item for item in repeat.copies_of(outer) if item.RepeatSource in (first, shelf)]
    assert len(found) == 2 and all(same_cut(first, item) for item in (shelf, *found))
    return first, shelf, inner, found


def test_imbrication_dissocier_garde_la_decoupe_par_esquisse(document: Any) -> None:
    first, shelf, inner, found = nested(document)
    api.dissociate(inner)
    document.recompute(None, True)
    assert all(same_cut(first, item) for item in (shelf, *found))
    assert not broken(document)


def test_imbrication_supprimer_la_source_garde_la_decoupe(document: Any) -> None:
    first, shelf, _inner, found = nested(document)
    expected = removed(first)
    (outer_shelf,) = (item for item in found if item.RepeatSource == shelf)
    document.removeObject(first.Name)
    document.recompute(None, True)
    assert removed(shelf) == pytest.approx(expected)
    assert same_cut(shelf, outer_shelf)


def test_reference_perdue_les_copies_neuves_suivent_l_original(document: Any) -> None:
    source, other = board(document), board(document, "Autre", (50, 200, 20), placement(200, 0, 0))
    origin = api.make_drilling(source, hole(20.0))
    api.set_machining_reference(origin, api.Slot.U, other)
    rep = api.make_repeat([source], row(1))
    document.removeObject(other.Name)
    document.recompute()
    assert cut_centre(source).x == pytest.approx(220.0)
    api.edit_repeat(rep, row(3))
    assert all(same_cut(source, copy) for copy in repeat.copies_of(rep))
    late = api.make_repeat([source], row(1, 1500.0))
    assert same_cut(source, repeat.copies_of(late)[0])


def test_liens_changes_dans_l_editeur(document: Any) -> None:
    """Lien de l'original écrit directement : la copie suit ; ceux de la copie sont en lecture
    seule."""
    source = board(document)
    origin = api.make_sketch_cut(source, sketch_on(document, source))
    copy = repeat.copies_of(api.make_repeat([source], row(1)))[0]
    (child,) = api.machinings_of(copy)
    for name in ("Sketch", "ThroughParts", api.Slot.U.link_property, "Diameter"):
        assert child.getEditorMode(name) == ["ReadOnly"], name
    other = sketch_on(document, source)
    other.addGeometry(Part.Circle(App.Vector(300, 100), App.Vector(0, 0, 1), 10))
    origin.Sketch = other
    document.recompute()
    assert child.Sketch == other and same_cut(source, copy)


@pytest.mark.parametrize("interface", [True, False])
def test_copie_supprimee_ses_usinages_partent(
    document: Any, request: pytest.FixtureRequest, interface: bool
) -> None:
    source, post = board(document), board(document, "Montant", (30, 30, 60), placement(100, 80, 0))
    origin = api.make_drilling(source, hole())
    first, second = repeat.copies_of(api.make_repeat([source], row(2)))
    (child,) = api.machinings_of(first)
    name = child.Name
    waiting = request.getfixturevalue("queue") if interface else []
    document.removeObject(first.Name)
    if interface:
        assert document.getObject(name) is not None  # jamais pendant la suppression de FreeCAD
        api.set_machining_reference(origin, api.Slot.U, post)  # l'original reste réglable
    for work in list(waiting):
        work()
    assert document.getObject(name) is None
    api.set_machining_reference(origin, api.Slot.U, post)
    assert removed(second) == pytest.approx(removed(source)) and not broken(document)


def test_annuler_une_dissociation_reverrouille(document: Any) -> None:
    document.UndoMode = 1
    source = board(document)
    api.make_drilling(source, hole())
    copy = repeat.copies_of(rep := api.make_repeat([source], row(1)))[0]
    (child,) = api.machinings_of(copy)
    api.dissociate(rep)
    assert child.getEditorMode("Diameter") == []
    document.undo()
    assert link.origin_of(child) is not None and child.getEditorMode("Diameter") == ["ReadOnly"]
    document.redo()
    assert link.origin_of(child) is None


def test_contour_pose_a_la_main_l_emporte(document: Any) -> None:
    source = board(document)
    rep = api.make_repeat([source], row(2))
    first, second = repeat.copies_of(rep)
    own = api.make_contour(first, contour(30.0))
    api.make_contour(source, contour(100.0))
    assert api.machinings_of(first) == [own] and same_cut(source, second)
    with pytest.raises(ValueError, match="modifiez l'usinage d'origine"):
        api.make_contour(second, contour(50.0))
    api.edit_repeat(rep, row(3))
    assert api.machinings_of(first) == [own]


def test_trop_d_usinages_refuse(document: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limit, "MAX_COPIED_MACHININGS", 5)
    source = board(document)
    api.make_drilling(source, hole(50.0))
    api.make_drilling(source, hole(100.0))
    count = len(document.Objects)
    with pytest.raises(ValueError, match="6 usinages à recopier, 5 au plus"):
        api.make_repeat([source], row(3))
    assert len(document.Objects) == count
    api.make_repeat([source], row(2))
    api.make_repeat([source], row(3, 2000.0, copy_machinings=False))


def test_usinage_de_trop_refuse_sur_une_piece_repetee(
    document: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L'ajout est refusé avant toute création, et la répétition reste modifiable."""
    monkeypatch.setattr(limit, "MAX_COPIED_MACHININGS", 5)
    source = board(document)
    rep = api.make_repeat([source], row(2))
    api.make_drilling(source, hole(50.0))
    api.make_drilling(source, hole(100.0))
    count = len(document.Objects)
    with pytest.raises(ValueError, match="6 usinages à recopier, 5 au plus"):
        api.make_drilling(source, hole(150.0))
    with pytest.raises(ValueError, match="6 usinages à recopier, 5 au plus"):
        api.make_sketch_cut(source)
    assert len(document.Objects) == count
    api.edit_repeat(rep, row(2, 350.0))
    api.make_drilling(repeat.copies_of(rep)[0], hole(150.0))  # posé à la main : pas recopié


def test_usinage_de_trop_dans_une_repetition_imbriquee(
    document: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _shelf, _inner, _found = nested(document)  # une découpe : 2 copies sur l'extérieure
    monkeypatch.setattr(limit, "MAX_COPIED_MACHININGS", 3)
    with pytest.raises(ValueError, match="4 usinages à recopier, 3 au plus"):
        api.make_drilling(first, hole())


def test_document_abime(document: Any) -> None:
    """Liens en boucle, vers un objet d'un autre type ou vides : ni récursion ni exception."""
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    copy = repeat.copies_of(rep)[0]
    (child,) = api.machinings_of(copy)
    origin.addProperty("App::PropertyLinkGlobal", link.PROPERTY)
    setattr(origin, link.PROPERTY, document.addObject("Part::Box", "Cube"))
    assert link.origin_of(origin) is None and link.sketch_host(origin) == source
    setattr(origin, link.PROPERTY, child)
    machinings.relink_children(origin)
    machinings.remove_children(origin)
    assert api.machinings_of(source) == [origin] and api.machinings_of(copy) == []
    copy.RepeatSource = None
    assert machinings.update_machinings(rep, enabled=True) == []


def test_type_de_l_usinage_du_module_feuille() -> None:
    assert part_machining.PartMachining.TYPE == link._MACHINING_TYPE
