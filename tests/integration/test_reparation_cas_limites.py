# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages : cas limites du testeur (ADR 0074, spécification « Réparer les
assemblages ») : tolérance, cotes aux bornes, annuler / rétablir, enregistrement et réouverture,
taquets et pieds sans lien, entrées invalides, pièces posées sans assemblage."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.aides_reparation import SPAN, Caisson, build_caisson, sketch_piece
from tests.integration.aides_reparation_cas import MIN_DIMENSION_MM, WIDTH, invalid, moves, stretch
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")

Reopen = Callable[[Any], Any]


# --- Tolérance --------------------------------------------------------------------------------


@pytest.mark.parametrize("by", [0.0, 0.005, -0.005, 0.01])
def test_ecart_dans_la_tolerance_n_est_pas_une_modification(document: Any, by: float) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, by)
    assert repair.plan_repair([caisson.parts["T"]]).is_empty
    assert not api.repair_joints(apply=True).applied


@pytest.mark.parametrize("by", [0.02, -0.02, 0.5])
def test_ecart_au_dela_de_la_tolerance_est_repare(document: Any, by: float) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, by)
    outcome = api.repair_joints([caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0 + by)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + by)


# --- Cotes aux bornes -------------------------------------------------------------------------


def thicken_to_leave(caisson: Caisson, left: float) -> Any:
    """Épaissit la joue gauche pour que les planches horizontales, gardées aux cotes extérieures,
    ne mesurent plus que ``left`` mm de long ; renvoie le plan de réparation."""
    caisson.parts["G"].ProfileThickness = 20.0 + (SPAN - left)
    caisson.doc.recompute()
    return repair.plan_repair([caisson.parts["G"]], api.LoopPolicy.KEEP_OUTSIDE)


def bounds_of(plan: Any) -> list[Any]:
    return [c for c in plan.conflicts if c.cause is model.Cause.BOUNDS]


@pytest.mark.parametrize("left", [MIN_DIMENSION_MM, 0.2, 50.0])
def test_cote_au_minimum_ou_au_dessus_est_ecrite(document: Any, left: float) -> None:
    caisson = build_caisson(document, shaped="G")
    plan = thicken_to_leave(caisson, left)
    assert not bounds_of(plan)
    resized = {a.part: a.amount for a in plan.actions if a.kind.value == "resize"}
    assert resized == {caisson.parts[m].Name: pytest.approx(left - SPAN, abs=1e-6) for m in "STF"}


@pytest.mark.parametrize("left", [MIN_DIMENSION_MM - 0.01, 0.05, 0.0, -10.0])
def test_cote_sous_le_minimum_nulle_ou_negative_est_un_conflit(document: Any, left: float) -> None:
    caisson = build_caisson(document, shaped="G")
    plan = thicken_to_leave(caisson, left)
    bounds = bounds_of(plan)
    assert bounds
    assert all(c.solutions[0] is model.SolutionKind.LEAVE for c in bounds)
    assert all(a.kind.value != "resize" or a.amount > -SPAN for a in plan.actions)
    # appliquer ne produit ni cote nulle ni cote négative
    outcome = repair.apply_repair(plan)
    assert outcome.applied
    for mark in "STF":
        assert caisson.parts[mark].Length.Value >= MIN_DIMENSION_MM


def test_dessin_sous_la_cote_minimale_ne_plante_pas(document: Any) -> None:
    """Un dessin de 0,01 mm rend la pièce invalide (sa propre cote est hors bornes) : la
    réparation ne lève rien et ne déplace aucune pièce."""
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 0.0, 0.0, 0.01, WIDTH)
    outcome = api.repair_joints(apply=True)
    assert not outcome.conflicts
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN)


# --- Annuler / rétablir -----------------------------------------------------------------------


def test_annuler_puis_retablir_la_reparation(document: Any) -> None:
    document.UndoMode = 1
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    api.repair_joints([caisson.parts["T"]], apply=True)
    assert document.UndoCount >= 1 and document.UndoNames[0] == "Réparer les assemblages"
    document.undo()
    document.recompute()
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN)
    assert document.RedoCount == 1
    document.redo()
    document.recompute()
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert caisson.parts["F"].Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(document)
    # la référence est rétablie avec la réparation : plus rien à proposer
    assert repair.plan_repair([caisson.parts["T"]]).is_empty


def test_annuler_laisser_en_l_etat_puis_retablir(document: Any) -> None:
    document.UndoMode = 1
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    assert repair.accept_drawing([caisson.parts["T"]]) == 1
    document.undo()
    document.recompute()
    assert repair.plan_repair([caisson.parts["T"]]).actions  # de nouveau à réparer
    document.redo()
    document.recompute()
    assert repair.plan_repair([caisson.parts["T"]]).is_empty


def test_reparer_deux_fois_ne_change_plus_rien(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    api.repair_joints([caisson.parts["T"]], apply=True)
    before = {m: (p.Placement.Base.x, p.Length.Value) for m, p in caisson.parts.items()}
    again = api.repair_joints(apply=True)
    assert not again.applied and not again.actions
    assert before == {m: (p.Placement.Base.x, p.Length.Value) for m, p in caisson.parts.items()}


# --- Enregistrement et réouverture ------------------------------------------------------------


def test_reparation_puis_reouverture(document: Any, rouvrir: Reopen) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    api.repair_joints([caisson.parts["T"]], apply=True)
    names = {mark: part.Name for mark, part in caisson.parts.items()}
    reopened = rouvrir(document)
    reopened.recompute()
    assert not invalid(reopened)
    assert reopened.getObject(names["D"]).Placement.Base.x == pytest.approx(350.0)
    for mark in "STF":
        assert reopened.getObject(names[mark]).Length.Value == pytest.approx(SPAN + 10.0)
    assert not api.repair_joints().actions  # la référence a survécu


def test_dessin_modifie_puis_reouverture_propose_encore(document: Any, rouvrir: Reopen) -> None:
    """U11 : le document est rouvert plus tard, la réparation est toujours à faire."""
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    name = caisson.parts["T"].Name
    right = caisson.parts["D"].Name
    reopened = rouvrir(document)
    reopened.recompute()
    plan = repair.plan_repair(repair.shaped_parts_of(reopened))
    assert [m.part.Name for g in plan.groups for m in g.modified] == [name]
    outcome = api.repair_joints(apply=True)
    assert outcome.applied and not outcome.conflicts
    assert reopened.getObject(right).Placement.Base.x == pytest.approx(350.0)


# --- Taquets et pieds : aucun lien ------------------------------------------------------------


def test_taquets_et_pieds_ne_retiennent_aucune_piece(document: Any) -> None:
    bare = build_caisson(document, shaped="G")
    bare.parts["G"].ProfileThickness = 28.0
    document.recompute()
    reference = moves(repair.plan_repair([bare.parts["G"]], api.LoopPolicy.KEEP_OUTSIDE))
    assert reference
    # même caisson, taquets sur la joue et pieds sous le fond
    pinned = build_caisson(App.newDocument("Taquets"), shaped="G")
    try:
        api.make_shelf_pins(pinned.parts["G"], edge_distance=20, end_margin=20, rows=2)
        api.make_foot(pinned.parts["F"], base_diameter=20, stem_diameter=6, edge_distance=15)
        assert not invalid(pinned.doc)
        pinned.doc.recompute()
        pinned.parts["G"].ProfileThickness = 28.0
        pinned.doc.recompute()
        plan = repair.plan_repair([pinned.parts["G"]], api.LoopPolicy.KEEP_OUTSIDE)
        assert not plan.conflicts
        translate = {k[1:]: v for k, v in moves(plan).items()}
        assert translate == {k[1:]: v for k, v in reference.items()}
        outcome = api.repair_joints(
            [pinned.parts["G"]], policy=api.LoopPolicy.KEEP_OUTSIDE, apply=True
        )
        assert outcome.applied and not outcome.conflicts
        assert not invalid(pinned.doc)
    finally:
        App.closeDocument(pinned.doc.Name)


# --- Entrées invalides ------------------------------------------------------------------------


def test_piece_de_bois_ordinaire_n_est_pas_une_piece_modifiee(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    outcome = api.repair_joints([caisson.parts["G"]], apply=True)  # pièce non convertie
    assert not outcome.actions and not outcome.applied


def test_document_vide_et_liste_vide(document: Any) -> None:
    assert not api.repair_joints().actions
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    assert not api.repair_joints([]).actions  # liste vide : rien à contrôler
    assert api.repair_joints(None).actions


def test_piece_sans_assemblage_raccourcie_par_le_haut_ne_bouge_pas(document: Any) -> None:
    sketch, part = sketch_piece(document, "P", (300.0, 120.0, 22.0), App.Placement())
    redraw(sketch, 0.0, 0.0, 250.0, WIDTH)
    plan = repair.plan_repair([part])
    assert not plan.actions and not plan.conflicts
    assert part.Placement.Base.x == 0.0


# --- Pièces posées sans assemblage et pièce tenue d'un seul côté ------------------------------


def test_piece_posee_contre_le_meuble_sans_assemblage_ne_bouge_pas(document: Any) -> None:
    """Q8 : une pièce qui touche la joue droite mais n'y est pas assemblée reste en place."""
    caisson = build_caisson(document, shaped="T")
    free = api.make_wood_part(100.0, WIDTH, 20.0, "chene", mark="L", doc=document)
    free.Placement = App.Placement(App.Vector(360.0, 0.0, 100.0), App.Rotation())
    document.recompute()
    stretch(caisson, 10.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    assert free.Name not in {a.part for a in plan.actions}
    assert api.repair_joints([caisson.parts["T"]], apply=True).applied
    assert free.Placement.Base.x == pytest.approx(360.0)
    assert free.Length.Value == pytest.approx(100.0)


def test_tablette_tenue_d_un_seul_cote_suit_au_lieu_de_s_etirer(document: Any) -> None:
    caisson = build_caisson(document, shaped="G", joints=False)
    api.make_mortise_tenon(caisson.parts["G"], caisson.parts["T"])  # la tablette ne tient qu'à G
    document.recompute()
    caisson.parts["G"].ProfileThickness = 28.0
    document.recompute()
    outcome = api.repair_joints([caisson.parts["G"]], apply=True)  # aucune boucle : pas de règle
    assert outcome.applied and not outcome.conflicts and not outcome.choice_required
    shelf = caisson.parts["T"]
    assert shelf.Placement.Base.x == pytest.approx(28.0)  # elle suit la face de la joue
    assert shelf.Length.Value == pytest.approx(SPAN)  # sans s'allonger ni se raccourcir
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    assert not invalid(document)


def test_deux_meubles_distincts_une_seule_transaction(document: Any) -> None:
    document.UndoMode = 1
    first = build_caisson(document, shaped="T")
    second = build_caisson(document, shaped="T")
    for part in second.parts.values():
        part.Placement = App.Placement(App.Vector(0.0, 500.0, 0.0), App.Rotation()).multiply(
            part.Placement
        )
    document.recompute()
    stretch(first, 10.0)
    redraw(second.sketches["T"], 0.0, 0.0, SPAN + 30.0, WIDTH)
    plan = repair.plan_repair(repair.shaped_parts_of(document))
    assert len(plan.groups) == 2
    count = document.UndoCount
    outcome = api.repair_joints(apply=True)
    assert outcome.applied and not outcome.conflicts
    assert document.UndoCount == count + 1
    assert first.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert second.parts["D"].Placement.Base.x == pytest.approx(370.0)
    assert not invalid(document)


# --- Plan rejoué ou périmé -----------------------------------------------------------------------


def test_un_plan_deja_ecrit_rejoue_ne_change_plus_rien(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    repair.apply_repair(plan)
    repair.apply_repair(plan)
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(350.0)
    assert caisson.parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert not invalid(document)


def test_plan_dont_une_piece_est_supprimee_est_refuse(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, 10.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    document.removeObject(caisson.parts["T"].Name)
    with pytest.raises(ValueError, match="relancez"):
        repair.apply_repair(plan)
