# SPDX-License-Identifier: LGPL-2.1-or-later
"""« Supprimer » un ensemble depuis le panneau « Structure » : il part avec tout son contenu
(ADR 0074, ``api.delete_furniture``), dans une seule transaction (un seul Ctrl+Z)."""

from __future__ import annotations

from typing import Any

import pytest

from tests.integration.bureau import build_parts
from tests.integration.cadre import stale_or_invalid
from tests.integration.test_ensemble_std_part import geometry
from tests.integration.test_repetition_ensembles import Meuble, caisson, copies, row

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")
container = pytest.importorskip("freecad.menuiserie.features.furniture_container")
furniture_module = pytest.importorskip("freecad.menuiserie.features.furniture")
bindings = pytest.importorskip("freecad.menuiserie.features.furniture_bindings")
repeat = pytest.importorskip("freecad.menuiserie.features.repeat")


def workshop(doc: Any) -> list[str]:
    """Noms des objets de l'atelier et des Std Parts du document."""
    return sorted(
        o.Name for o in doc.Objects if container.is_workshop(o) or container.is_std_part(o)
    )


def delete(doc: Any, *furnitures: Any) -> tuple[str, ...]:
    """Comme le panneau : une transaction pour toute la suppression."""
    doc.openTransaction("Supprimer l'ensemble")
    messages: tuple[str, ...] = api.delete_furniture(list(furnitures))
    doc.commitTransaction()
    doc.recompute()
    return messages


def undo(doc: Any) -> None:
    doc.undo()
    doc.recompute()


@pytest.fixture
def undoable(document: Any) -> Any:
    document.UndoMode = 1
    return document


def test_tout_le_bureau_disparait_et_revient_d_un_ctrl_z(bureau: Any) -> None:
    doc = bureau.doc
    doc.UndoMode = 1
    doc.recompute()
    names, before = workshop(doc), geometry(doc)
    assert delete(doc, bureau.furniture) == ()
    assert workshop(doc) == []  # pièces, usinées, tourillons, ensemble et Std Part
    assert stale_or_invalid(doc) == []
    assert len(doc.UndoNames) == 1
    undo(doc)
    assert workshop(doc) == names
    assert geometry(doc) == before
    assert furniture_module.furniture_of(bureau.parts["P"]) == bureau.furniture
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_seul_le_parent_reste_relie(bureau: Any) -> None:
    doc = bureau.doc
    doc.UndoMode = 1
    sub, _ = api.make_furniture([bureau.shown("JD"), bureau.shown("V")], "Tiroir")
    doc.recompute()
    doc.clearUndos()
    gone = [bureau.parts["JD"].Name, bureau.parts["V"].Name, *(j.Name for j in bureau.joints)]
    sub_part = container.std_part_of(sub).Name
    delete(doc, sub)
    assert [doc.getObject(n) for n in (*gone, sub.Name, sub_part)] == [None] * (len(gone) + 2)
    assert doc.getObject(bureau.furniture.Name) is not None
    left = {m.Name for m in bindings.members_of(bureau.furniture)}
    assert left == {bureau.parts["P"].Name, bureau.parts["JG"].Name}
    # JG n'était assemblée qu'au voile : sa pièce usinée disparaît, sa brute est réaffichée
    assert api.machined_part_of(bureau.parts["JG"]) is None
    assert bureau.parts["JG"].Visibility
    assert stale_or_invalid(doc) == []
    bureau.furniture.Width = 1400  # le parent pilote encore ses pièces
    doc.recompute()
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_choisi_avec_son_parent_part_avec_lui(bureau: Any) -> None:
    doc = bureau.doc
    sub, _ = api.make_furniture([bureau.shown("JD")], "Tiroir")
    doc.recompute()
    delete(doc, sub, bureau.furniture)
    assert workshop(doc) == []
    assert stale_or_invalid(doc) == []


def test_piece_du_dehors_assemblee_reste_a_sa_place(undoable: Any) -> None:
    doc = undoable
    desk = build_parts(doc)
    for side in ("JG", "JD"):
        api.make_dowels(desk.parts[side], desk.parts["V"])
    doc.recompute()
    voile = desk.parts["V"]
    where = voile.getGlobalPlacement()
    furniture, _ = api.make_furniture([desk.shown(m) for m in ("P", "JG", "JD")], "Bureau")
    doc.recompute()
    doc.clearUndos()
    messages = delete(doc, furniture)
    assert doc.getObject(voile.Name) is not None
    assert api.machined_part_of(voile) is None  # plus aucun assemblage : brute seule
    assert voile.getGlobalPlacement().isSame(where, 1e-6)
    assert [o for o in doc.Objects if container.is_std_part(o)] == []
    assert all(isinstance(m, str) for m in messages)
    assert workshop(doc) == [voile.Name]
    assert stale_or_invalid(doc) == []
    undo(doc)
    assert furniture_module.furniture_of(desk.parts["P"]) is not None
    assert api.machined_part_of(voile) is not None
    assert stale_or_invalid(doc) == []


def test_repetition_interne_supprimee_avec_l_ensemble(undoable: Any) -> None:
    doc = undoable
    meuble = Meuble(doc)
    rep = meuble.repeat()
    doc.recompute()
    count = len(copies(rep))
    doc.clearUndos()
    delete(doc, meuble.furniture)
    assert not [o for o in doc.Objects if repeat.is_repeat(o)]
    assert workshop(doc) == []
    assert stale_or_invalid(doc) == []
    undo(doc)
    assert len(copies(doc.getObject(rep.Name))) == count
    assert stale_or_invalid(doc) == []


def test_copies_d_un_ensemble_source_restent_libres(undoable: Any) -> None:
    doc = undoable
    source = caisson(doc)
    rep = api.make_repeat([source], row(count=1))
    (copy,) = copies(rep, source)
    doc.recompute()
    kept = geometry(doc)
    delete(doc, source)
    assert doc.getObject(rep.Name) is None  # plus de source : la répétition part
    assert doc.getObject(copy.Name) is not None and not repeat.is_copy(copy)
    assert {n: kept[n] for n in geometry(doc)} == geometry(doc)  # les copies n'ont pas bougé
    assert stale_or_invalid(doc) == []


def test_copie_d_ensemble_supprimee_emporte_ses_pieces(undoable: Any) -> None:
    doc = undoable
    source = caisson(doc)
    rep = api.make_repeat([source], row(count=1))
    (copy,) = copies(rep, source)
    inside = [m.Name for m in bindings.members_of(copy)]
    doc.recompute()
    delete(doc, copy)
    assert [doc.getObject(n) for n in (copy.Name, *inside)] == [None] * (len(inside) + 1)
    assert doc.getObject(source.Name) is not None
    assert stale_or_invalid(doc) == []


def test_rien_a_supprimer(document: Any) -> None:
    piece = api.make_wood_part(600, 300, 18, "chene", doc=document)
    assert api.delete_furniture([piece]) == ()  # une pièce n'est pas un ensemble : ignorée
    assert document.getObject(piece.Name) is not None
