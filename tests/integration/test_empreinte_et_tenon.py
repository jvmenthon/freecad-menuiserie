# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fichier de jv du 2026-12-10 (« bug-empreinte et tenon ») : planche A de 800 x 200 x 22 dont le
bout est traversé par une barre B de 59 x 22 debout ; empreinte de B dans A, puis tenon-mortaise
(tenon au bout de A, mortaise dans B). A ne perd que la partie dans B, et garde son tenon."""

from __future__ import annotations

from typing import Any

import pytest

from tests.etat_objets import objet_casse, raison_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BAR_WIDTH = 59.0


def bar(document: Any) -> Any:
    """Barre B debout (longueur selon Z), x de 0 à 22, y de 0 à 59 : elle traverse le bout de A."""
    part = api.make_wood_part(800.0, BAR_WIDTH, THICKNESS, "chene", doc=document)
    part.Placement = App.Placement(
        App.Vector(THICKNESS, 0.0, -78.18), App.Rotation(App.Vector(0, -1, 0), 90.0)
    )
    document.recompute()
    return part


def is_wood(part: Any, x: float, y: float, z: float = THICKNESS / 2) -> bool:
    shape = api.machined_part_of(part).Shape
    return bool(shape.isInside(App.Vector(x, y, z), 1e-6, True))


def test_la_planche_garde_sa_matiere_a_cote_de_la_barre_et_son_tenon(
    document: Any, board: Any
) -> None:
    plank = board(document)
    post = bar(document)
    api.make_footprint(plank, [post])
    api.make_mortise_tenon(post, plank)
    document.recompute()
    broken = {o.Label: raison_casse(o) for o in document.Objects if objet_casse(o)}
    assert not broken, broken
    for y in (80.0, 120.0, 190.0):  # à côté de la barre : la planche est entière
        assert is_wood(plank, 11.0, y), f"matière perdue à côté de la barre (y = {y})"
    assert not is_wood(plank, 2.0, 5.0), "empreinte de la barre"
    assert is_wood(plank, 15.0, BAR_WIDTH / 2), "tenon effacé par l'empreinte"
    machined = api.machined_part_of(plank)
    assert machined.Shape.Volume > LENGTH * WIDTH * THICKNESS - 23.0 * 60.0 * THICKNESS
