# SPDX-License-Identifier: LGPL-2.1-or-later
"""``kind_problem`` (menu « Assembler… ») dans le document : types possibles ou grisés, sans rien
créer ni modifier."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.integration.types_assemblages import wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
availability = importlib.import_module("freecad.menuiserie.features.joints.availability")
feasible = importlib.import_module("freecad.menuiserie.features.joints.feasible")
api = importlib.import_module("freecad.menuiserie.api")


def at(x: float, y: float, z: float) -> Any:
    """Placement translaté en (x, y, z) : le triplet de ``wood`` est (x, y, angle autour de Z)."""
    return App.Placement(App.Vector(x, y, z), App.Rotation())


MENU_KINDS = (
    JointKind.MORTISE_TENON,
    JointKind.TONGUE_GROOVE,
    JointKind.RABBET,
    JointKind.DOWELS,
    JointKind.HALF_LAP,
    JointKind.DOVETAIL,
    JointKind.MITER,
    JointKind.LOOSE_TENON,
    JointKind.BISCUIT,
    JointKind.GLUE,
)


def problems(document: Any, host: Any, guest: Any) -> dict[JointKind, str | None]:
    """Raisons par type, en vérifiant que le document n'a pas changé."""
    before = [(obj.Name, obj.State) for obj in document.Objects]
    undos = list(document.UndoNames)
    found = {kind: availability.kind_problem(kind, host, guest) for kind in MENU_KINDS}
    assert [(obj.Name, obj.State) for obj in document.Objects] == before
    assert list(document.UndoNames) == undos
    return found


def test_chant_contre_face_colle_mais_pas_d_onglet(document: Any) -> None:
    face = wood(document, "Face", (600, 100, 22), at(0, 0, 0))
    edge = wood(document, "Chant", (600, 22, 60), at(0, 40, 22))
    document.recompute()
    found = problems(document, face, edge)
    assert found[JointKind.GLUE] is None
    assert found[JointKind.MITER]
    assert problems(document, edge, face)[JointKind.GLUE] is None


def test_pieces_qui_ne_se_touchent_pas_tout_est_impossible(document: Any) -> None:
    first = wood(document, "A", (600, 100, 22), at(0, 0, 0))
    second = wood(document, "B", (600, 100, 22), at(0, 0, 200))
    document.recompute()
    found = problems(document, first, second)
    assert all(found.values()), found


def test_piece_supprimee_message_sans_exception(document: Any) -> None:
    first = wood(document, "A", (600, 100, 22), at(0, 0, 0))
    second = wood(document, "B", (600, 100, 22), at(0, 0, 22))
    document.recompute()
    document.removeObject(second.Name)
    assert availability.kind_problem(JointKind.GLUE, first, second)
    assert availability.closing_ways(first, second) == ()


def creation_problem(document: Any, factory: str, host: Any, guest: Any) -> str | None:
    """Refus de la création réelle, dans une transaction abandonnée."""
    document.openTransaction("Essai")
    try:
        getattr(api, factory)(host, guest, check=feasible.feasible_joint)
    except ValueError as error:
        return str(error)
    finally:
        document.abortTransaction()
        document.recompute()
    return None


@pytest.mark.parametrize(
    ("kind", "factory"),
    [
        (JointKind.GLUE, "make_glue"),
        (JointKind.MITER, "make_miter"),
        (JointKind.DOWELS, "make_dowels"),
    ],
)
def test_meme_verdict_que_la_creation_reelle(document: Any, kind: JointKind, factory: str) -> None:
    document.UndoMode = 1
    host = wood(document, "Face", (600, 100, 22), at(0, 0, 0))
    guest = wood(document, "Chant", (600, 22, 60), at(0, 40, 22))
    document.recompute()
    expected = creation_problem(document, factory, host, guest)
    assert availability.kind_problem(kind, host, guest) == expected


def test_pieces_proches_collage_possible_apres_rapprochement(document: Any) -> None:
    lower = wood(document, "A", (400, 60, 22), at(0, 0, 0))
    upper = wood(document, "B", (400, 60, 22), at(0, 0, 0))
    upper.Placement = App.Placement(App.Vector(0, 0, 30), App.Rotation())
    document.recompute()
    assert problems(document, lower, upper)[JointKind.GLUE]
    ways = availability.closing_ways(lower, upper)
    assert ways == ("move", "grow")
    for how in ways:
        assert availability.fits_once_closed(JointKind.GLUE, lower, upper, (how,))
        assert not availability.fits_once_closed(JointKind.MITER, lower, upper, (how,))
    assert upper.Placement.Base.z == 30
    assert upper.Thickness.Value == 22
    api.close_gap(lower, upper, "grow")
    api.make_glue(lower, upper, check=feasible.feasible_joint)


def test_pieces_eloignees_aucun_rapprochement(document: Any) -> None:
    lower = wood(document, "A", (400, 60, 22), at(0, 0, 0))
    upper = wood(document, "B", (400, 60, 22), at(0, 0, 0))
    upper.Placement = App.Placement(App.Vector(0, 0, 222), App.Rotation())
    document.recompute()
    assert availability.closing_ways(lower, upper) == ()
    assert not availability.fits_once_closed(JointKind.GLUE, lower, upper, ())
