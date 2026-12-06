# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages et les ensembles (ADR 0074, lot RA-d, cas U7 de
``docs/specs/reparer-les-assemblages.md``) : ensembles libérés puis reliés, boîtes recalées
(ADR 0065), ensemble copie ou piloté par une formule bloqué, ensemble impossible à relier."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_invalide
from tests.integration.aides_reparation_ensembles import SPAN, build_desk
from tests.integration.test_reference_encombrement import redraw

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repair = importlib.import_module("freecad.menuiserie.features.joint_repair")
model = importlib.import_module("freecad.menuiserie.features.joint_repair_model")
bindings = importlib.import_module("freecad.menuiserie.features.furniture_bindings")


def invalid(doc: Any) -> list[str]:
    return [obj.Name for obj in doc.Objects if objet_invalide(obj)]


def global_x(part: Any) -> float:
    return float(part.getGlobalPlacement().Base.x)


def stretch_right(desk: Any, by: float = 10.0) -> None:
    redraw(desk.caisson.sketches["T"], 0.0, 0.0, SPAN + by, 120.0)


# --- U7 : membre converti d'un caisson, panneau membre du parent -----------------------------


def test_u7_deux_ensembles_liberes_boites_recalees_membres_relies(document: Any) -> None:
    desk = build_desk(document)
    assert not invalid(document)
    width_before = (desk.sub.Width.Value, desk.parent.Width.Value)
    stretch_right(desk)
    plan = repair.plan_repair([desk.caisson.parts["T"]])
    assert not plan.conflicts and not plan.choice_required
    assert {f.Name for f in plan.furnitures} == {desk.sub.Name, desk.parent.Name}
    outcome = api.repair_joints([desk.caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    parts = desk.caisson.parts
    assert global_x(parts["D"]) == pytest.approx(350.0)
    assert global_x(desk.panel) == pytest.approx(370.0)  # membre du parent : il suit sa joue
    assert parts["S"].Length.Value == pytest.approx(SPAN + 10.0)
    assert desk.sub.Width.Value == pytest.approx(width_before[0] + 10.0)  # boîtes recalées
    assert desk.parent.Width.Value == pytest.approx(width_before[1] + 10.0)
    for member in (*parts.values(), desk.panel):
        assert bindings.workshop_expressions(member)  # membres reliés
    before = {name: global_x(part) for name, part in parts.items()}
    document.recompute()
    assert {name: global_x(part) for name, part in parts.items()} == pytest.approx(before)
    assert not invalid(document)
    assert not api.repair_joints([parts["T"]]).actions


def test_u7_une_seule_annulation(document: Any) -> None:
    document.UndoMode = 1
    desk = build_desk(document)
    stretch_right(desk)
    before = document.UndoCount
    api.repair_joints([desk.caisson.parts["T"]], apply=True)
    assert document.UndoCount == before + 1
    document.undo()
    assert global_x(desk.caisson.parts["D"]) == pytest.approx(340.0)
    assert global_x(desk.panel) == pytest.approx(360.0)
    assert desk.sub.Width.Value == pytest.approx(360.0)


def test_u7_std_part_recale_assemblages_touches(
    document: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dessin allongé vers la gauche : la joue gauche recule, la boîte du caisson avance (son Std
    Part change de ``Placement`` au recalage) : ``touch_framed_joints`` est appelé pour lui."""
    from freecad.menuiserie.features import joint_repair_write as write

    desk = build_desk(document)
    touched: list[str] = []
    monkeypatch.setattr(write, "touch_framed_joints", lambda part: touched.append(part.Name))
    redraw(desk.caisson.sketches["T"], -10.0, 0.0, SPAN, 120.0)
    outcome = api.repair_joints([desk.caisson.parts["T"]], apply=True)
    assert outcome.applied and not outcome.conflicts
    std = desk.sub.getParentGeoFeatureGroup()
    assert std.Name in touched
    assert global_x(desk.caisson.parts["G"]) == pytest.approx(-10.0)
    assert global_x(desk.caisson.parts["D"]) == pytest.approx(340.0)
    assert not invalid(document)


def test_ensemble_impossible_a_relier_abandonne_la_transaction(
    document: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    document.UndoMode = 1
    desk = build_desk(document)
    stretch_right(desk)
    reframe = importlib.import_module("freecad.menuiserie.features.furniture_reframe")

    def refuse(_furniture: Any) -> Any:
        raise ValueError("cycle simulé")

    monkeypatch.setattr(reframe, "bind_furniture", refuse)
    parts = desk.caisson.parts
    recorded = {m: dict(bindings.workshop_expressions(p)) for m, p in parts.items()}
    with pytest.raises(ValueError, match="cycle simulé"):
        api.repair_joints([parts["T"]], apply=True)
    document.recompute()
    assert global_x(parts["D"]) == pytest.approx(340.0)  # rien n'est écrit
    assert parts["S"].Length.Value == pytest.approx(SPAN)
    assert {m: dict(bindings.workshop_expressions(p)) for m, p in parts.items()} == recorded
    assert repair.plan_repair([parts["T"]]).actions  # le dessin est toujours à réparer


# --- Plusieurs ensembles libres : ``blocker`` et ``FurnitureFreedom`` ------------------------


def test_blocker_accepte_plusieurs_ensembles_libres(document: Any) -> None:
    common = importlib.import_module("freecad.menuiserie.features.thickness_common")
    member = importlib.import_module("freecad.menuiserie.features.thickness_member")
    desk = build_desk(document)
    side, panel = desk.caisson.parts["G"], desk.panel
    for piece in (side, panel):
        reason = common.blocker(piece, ("Length",))
        assert reason is not None and "membre d'un ensemble" in reason
    freedom = member.FurnitureFreedom([desk.sub, desk.parent])  # liaisons mises de côté
    assert common.blocker(side, ("Length",), (desk.sub,)) is None
    assert "membre d'un ensemble" in (common.blocker(panel, ("Length",), (desk.sub,)) or "")
    assert common.blocker(panel, ("Length",), (desk.sub, desk.parent)) is None
    assert common.blocker(panel, ("Length",), [desk.parent]) is None
    assert common.blocker(side, ("Length",), ()) is not None
    freedom.cancel()


def test_furniture_freedom_met_de_cote_les_liaisons_de_plusieurs_ensembles(document: Any) -> None:
    member = importlib.import_module("freecad.menuiserie.features.thickness_member")
    desk = build_desk(document)
    members = [*desk.caisson.parts.values(), desk.panel]
    recorded = {p.Name: dict(bindings.workshop_expressions(p)) for p in members}
    freedom = member.FurnitureFreedom([desk.parent, desk.sub, desk.sub])
    assert [f.Name for f in freedom.furnitures] == sorted([desk.sub.Name, desk.parent.Name])
    assert not any(bindings.workshop_expressions(p) for p in members)
    freedom.cancel()
    assert {p.Name: dict(bindings.workshop_expressions(p)) for p in members} == recorded
    assert member.FurnitureFreedom([]).finish() == []
    again = member.FurnitureFreedom([desk.sub, desk.parent])
    assert again.finish() is not None  # le caisson, puis son parent
    assert all(bindings.workshop_expressions(p) for p in members)
    assert not invalid(document)


def test_distance_gardee_entre_membres_est_un_lien_avec_l_ecart_mesure(document: Any) -> None:
    """Un bloc sans assemblage, relié à la joue droite par une Distance gardée, la suit."""
    distance = importlib.import_module("freecad.menuiserie.features.distance")
    core = importlib.import_module("freecad.menuiserie.core.furniture")
    desk = build_desk(document)
    block = api.make_wood_part(40.0, 40.0, 20.0, "chene", mark="Q", doc=document)
    block.Placement = App.Placement(App.Vector(100, 40, 140), App.Rotation())
    desk.sub.getParentGeoFeatureGroup().addObject(block)  # le conteneur des autres membres
    document.recompute()
    api.add_to_furniture(desk.sub, [block])
    side = desk.caisson.parts["D"]
    gap = core.KeptGap(
        "Distance(nouvelle)", block.Name, True, side.Name, False, core.FurnitureAxis.WIDTH
    )
    kept = distance.create_distance(desk.sub, block, side, gap, 200.0)
    api.rebind_furniture(desk.sub)
    document.recompute()
    assert kept.Value.Value == pytest.approx(200.0) and not invalid(document)
    stretch_right(desk)
    plan = repair.plan_repair([desk.caisson.parts["T"]])
    assert {a.part for a in plan.actions} >= {block.Name, side.Name}
    assert not plan.conflicts
    assert api.repair_joints([desk.caisson.parts["T"]], apply=True).applied
    assert global_x(side) == pytest.approx(350.0)
    assert global_x(block) == pytest.approx(110.0)  # la distance gardée est restée de 200 mm
    assert block.Length.Value == pytest.approx(40.0)
    assert not invalid(document)
