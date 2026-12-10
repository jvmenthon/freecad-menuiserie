# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille initiale d'une nouvelle pièce limitée par la collision, dans FreeCAD : la pièce
s'arrête à la planche qu'elle rencontre, même si elle touche déjà une pièce au départ."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Vec3

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")
picked = pytest.importorskip("freecad.menuiserie.features.picked")
perpendicular = pytest.importorskip("freecad.menuiserie.features.perpendicular")
placement_module = pytest.importorskip("freecad.menuiserie.features.placement")
geometry = pytest.importorskip("freecad.menuiserie.features.snap_geometry")
size_limit = pytest.importorskip("freecad.menuiserie.features.size_limit")
targets = pytest.importorskip("freecad.menuiserie.features.snap_targets")
wood_part = pytest.importorskip("freecad.menuiserie.features.wood_part")

ABOVE = Vec3(0, 0, 1)


def top_face_name(obj: Any) -> str:
    shape = geometry.global_shape(obj)
    index = max(range(len(shape.Faces)), key=lambda i: shape.Faces[i].CenterOfMass.z)
    return f"Face{index + 1}"


def created_on_top(document: Any, owner: Any, click: Vec3) -> Any:
    """Pièce créée contre la face du dessus de ``owner`` au clic, taille limitée comme à
    l'ouverture du panneau."""
    element = picked.PickedElement(owner, top_face_name(owner), click)
    start = perpendicular.perpendicular_start(targets.read_targets([element], ABOVE))
    assert start is not None
    part = api.make_wood_part(width=start.width, thickness=start.thickness, doc=document)
    session = targets.new_session(start.reading, wood_part.dimensions_of(part), start.orientation)
    placement_module.snap_part(part, session)
    document.recompute()
    size_limit.limit_initial_size(part, session)
    document.recompute()
    return part


@pytest.fixture
def shelves(document: Any) -> tuple[Any, Any]:
    """Planche du bas (dessus à z = 25) et planche du haut (de z = 375 à 400), 800 x 300 x 25."""
    low = api.make_wood_part(800, 300, 25, doc=document)
    high = api.make_wood_part(800, 300, 25, doc=document)
    high.Placement = App.Placement(App.Vector(0, 0, 375), App.Rotation())
    document.recompute()
    return low, high


def test_s_arrete_sous_la_planche_du_haut(document: Any, shelves: tuple[Any, Any]) -> None:
    low, _high = shelves
    part = created_on_top(document, low, Vec3(10, 150, 25))
    assert wood_part.dimensions_of(part).length == pytest.approx(350)


def test_montant_deja_en_place_n_empeche_pas_l_arret(
    document: Any, shelves: tuple[Any, Any]
) -> None:
    """Un montant occupe déjà l'endroit du départ : la pièce ne garde pas sa longueur par défaut,
    elle s'arrête quand même sous la planche du haut."""
    low, _high = shelves
    upright = api.make_wood_part(350, 300, 25, doc=document)
    upright.Placement = App.Placement(App.Vector(25, 0, 25), App.Rotation(App.Vector(0, 1, 0), -90))
    document.recompute()
    assert geometry.global_shape(upright).BoundBox.ZMax == pytest.approx(375)
    part = created_on_top(document, low, Vec3(10, 150, 25))
    assert wood_part.dimensions_of(part).length == pytest.approx(350)


def test_largeur_garde_la_longueur_du_chant(document: Any, shelves: tuple[Any, Any]) -> None:
    """Un montant voisin (y de 200 à 300) gêne la largeur : la largeur reste la longueur du chant
    (300 mm), seule la longueur est limitée, sous la planche du haut."""
    low, _high = shelves
    upright = api.make_wood_part(350, 100, 25, doc=document)
    upright.Placement = App.Placement(
        App.Vector(25, 200, 25), App.Rotation(App.Vector(0, 1, 0), -90)
    )
    document.recompute()
    part = created_on_top(document, low, Vec3(10, 150, 25))
    dimensions = wood_part.dimensions_of(part)
    assert dimensions.width == pytest.approx(300)
    assert dimensions.length == pytest.approx(350)


def test_session_perpendiculaire_section_fixee(document: Any, shelves: tuple[Any, Any]) -> None:
    """La session d'une pièce perpendiculaire fige la section ; sans orientation imposée, non."""
    low, _high = shelves
    element = picked.PickedElement(low, top_face_name(low), Vec3(10, 150, 25))
    reading = targets.read_targets([element], ABOVE)
    start = perpendicular.perpendicular_start(reading)
    assert start is not None
    dims = wood_part.dimensions_of(low)
    assert targets.new_session(start.reading, dims, start.orientation).section_fixed
    assert not targets.new_session(reading, dims).section_fixed
