# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages d'un ensemble répété (ADR 0074, lot RA-d) : l'ensemble copie et celui
que sa copie lit restent bloqués (ADR 0065 points 3 et 6), « Dissocier la répétition » et
« Libérer aussi cet ensemble » relancent la résolution."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_invalide
from tests.integration.aides_reparation import SPAN, Caisson, build_caisson
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")
bindings = importlib.import_module("freecad.menuiserie.features.furniture_bindings")
is_furniture = importlib.import_module("freecad.menuiserie.features.furniture").is_furniture


def invalid(doc: Any) -> list[str]:
    return [obj.Name for obj in doc.Objects if objet_invalide(obj)]


def build_pair(doc: Any) -> tuple[Caisson, Any, Any]:
    """Tablette convertie T entre deux joues : la joue gauche G est rangée seule dans un ensemble,
    répété une fois sur X (la copie G' est à la place de la joue droite, assemblée à T par la
    copie de l'assemblage). Renvoie le caisson (sans D), la répétition et G'."""
    caisson = build_caisson(doc, shaped="T", joints=False)
    doc.removeObject(caisson.parts.pop("D").Name)
    for mark in "SF":
        doc.removeObject(caisson.parts.pop(mark).Name)
    api.make_mortise_tenon(caisson.parts["G"], caisson.parts["T"])
    doc.recompute()
    furniture, _ = api.make_furniture([caisson.parts["G"]], label="Joue")
    repetition = api.make_repeat([furniture], api.RepeatParams(count=1, step=340.0, axis="X"))
    doc.recompute()
    (copy,) = [obj for obj in repeat.copies_of(repetition) if not is_furniture(obj)]
    return caisson, repetition, copy


def redraw_t(caisson: Caisson, left: float = 0.0, right: float = 0.0) -> None:
    redraw(caisson.sketches["T"], left, 0.0, SPAN + right, 120.0)


def by_cause(plan: Any, cause: Any) -> list[Any]:
    return [c for c in plan.conflicts if c.cause is cause]


def test_ensemble_copie_reste_bloque_avec_la_solution_dissocier(document: Any) -> None:
    caisson, repetition, copy = build_pair(document)
    assert not invalid(document) and repeat.is_copy(copy)
    redraw_t(caisson, right=10.0)  # la joue copie G' devrait suivre
    plan = repair.plan_repair([caisson.parts["T"]])
    assert not plan.furnitures  # ni la copie ni l'ensemble que sa copie lit
    (conflict,) = by_cause(plan, model.Cause.COPY)
    assert conflict.parts == (copy.Name,)
    assert conflict.solutions == (model.SolutionKind.LEAVE, model.SolutionKind.DISSOCIATE)
    outcome = repair.apply_repair(plan)  # « laisser défait » : rien ne bouge
    assert copy.getGlobalPlacement().Base.x == pytest.approx(340.0)
    assert [c.cause for c in outcome.conflicts] == [model.Cause.COPY]
    assert document.getObject(repetition.Name) is not None


def test_dissocier_la_repetition_relance_la_resolution(document: Any) -> None:
    caisson, repetition, copy = build_pair(document)
    name = repetition.Name
    redraw_t(caisson, right=10.0)
    plan = repair.plan_repair([caisson.parts["T"]])
    conflict = by_cause(plan, model.Cause.COPY)[0]
    outcome = repair.apply_repair(plan, {conflict.subject: model.SolutionKind.DISSOCIATE})
    assert outcome.applied and not outcome.conflicts
    assert document.getObject(name) is None  # ADR 0067 : la répétition est supprimée
    assert not repeat.is_copy(copy)
    assert copy.getGlobalPlacement().Base.x == pytest.approx(350.0)  # elle suit T
    assert caisson.parts["T"].Length.Value == pytest.approx(SPAN + 10.0)
    assert bindings.workshop_expressions(copy)  # son ensemble est relié
    assert not invalid(document)


def test_membre_d_un_ensemble_lu_par_sa_copie_libere_au_choix(document: Any) -> None:
    caisson, repetition, _ = build_pair(document)
    redraw_t(caisson, left=-10.0)  # la joue G devrait reculer
    plan = repair.plan_repair([caisson.parts["T"]])
    assert not plan.furnitures
    (conflict,) = by_cause(plan, model.Cause.MEMBER)
    assert conflict.parts == (caisson.parts["G"].Name,)
    assert model.SolutionKind.RELEASE_FURNITURE in conflict.solutions
    outcome = repair.apply_repair(plan, {conflict.subject: model.SolutionKind.RELEASE_FURNITURE})
    assert outcome.applied and not outcome.conflicts
    assert caisson.parts["G"].getGlobalPlacement().Base.x == pytest.approx(-10.0)
    assert bindings.workshop_expressions(caisson.parts["G"])  # relié d'après la géométrie
    assert document.getObject(repetition.Name) is not None
    assert not invalid(document)
