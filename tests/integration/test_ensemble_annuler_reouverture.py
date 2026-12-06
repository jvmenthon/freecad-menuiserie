# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ensemble : Ctrl+Z / Ctrl+Y, réouverture et sous-sous-ensemble (mineur e14, ADR 0038).

Ctrl+Z puis Ctrl+Y de la création d'un ensemble (son Std Part compris) et d'un geste (déplacement,
rotation) ; réouverture d'un document dont le sous-ensemble est déplacé ou tourné ; taille et
rotation d'un sous-sous-ensemble.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.bureau import Bureau, build_parts
from tests.integration.cadre import stale_or_invalid
from tests.integration.test_ensemble_membres import caisson
from tests.integration.test_ensemble_souris_ecriture import pull
from tests.integration.test_ensemble_souris_sous_ensemble import desk_with_drawer
from tests.integration.test_ensemble_std_part import geometry

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
drag = importlib.import_module("freecad.menuiserie.features.furniture_drag")
container = importlib.import_module("freecad.menuiserie.features.furniture_container")
furniture_module = importlib.import_module("freecad.menuiserie.features.furniture")
geometry_vec = importlib.import_module("freecad.menuiserie.core.geometry").Vec3

Reopen = Callable[[Any], Any]
CREATE = "Créer l'ensemble"
MOVE = "Déplacer l'ensemble"
TURN = "Tourner l'ensemble"


def furnitures(doc: Any) -> list[Any]:
    return [obj for obj in doc.Objects if furniture_module.is_furniture(obj)]


def std_parts(doc: Any) -> list[Any]:
    return [obj for obj in doc.Objects if obj.TypeId == "App::Part"]


def yaw(placement: Any) -> float:
    return float(placement.Rotation.getYawPitchRoll()[0])


def transacted(doc: Any, name: str, action: Callable[[], object]) -> None:
    """``action`` dans une transaction (une entrée d'annulation), puis recalcul."""
    doc.openTransaction(name)
    action()
    doc.commitTransaction()
    doc.recompute()


# --- Ctrl+Z / Ctrl+Y de la création (ensemble et Std Part) -------------------------------------


def test_annuler_et_retablir_la_creation_de_l_ensemble(document: Any) -> None:
    desk = build_parts(document)
    document.UndoMode = 1
    document.clearUndos()
    before = geometry(document)
    transacted(
        document, CREATE, lambda: api.make_furniture(list(desk.parts.values()), label="Bureau")
    )
    created = geometry(document)
    assert len(furnitures(document)) == 1 and len(std_parts(document)) == 1
    assert created == before  # rien ne bouge à l'écran
    document.undo()
    document.recompute()
    assert furnitures(document) == [] and std_parts(document) == []  # ni ensemble ni Std Part
    assert geometry(document) == before
    assert stale_or_invalid(document) == []
    document.redo()
    document.recompute()
    [furniture] = furnitures(document)
    [std] = std_parts(document)
    assert container.std_part_of(furniture) == std
    assert all(document.getObject(p.Name).Furniture == furniture for p in desk.parts.values())
    assert geometry(document) == created
    assert stale_or_invalid(document) == []
    furniture.Depth = 800  # les liaisons rétablies suivent encore
    document.recompute()
    assert stale_or_invalid(document) == []


# --- Ctrl+Z / Ctrl+Y d'un geste ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "gesture", "read", "start", "end"),
    [
        (
            MOVE,
            lambda f: api.move_furniture(f, (100.0, 0.0, 0.0)),
            lambda s: s.Placement.Base.x,
            0,
            100,
        ),
        (
            TURN,
            lambda f: api.rotate_furniture(f, (0.0, 0.0, 90.0)),
            lambda s: yaw(s.Placement),
            0,
            90,
        ),
    ],
    ids=["deplacement", "rotation"],
)
def test_annuler_et_retablir_un_geste(
    bureau: Bureau,
    name: str,
    gesture: Callable[[Any], object],
    read: Callable[[Any], float],
    start: float,
    end: float,
) -> None:
    doc, furniture = bureau.doc, bureau.furniture
    std = container.std_part_of(furniture)
    doc.UndoMode = 1
    doc.clearUndos()
    before = geometry(doc)
    transacted(doc, name, lambda: gesture(furniture))
    assert read(std) == pytest.approx(end)
    moved = geometry(doc)
    assert moved != before
    doc.undo()
    doc.recompute()
    assert read(std) == pytest.approx(start)
    assert geometry(doc) == before
    assert stale_or_invalid(doc) == []
    doc.redo()
    doc.recompute()
    assert read(std) == pytest.approx(end)
    assert geometry(doc) == moved
    assert stale_or_invalid(doc) == []


# --- Réouverture : sous-ensemble déplacé ou tourné ---------------------------------------------


def test_reouverture_d_un_sous_ensemble_deplace_et_tourne(document: Any, rouvrir: Reopen) -> None:
    furniture, sub, std = desk_with_drawer(document)
    # Un sous-ensemble relié à son parent se déplace et se tourne à la souris : l'API refuse de
    # tourner un Std Part piloté par la liaison (``rotate_furniture`` renvoie faux).
    memento = drag.begin_furniture_drag(sub)
    assert drag.move_furniture_by(memento, geometry_vec(0, 0, 30))
    assert drag.rotate_furniture_by(memento, 2, 90)
    drag.end_furniture_drag(memento)
    document.recompute()
    assert stale_or_invalid(document) == []
    placement, shape = App.Placement(std.Placement), geometry(document)
    names = (furniture.Name, sub.Name, std.Name)
    doc = rouvrir(document)
    doc.recompute()
    furniture, sub, std = (doc.getObject(name) for name in names)
    assert stale_or_invalid(doc) == []
    assert std.Placement.isSame(placement, 1e-6)
    assert yaw(std.Placement) == pytest.approx(90)
    assert geometry(doc) == shape
    furniture.Depth = 800  # le sous-ensemble tourné suit encore son parent, sans se redresser
    doc.recompute()
    assert stale_or_invalid(doc) == []
    assert yaw(std.Placement) == pytest.approx(90)


# --- Sous-sous-ensemble : taille et rotation ---------------------------------------------------


def shelf_in_drawer(document: Any) -> tuple[Any, Any]:
    """Bureau, caisson (sous-ensemble) et, dans le caisson, un sous-sous-ensemble formé de son
    dessous ``CB`` ; renvoie le bureau et ce sous-sous-ensemble."""
    desk = build_parts(document)
    sub, parts = caisson(document)
    furniture, _ = api.make_furniture([desk.parts[m] for m in ("P", "JG", "JD")] + [sub], "Bureau")
    shelf, _ = api.make_furniture([parts["CB"]], label="Tablette")
    assert shelf.Furniture == sub
    return furniture, shelf


def test_taille_d_un_sous_sous_ensemble(document: Any) -> None:
    furniture, shelf = shelf_in_drawer(document)
    width = shelf.Width.Value
    memento = drag.begin_furniture_drag(shelf)
    assert pull(memento, 0, True, -10).reached  # la face de fin recule de 10 mm
    assert shelf.Width.Value == pytest.approx(width - 10)
    drag.end_furniture_drag(memento)
    assert stale_or_invalid(document) == []
    assert shelf.Width.Value == pytest.approx(width - 10)
    furniture.Depth = 800  # les ensembles englobants se recalculent sans casser la tablette
    document.recompute()
    assert stale_or_invalid(document) == []


def test_rotation_d_un_sous_sous_ensemble(document: Any) -> None:
    furniture, shelf = shelf_in_drawer(document)
    std = container.std_part_of(shelf)
    memento = drag.begin_furniture_drag(shelf)
    assert drag.rotate_furniture_by(memento, 2, 90)
    drag.end_furniture_drag(memento)
    assert stale_or_invalid(document) == []
    assert yaw(std.Placement) == pytest.approx(90)
    furniture.Width = 1400
    document.recompute()
    assert stale_or_invalid(document) == []
    assert yaw(std.Placement) == pytest.approx(90)
