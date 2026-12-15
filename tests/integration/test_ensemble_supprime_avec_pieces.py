# SPDX-License-Identifier: LGPL-2.1-or-later
"""« Supprimer » un ensemble depuis le panneau « Structure » : il part avec tout son contenu
(ADR 0075, ``api.delete_furniture``), dans une seule transaction (un seul Ctrl+Z)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.integration.bureau import build_parts
from tests.integration.cadre import stale_or_invalid
from tests.integration.pieces_galbees import curved_rail, shaped
from tests.integration.test_ensemble_std_part import geometry
from tests.integration.test_repetition_ensembles import Meuble, caisson, copies, row

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
container = importlib.import_module("freecad.menuiserie.features.furniture_container")
furniture_module = importlib.import_module("freecad.menuiserie.features.furniture")
bindings = importlib.import_module("freecad.menuiserie.features.furniture_bindings")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")


def workshop(doc: Any) -> list[str]:
    """Noms des objets de l'atelier et des Std Parts du document."""
    return sorted(
        o.Name for o in doc.Objects if container.is_workshop(o) or container.is_std_part(o)
    )


def delete(doc: Any, *furnitures: Any) -> tuple[str, ...]:
    """Comme le panneau : une transaction pour toute la suppression."""
    doc.openTransaction("Supprimer l'ensemble")
    try:
        messages: tuple[str, ...] = api.delete_furniture(list(furnitures))
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()
    doc.recompute()
    return messages


def undo(doc: Any) -> None:
    doc.undo()
    doc.recompute()


def envelope(parts: list[Any]) -> Any:
    """Boîte globale des ``parts``."""
    box = App.BoundBox()
    for part in parts:
        shape = part.Shape.copy()
        shape.Placement = part.getGlobalPlacement()
        box.add(shape.BoundBox)
    return box


@pytest.fixture
def undoable(document: Any) -> Any:
    document.UndoMode = 1
    return document


def test_tout_le_bureau_disparait_et_revient_d_un_ctrl_z(bureau: Any) -> None:
    doc = bureau.doc
    doc.UndoMode = 1  # le bureau est construit avant : pas de fixture « undoable »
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


def drawer_names(bureau: Any) -> tuple[Any, list[str]]:
    """Sous-ensemble « Tiroir » (joues et voile, assemblés : ensemble, ADR 0038) du bureau,
    historique vidé ; noms de ce qu'il emporte, lus avant (un objet supprimé ne se lit plus)."""
    doc = bureau.doc
    doc.UndoMode = 1
    sub, _ = api.make_furniture([bureau.shown(m) for m in ("JG", "JD", "V")], "Tiroir")
    doc.recompute()
    doc.clearUndos()
    gone = [bureau.parts[m].Name for m in ("JG", "JD", "V")] + [j.Name for j in bureau.joints]
    return sub, [*gone, sub.Name, container.std_part_of(sub).Name]


def test_sous_ensemble_seul_le_parent_reste_relie_et_recale(bureau: Any) -> None:
    doc, plateau = bureau.doc, bureau.parts["P"]
    sub, gone = drawer_names(bureau)
    plateau_before = geometry(doc)[plateau.Name]
    delete(doc, sub)
    assert [doc.getObject(n) for n in gone] == [None] * len(gone)
    assert {m.Name for m in bindings.members_of(bureau.furniture)} == {plateau.Name}
    assert geometry(doc)[plateau.Name] == plateau_before  # le plateau n'a pas bougé
    box = envelope([plateau])  # boîte recalée sur le plateau seul (ADR 0065)
    furniture = bureau.furniture
    sizes = (furniture.Width.Value, furniture.Depth.Value, furniture.Height.Value)
    assert sizes == pytest.approx((box.XLength, box.YLength, box.ZLength))
    assert stale_or_invalid(doc) == []
    furniture.Width = 1400  # le parent pilote encore sa pièce
    doc.recompute()
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_annuler_puis_retablir(bureau: Any) -> None:
    doc = bureau.doc
    sub, gone = drawer_names(bureau)
    delete(doc, sub)
    undo(doc)
    assert [doc.getObject(n) is not None for n in gone] == [True] * len(gone)
    assert stale_or_invalid(doc) == []
    doc.redo()
    doc.recompute()
    assert [doc.getObject(n) for n in gone] == [None] * len(gone)
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_choisi_avec_son_parent_part_avec_lui(bureau: Any) -> None:
    doc = bureau.doc
    sub, _ = drawer_names(bureau)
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
    taken = voile.getParentGeoFeatureGroup() == container.std_part_of(furniture)
    messages = delete(doc, furniture)
    assert doc.getObject(voile.Name) is not None
    assert api.machined_part_of(voile) is None  # plus aucun assemblage : brute seule
    assert voile.getGlobalPlacement().isSame(where, 1e-6)
    assert [o for o in doc.Objects if container.is_std_part(o)] == []
    # rangé dans le Std Part avec les joues (ADR 0038), le voile en sort : un message, le sien
    assert len(messages) == int(taken) and all(voile.Label in m for m in messages)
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
    rep_name = rep.Name
    inside = sorted(m.Name for m in bindings.members_of(copy))
    kept = {n: v for n, v in geometry(doc).items() if n in inside}
    messages = delete(doc, source)
    assert any(m.startswith("1 copie(s) de") for m in messages)
    assert doc.getObject(rep_name) is None  # plus de source : la répétition part
    assert doc.getObject(copy.Name) is not None and not repeat.is_copy(copy)
    assert sorted(m.Name for m in bindings.members_of(copy)) == inside
    assert {n: v for n, v in geometry(doc).items() if n in kept} == kept  # rien n'a bougé
    assert container.std_part_of(copy) is not None
    assert stale_or_invalid(doc) == []


def test_copie_d_ensemble_supprimee_emporte_ses_pieces(undoable: Any) -> None:
    doc = undoable
    source = caisson(doc)
    rep = api.make_repeat([source], row(count=1))
    (copy,) = copies(rep, source)
    gone = [copy.Name, *(m.Name for m in bindings.members_of(copy))]
    doc.recompute()
    delete(doc, copy)
    assert [doc.getObject(n) for n in gone] == [None] * len(gone)
    assert doc.getObject(source.Name) is not None
    assert stale_or_invalid(doc) == []


def test_rien_a_supprimer(document: Any) -> None:
    piece = api.make_wood_part(600, 300, 18, "chene", doc=document)
    assert api.delete_furniture([piece]) == ()  # une pièce n'est pas un ensemble : ignorée
    assert document.getObject(piece.Name) is not None


def test_deux_niveaux_et_plusieurs_ensembles(undoable: Any) -> None:
    doc = undoable
    desk = build_parts(doc)
    furniture, _ = api.make_furniture([desk.shown(m) for m in ("P", "JG", "JD", "V")], "Bureau")
    drawer, _ = api.make_furniture([desk.shown("JD"), desk.shown("V")], "Caisson")
    api.make_furniture([desk.shown("V")], "Tiroir")  # Std Parts imbriqués sur deux niveaux
    shelf = api.make_wood_part(500, 300, 18, "chene", mark="Etagere", doc=doc)
    other, _ = api.make_furniture([shelf], "Armoire")
    doc.recompute()
    doc.clearUndos()
    names = workshop(doc)
    delete(doc, drawer, other, furniture)  # le Caisson part avec le Bureau
    assert workshop(doc) == []
    assert stale_or_invalid(doc) == []
    undo(doc)
    assert workshop(doc) == names
    assert stale_or_invalid(doc) == []


def test_profil_d_arete_et_objet_de_l_utilisateur(undoable: Any) -> None:
    doc = undoable
    desk = build_parts(doc)
    api.add_edge_profile(desk.parts["P"], ["Z+Y-"], "Chamfer", 5.0, 4.0)
    furniture, _ = api.make_furniture([desk.shown(m) for m in ("P", "JG")], "Bureau")
    doc.recompute()
    box = doc.addObject("Part::Box", "Boite")
    container.std_part_of(furniture).addObject(box)
    doc.recompute()
    where = box.getGlobalPlacement()
    doc.clearUndos()
    messages = delete(doc, furniture)
    outside = sorted(desk.parts[m].Name for m in ("JD", "V"))  # hors de l'ensemble : restent
    assert workshop(doc) == outside  # profil d'arête et pièce usinée compris
    assert doc.getObject("Boite") is not None and box.getParentGeoFeatureGroup() is None
    assert box.getGlobalPlacement().isSame(where, 1e-6)
    assert any(box.Label in m for m in messages)
    assert stale_or_invalid(doc) == []
    undo(doc)
    assert container.std_part_of(furniture).hasObject(box)
    assert stale_or_invalid(doc) == []


def test_source_d_une_piece_en_bois_gardee(undoable: Any) -> None:
    doc = undoable
    body = curved_rail(doc)
    piece = shaped(body, mark="Traverse")
    furniture, _ = api.make_furniture([piece], "Banc")
    doc.recompute()
    doc.clearUndos()
    messages = delete(doc, furniture)
    assert workshop(doc) == []
    assert doc.getObject(body.Name) is not None and body.Visibility
    assert body.getParentGeoFeatureGroup() is None
    assert not any(body.Label in m for m in messages)  # sa sortie n'est pas signalée
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_supprime_puis_document_rouvert(bureau: Any, rouvrir: Any) -> None:
    sub, _ = api.make_furniture([bureau.shown(m) for m in ("JG", "JD", "V")], "Tiroir")
    bureau.doc.recompute()
    left = {bureau.parts["P"].Name}
    parent_name = bureau.furniture.Name
    delete(bureau.doc, sub)
    doc = rouvrir(bureau.doc)
    doc.recompute()
    assert stale_or_invalid(doc) == []
    parent = doc.getObject(parent_name)
    assert {m.Name for m in bindings.members_of(parent)} == left
