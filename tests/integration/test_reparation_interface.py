# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ce que l'interface de « Réparer les assemblages » lit dans le document (ADR 0074, lot RA-e) :
pièces modifiées, pièces encore à recalculer, clé d'un refus, périmètre de la commande, compensation
seule, et résumé lisible de la pièce modifiée (écart, côté, copies). Sans interface : l'affichage
est vérifié par ``tests/gui`` et ``tests/qtest``."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.kit.resolve import Move
from tests.integration.aides_reparation import SPAN, Caisson, build_caisson
from tests.integration.test_reference_encombrement import redraw
from tests.integration.test_reparation_repetitions import HEIGHT, build_rail

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
check = importlib.import_module("freecad.menuiserie.features.joint_repair_check")
reference = importlib.import_module("freecad.menuiserie.features.drawn_reference")
summary = importlib.import_module("freecad.menuiserie.features.joint_repair_summary")

WIDTH = 120.0


def stretch(caisson: Caisson, low: float = 0.0, high: float = 10.0) -> None:
    """Dessin de la tablette : ``low`` mm de moins à gauche, ``high`` mm de plus à droite."""
    redraw(caisson.sketches["T"], -low, 0.0, SPAN + high, WIDTH)


def lines(plan: Any) -> list[tuple[str, str]]:
    return [(line.text, line.copies) for line in summary.modified_lines(plan)]


# --- Pièces modifiées -----------------------------------------------------------------------


def test_aucune_piece_modifiee_sur_un_caisson_intact(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    assert check.modified_parts(document.Objects) == []
    assert check.scope_of([], document) == [caisson.parts["T"]]


def test_piece_modifiee_vue_une_fois(document: Any) -> None:
    caisson = build_caisson(document, shaped="TS")
    stretch(caisson)
    found = check.modified_parts([*document.Objects, *document.Objects])
    assert [part.Name for part in found] == [caisson.parts["T"].Name]


def test_piece_a_recalculer_ignoree_sauf_demande(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson)
    tablette = caisson.parts["T"]
    tablette.touch()
    assert not reference.is_settled(tablette)
    assert check.modified_parts(document.Objects) == []
    assert check.modified_parts(document.Objects, settled_only=False) == [tablette]
    document.recompute()
    assert reference.is_settled(tablette)
    assert check.modified_parts(document.Objects) == [tablette]


def test_perimetre_selection_puis_document(document: Any) -> None:
    caisson = build_caisson(document, shaped="TS")
    assert check.scope_of([caisson.parts["G"]], document) == [  # pas une pièce en bois : tout
        caisson.parts["S"],
        caisson.parts["T"],
    ]
    assert check.scope_of([caisson.parts["T"]], document) == [caisson.parts["T"]]


def test_pieces_usinee_d_une_piece_en_bois_vaut_sa_brute(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    usinee = [obj for obj in document.Objects if getattr(obj, "Base", None) == caisson.parts["T"]]
    assert usinee, "la tablette assemblée a une pièce usinée"
    assert check.scope_of([usinee[0]], document) == [caisson.parts["T"]]


def test_cle_du_refus_suit_le_dessin(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    tablette = caisson.parts["T"]
    stretch(caisson)
    first = check.drawing_key(tablette)
    assert first is not None and first[:2] == (document.Name, tablette.Name)
    assert check.drawing_key(tablette) == first
    stretch(caisson, high=20.0)
    assert check.drawing_key(tablette) != first


# --- Compensation seule --------------------------------------------------------------------


def test_compensation_seule_sans_assemblage(document: Any) -> None:
    caisson = build_caisson(document, shaped="T", joints=False)
    stretch(caisson, low=10.0, high=0.0)
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    assert check.compensation_only(plan)
    assert plan.notes and not plan.conflicts


def test_compensation_appliquee_ne_repropose_rien(document: Any) -> None:
    """Le recalcul de la compensation rappelle l'observateur : plus rien n'est à réparer."""
    caisson = build_caisson(document, shaped="T", joints=False)
    stretch(caisson, low=10.0, high=0.0)
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    repair.apply_repair(plan)
    document.recompute()
    assert check.modified_parts(document.Objects) == []


def test_pieces_de_plusieurs_documents_refusees(document: Any) -> None:
    """La réparation tient en une transaction d'un seul document : refus avant tout plan."""
    caisson = build_caisson(document, shaped="T")
    other = App.newDocument("AutreReparation")
    try:
        autre = build_caisson(other, shaped="T")
        with pytest.raises(ValueError, match="un seul document"):
            repair.plan_repair([caisson.parts["T"], autre.parts["T"]])
    finally:
        App.closeDocument(other.Name)


def group(**changes: object) -> SimpleNamespace:
    """Groupe de plan factice : rien à demander, sauf ``changes``."""
    fields: dict[str, object] = {
        "joints": (),
        "steps": (),
        "conflicts": (),
        "choice_required": False,
        "repeats": (),
        "furnitures": (),
    }
    fields.update(changes)
    return SimpleNamespace(**fields)


def test_pas_de_compensation_seule_si_une_voisine_bouge() -> None:
    """Groupe sans assemblage dont une voisine bouge (Distance gardée) : panneau, jamais
    appliqué sans le montrer."""
    voisine = group(steps=(Move("Q", (5.0, 0.0, 0.0)),))
    assert check.compensation_only(SimpleNamespace(groups=(group(),)))
    assert not check.compensation_only(SimpleNamespace(groups=(group(), voisine)))


@pytest.mark.parametrize(
    "changes",
    [{"conflicts": ("c",)}, {"choice_required": True}, {"repeats": ("r",)}, {"furnitures": ("f",)}],
    ids=["conflit", "choix", "repetition", "ensemble"],
)
def test_pas_de_compensation_seule_s_il_reste_a_demander(changes: dict[str, object]) -> None:
    assert not check.compensation_only(SimpleNamespace(groups=(group(**changes),)))


def board_with_rail(document: Any, factory: str) -> tuple[Any, Any, Any, Any]:
    """Corps (planche 600 x 60 x 22) converti en pièce en bois, traverse posée sur son chant à
    60 mm de l'origine et assemblée par ``factory`` ; références recalées. Rend la planche
    PartDesign (pour la changer), la pièce, la traverse et l'assemblage."""
    corps = document.addObject("PartDesign::Body", "Corps")
    planche = corps.newObject("PartDesign::AdditiveBox", "Planche")
    planche.Length, planche.Width, planche.Height = 600.0, 60.0, 22.0
    document.recompute()
    piece = api.make_shaped_part(corps, mark="P1")
    traverse = api.make_wood_part(280.0, 60.0, 22.0, "chene", mark="T", doc=document)
    traverse.Placement = App.Placement(
        App.Vector(60.0, 60.0, 0.0), App.Rotation(App.Vector(0, 0, 1), 90.0)
    )
    document.recompute()
    joint = getattr(api, factory)(piece, traverse)
    document.recompute()
    repair.settle_references(document)
    return planche, piece, traverse, joint


@pytest.mark.parametrize("length", [700.0, 200.0], ids=["allongee", "raccourcie"])
def test_bout_libre_d_une_piece_assemblee_sans_panneau(document: Any, length: float) -> None:
    """Corps allongé ou raccourci par son bout libre, loin du tenon de la traverse : l'assemblage
    tient, aucune pièce ne bouge, rien n'est proposé (spécification U15 ; scénario QTest
    piece_depuis_un_corps, où un panneau vide s'ouvrait). Une seule entrée d'annulation."""
    document.UndoMode = 1
    planche, _, traverse, joint = board_with_rail(document, "make_mortise_tenon")
    document.clearUndos()
    before = traverse.Placement
    planche.Length = length
    document.recompute()
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    group_plan = plan.groups[0]
    assert group_plan.joints == (joint,) and not group_plan.steps
    assert check.compensation_only(plan)
    outcome = repair.apply_without_panel(plan)
    assert outcome is not None and not outcome.conflicts
    document.recompute()
    assert check.modified_parts(document.Objects) == []
    assert traverse.Placement.isSame(before, 1e-9)
    assert joint.isValid() and not joint.Undone
    assert len(document.UndoNames) == 1


def test_bout_libre_qui_defait_un_assemblage_ouvre_le_panneau(document: Any) -> None:
    """Corps ramené à 1 mm : les tourillons ne tiennent plus. Le plan n'a ni déplacement ni
    conflit (le contrôle vient après l'écriture), mais rien n'est écrit sans panneau : la
    transaction est abandonnée, la pièce reste modifiée et le panneau montrera le conflit
    (spécification § 4.8, U9)."""
    document.UndoMode = 1
    planche, piece, _, joint = board_with_rail(document, "make_dowels")
    document.clearUndos()
    planche.Length = 1.0
    document.recompute()
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    assert check.compensation_only(plan)
    assert repair.apply_without_panel(plan) is None
    assert check.modified_parts(document.Objects) == [piece]
    assert document.UndoNames == []
    outcome = repair.apply_repair(plan)  # ce que montrera le panneau
    assert [conflict.subject for conflict in outcome.conflicts] == [joint.Name]


def test_sans_panneau_un_plan_vide_n_ecrit_rien(document: Any) -> None:
    document.UndoMode = 1
    outcome = repair.apply_without_panel(repair.plan_repair([]))
    assert outcome is not None and not outcome.applied and not outcome.conflicts
    assert document.UndoNames == []


@pytest.mark.parametrize("follow", [False, True], ids=["repetition", "ensemble"])
def test_bout_libre_d_un_barreau_repete_ouvre_le_panneau(document: Any, follow: bool) -> None:
    """Barreau répété (U5), rangé ou non dans un ensemble (U7), raccourci par son bout libre :
    aucune pièce ne bouge, mais les assemblages recopiés (et l'ensemble) sont à remettre à jour :
    panneau, jamais écrit sans le montrer."""
    sketch, _bar, _rail, _repetition = build_rail(document, count=3, follow=follow)
    repair.settle_references(document)
    redraw(sketch, 10.0, 0.0, HEIGHT, 20.0)
    document.recompute()
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    (group_plan,) = plan.groups
    assert not group_plan.steps and group_plan.repeats
    assert not check.compensation_only(plan)


def test_pas_de_compensation_seule_avec_assemblages_ou_vide(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson)
    plan = repair.plan_repair(check.modified_parts(document.Objects))
    assert plan.groups and not check.compensation_only(plan)
    assert not check.compensation_only(repair.plan_repair([]))


# --- Résumé de la pièce modifiée ------------------------------------------------------------


def test_resume_cote_droit(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson)
    plan = repair.plan_repair([caisson.parts["T"]])
    mm = App.Units.Quantity(10, App.Units.Length).UserString
    assert lines(plan) == [(f"« T » : longueur +{mm} (côté droit)", "")]


def test_resume_cote_gauche(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, low=10.0, high=0.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    (text, copies) = lines(plan)[0]
    assert text.endswith("(côté gauche)") and "longueur +" in text and not copies


def test_resume_raccourci(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    stretch(caisson, high=-10.0)
    (text, _copies) = lines(repair.plan_repair([caisson.parts["T"]]))[0]
    assert "longueur -" in text and text.endswith("(côté droit)")


def test_resume_dessin_deplace(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    redraw(caisson.sketches["T"], 10.0, 0.0, SPAN + 10.0, WIDTH)  # même longueur, décalé de 10
    (text, _copies) = lines(repair.plan_repair([caisson.parts["T"]]))[0]
    assert "dessin déplacé de" in text and "côté droit" in text


def test_resume_copies_de_repetition(document: Any) -> None:
    sketch, bar, _rail, _repetition = build_rail(document, count=3)
    redraw(sketch, 0.0, 0.0, 380.0, 20.0)  # raccourci de 20 mm
    (text, copies) = lines(repair.plan_repair([bar]))[0]
    assert text.startswith("« B » : longueur -")
    assert copies == "et ses 3 copies"


# --- Référence initialisée au contrôle (sans panneau) -----------------------------------------


def clear_reference(part: Any) -> None:
    """Fichier ancien : la pièce n'a pas encore de référence de son dessin."""
    part.SourceBounds = []
    assert reference.reference_state(part) is None


def test_reference_absente_initialisee_puis_dessin_modifie_propose(document: Any) -> None:
    document.UndoMode = 1
    caisson = build_caisson(document, shaped="T")
    tablette = caisson.parts["T"]
    clear_reference(tablette)
    document.clearUndos()
    assert repair.settle_references(document) == 1  # premier contrôle : référence au dessin
    assert document.UndoNames == ["Initialiser les références"]
    assert not reference.is_modified(tablette)
    stretch(caisson)  # le dessin change ensuite
    assert check.modified_parts(document.Objects) == [tablette]
    assert repair.plan_repair([tablette]).actions  # la réparation est proposée


def test_reference_absente_jamais_initialisee_masque_le_dessin_modifie(document: Any) -> None:
    """Sans contrôle d'initialisation, le dessin modifié n'est vu comme modifié par personne."""
    caisson = build_caisson(document, shaped="T")
    clear_reference(caisson.parts["T"])
    stretch(caisson)
    assert check.modified_parts(document.Objects) == []


def test_rien_a_initialiser_n_ouvre_aucune_transaction(document: Any) -> None:
    document.UndoMode = 1
    build_caisson(document, shaped="T")
    document.clearUndos()
    assert repair.settle_references(document) == 0
    assert document.UndoNames == []


def test_reference_recalee_au_controle_apres_un_quart_de_tour(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    tablette = caisson.parts["T"]
    rotation = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90.0))
    tablette.SourceAxes = tablette.SourceAxes.multiply(rotation)
    document.recompute()
    assert reference.has_stale_axes(tablette)
    assert repair.settle_references(document) == 1
    assert not reference.has_stale_axes(tablette)
    assert not reference.is_modified(tablette)


def test_pieces_a_recalculer_ne_sont_pas_initialisees(document: Any) -> None:
    caisson = build_caisson(document, shaped="T")
    tablette = caisson.parts["T"]
    clear_reference(tablette)
    tablette.touch()
    assert repair.settle_references(document) == 0
    document.recompute()
    assert repair.settle_references(document) == 1
