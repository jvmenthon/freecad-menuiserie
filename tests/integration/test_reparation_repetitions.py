# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages et les répétitions (ADR 0074, lot RA-d, cas U5 et U6 de
``docs/specs/reparer-les-assemblages.md``) : familles à pas fixe, assemblages recopiés remis à jour,
« Suivre le redimensionnement », dissocier."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest

from tests.etat_objets import objet_invalide
from tests.integration.aides_reparation import SPAN, build_caisson, sketch_piece
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")

STANDING = App.Rotation(App.Vector(0, 1, 0), -90)  # longueur selon +Z, épaisseur selon -X
HEIGHT = 400.0
STEP = 60.0


def invalid(doc: Any) -> list[str]:
    return [obj.Name for obj in doc.Objects if objet_invalide(obj)]


def build_rail(doc: Any, count: int = 6, *, follow: bool = False) -> tuple[Any, Any, Any, Any]:
    """Barreau converti (400 mm, selon Z) répété ``count`` fois tous les 60 mm sur X, assemblé par
    un tenon à la traverse qui le couvre : renvoie l'esquisse, le barreau, la traverse, la
    répétition. ``follow`` : les deux sont rangés dans un ensemble et le pas suit sa largeur
    (« Suivre le redimensionnement »)."""
    sketch, bar = sketch_piece(
        doc, "B", (HEIGHT, 20.0, 20.0), App.Placement(App.Vector(20, 0, 0), STANDING)
    )
    rail = api.make_wood_part(500.0, 20.0, 20.0, "chene", mark="R", doc=doc)
    rail.Placement = App.Placement(App.Vector(-10, 0, HEIGHT), App.Rotation())
    doc.recompute()
    api.make_mortise_tenon(rail, bar)
    doc.recompute()
    if follow:
        api.make_furniture([rail, bar], label="Grille")
    params = api.RepeatParams(count=count, step=STEP, axis="X", follow_resize=follow)
    repetition = api.make_repeat([bar], params)
    doc.recompute()
    return sketch, bar, rail, repetition


def copy_joints(rail: Any) -> list[Any]:
    return [j for j in rail.InList if "HostPart" in j.PropertiesList]


# --- U5 : barreau converti répété, son corps est raccourci ---------------------------------------


def test_u5_la_traverse_commune_descend_une_fois(document: Any) -> None:
    sketch, bar, rail, repetition = build_rail(document)
    assert len(repeat.copies_of(repetition)) == 6 and len(copy_joints(rail)) == 7
    assert not invalid(document)
    redraw(sketch, 0.0, 0.0, HEIGHT - 20.0, 20.0)  # raccourci de 20 mm par le haut
    plan = repair.plan_repair([bar])
    assert not plan.conflicts and not plan.choice_required
    assert [(a.part, a.kind.value) for a in plan.actions] == [(rail.Name, "move")]  # une seule fois
    outcome = api.repair_joints([bar], apply=True)
    assert outcome.applied and not outcome.conflicts
    assert rail.Placement.Base.z == pytest.approx(HEIGHT - 20.0)
    assert rail.Length.Value == pytest.approx(500.0)
    for piece in (bar, *repeat.copies_of(repetition)):
        assert piece.Length.Value == pytest.approx(HEIGHT - 20.0)
        assert piece.Placement.Base.z == pytest.approx(0.0)
    assert len(copy_joints(rail)) == 7  # assemblages recopiés à jour
    assert repetition.Step.Value == pytest.approx(STEP)  # pas fixe gardé
    assert [round(c.Placement.Base.x, 6) for c in repeat.copies_of(repetition)] == [
        pytest.approx(20.0 + STEP * rank) for rank in range(1, 7)
    ]
    assert not invalid(document)
    assert not api.repair_joints([bar]).actions  # référence acceptée


def test_u5_annuler_rend_tout(document: Any) -> None:
    document.UndoMode = 1
    sketch, bar, rail, _ = build_rail(document)
    redraw(sketch, 0.0, 0.0, HEIGHT - 20.0, 20.0)
    before = document.UndoCount
    api.repair_joints([bar], apply=True)
    assert document.UndoCount == before + 1
    document.undo()
    assert rail.Placement.Base.z == pytest.approx(HEIGHT)


# --- U6 : tablette répétée, assemblée à une joue convertie qui s'épaissit ------------------------


def thicken_side(caisson: Any, thickness: float = 28.0) -> None:
    caisson.parts["G"].ProfileThickness = thickness
    caisson.doc.recompute()


def test_u6_la_source_est_raccourcie_et_les_copies_suivent(document: Any) -> None:
    caisson = build_caisson(document, shaped="G")
    shelf = caisson.parts["T"]
    repetition = api.make_repeat([shelf], api.RepeatParams(count=2, step=25.0, axis="Z"))
    document.recompute()
    copies = repeat.copies_of(repetition)
    assert len(copies) == 2 and not invalid(document)
    thicken_side(caisson)
    plan = repair.plan_repair([caisson.parts["G"]], api.LoopPolicy.KEEP_OUTSIDE)
    assert not plan.conflicts
    assert copies[0].Name not in {a.part for a in plan.actions}  # seule la source est écrite
    keep = api.LoopPolicy.KEEP_OUTSIDE
    outcome = api.repair_joints([caisson.parts["G"]], policy=keep, apply=True)
    assert outcome.applied and not outcome.conflicts
    for piece in (shelf, *copies):
        assert piece.Placement.Base.x == pytest.approx(28.0)
        assert piece.Length.Value == pytest.approx(SPAN - 8.0)
    assert {"Length", "Placement.Base.x"} <= {p.lstrip(".") for p, _ in copies[0].ExpressionEngine}
    assert caisson.parts["D"].Placement.Base.x == pytest.approx(340.0)
    assert not invalid(document)


def test_u6_une_copie_assemblee_impose_l_ecart_a_sa_source(document: Any) -> None:
    """La copie seule est assemblée à la pièce modifiée, rien ne la tient à droite : bout libre
    (les liens de la copie à sa source ne sont pas des appuis), la source et la copie suivent la
    joue sans être raccourcies."""
    caisson = build_caisson(document, shaped="G", joints=False)
    shelf, side = caisson.parts["T"], caisson.parts["G"]
    repetition = api.make_repeat(
        [shelf], api.RepeatParams(count=1, step=25.0, axis="Z", copy_joints=False)
    )
    document.recompute()
    (copy,) = repeat.copies_of(repetition)
    api.make_mortise_tenon(side, copy)
    document.recompute()
    thicken_side(caisson)
    outcome = api.repair_joints([side], policy=api.LoopPolicy.KEEP_OUTSIDE, apply=True)
    assert outcome.applied and not outcome.conflicts
    assert shelf.Length.Value == pytest.approx(SPAN)
    assert copy.Length.Value == pytest.approx(SPAN)
    assert shelf.Placement.Base.x == pytest.approx(28.0)
    assert copy.Placement.Base.x == pytest.approx(28.0)
    assert not invalid(document)


# --- « Suivre le redimensionnement » : conflit, puis « Décocher » -----------------------------


def thicken_bar(bar: Any, thickness: float = 30.0) -> None:
    """Section plus épaisse selon X (l'axe de la répétition) : le pas suivrait la cote."""
    bar.ProfileThickness = thickness
    bar.Document.recompute()


def test_suivre_le_redimensionnement_est_un_conflit_avec_la_solution_decocher(
    document: Any,
) -> None:
    _, bar, _, repetition = build_rail(document, count=3, follow=True)
    assert repetition.FollowResize and not invalid(document)
    thicken_bar(bar)
    plan = repair.plan_repair([bar])
    follow = [c for c in plan.conflicts if c.cause is model.Cause.FOLLOW]
    assert follow and follow[0].parts == (bar.Name,)
    assert follow[0].solutions == (model.SolutionKind.LEAVE, model.SolutionKind.UNCHECK_FOLLOW)
    assert "Suivre le redimensionnement" in follow[0].text
    outcome = repair.apply_repair(plan)  # « laisser défait » : rien n'est écrit pour la famille
    assert [c.cause for c in outcome.conflicts if c.cause is model.Cause.FOLLOW]
    assert repetition.FollowResize


def test_axe_suivi_jamais_ecrit_avant_decocher() -> None:
    """Axe bloqué par « Suivre le redimensionnement » : ni déplacement ni allongement de la pièce
    sur cet axe (« Laisser défait »), ses autres axes restent écrits."""
    conflicts = importlib.import_module("freecad.menuiserie.features.joint_repair_conflicts")
    kit = importlib.import_module("freecad.menuiserie.kit.resolve")
    family = SimpleNamespace(silent=set(), followed={"S@X": "Repetition"})
    group = SimpleNamespace(parts=(), family=family, free=frozenset())
    steps = (kit.Move("S", (8.0, 0.0, 3.0)), kit.Resize("S", 0, -8.0), kit.Resize("S", 2, 4.0))
    blocked = kit.Conflict("S@X", kit.BLOCKED, "S", 0)
    assert conflicts.writable(group, steps, [blocked]) == (
        kit.Move("S", (0.0, 0.0, 3.0)),
        kit.Resize("S", 2, 4.0),
    )
    only_x = (kit.Move("S", (8.0, 0.0, 0.0)),)
    assert conflicts.writable(group, only_x, [blocked]) == ()


def test_decocher_retire_le_suivi_et_relance_la_resolution(document: Any) -> None:
    _, bar, rail, repetition = build_rail(document, count=3, follow=True)
    steps = repetition.Step.Value
    thicken_bar(bar)
    plan = repair.plan_repair([bar])
    conflict = next(c for c in plan.conflicts if c.cause is model.Cause.FOLLOW)
    outcome = repair.apply_repair(plan, {conflict.subject: model.SolutionKind.UNCHECK_FOLLOW})
    assert outcome.applied and not outcome.conflicts
    assert repetition.FollowResize is False
    assert not [path for path, _ in repetition.ExpressionEngine]  # pas redevenu fixe
    assert repetition.Step.Value == pytest.approx(steps)  # entraxe gardé
    for piece in (bar, *repeat.copies_of(repetition)):
        assert piece.Thickness.Value == pytest.approx(30.0)
    assert len(repeat.copies_of(repetition)) == 3
    assert rail.Placement.Base.z == pytest.approx(HEIGHT)
    assert not invalid(document)
    assert not api.repair_joints([bar]).actions


def test_chevauchement_des_copies_apres_reparation_est_un_conflit(document: Any) -> None:
    """Le pas fixe est gardé : une section plus épaisse que l'entraxe fait chevaucher les copies."""
    _, bar, _, repetition = build_rail(document, count=2)
    assert repetition.Step.Value == pytest.approx(STEP)
    thicken_bar(bar, 20.0 + STEP + 10.0)
    outcome = api.repair_joints([bar], apply=True)
    overlap = [c for c in outcome.conflicts if c.cause is model.Cause.OVERLAP]
    assert len(overlap) == 1 and overlap[0].parts == (bar.Name,)
    assert "se chevauchent" in overlap[0].text
    assert repetition.Step.Value == pytest.approx(STEP)  # l'entraxe n'est pas changé


def test_pas_de_conflit_quand_la_section_reste_sous_l_entraxe(document: Any) -> None:
    _, bar, _, _ = build_rail(document, count=2)
    thicken_bar(bar, STEP - 5.0)
    outcome = api.repair_joints([bar], apply=True)
    assert not [c for c in outcome.conflicts if c.cause is model.Cause.OVERLAP]
