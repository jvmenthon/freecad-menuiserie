# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes libres d'un usinage dans un vrai document (lot C-b de l'issue #317, ADR 0088) :
propriété ``FreeDimensions`` en lecture seule, migration de la version 5 à la version 6, état
« entièrement contraint » ou « sous-contraint », cotes fixées par une expression, empreinte
toujours contrainte, et une pièce qui ne dépend jamais de cet état."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.test_usinages_empreinte import post_at
from tests.integration.test_usinages_esquisse import rectangle_sketch

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]


DESCRIPTION = api.Drilling(params=api.HoleParams(diameter=8.0))


def hole(blank: Any) -> Any:
    return api.make_drilling(blank, DESCRIPTION)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


def test_la_propriete_existe_vide_et_en_lecture_seule(document: Any, board: Any) -> None:
    drilling = hole(board(document))
    assert drilling.Version == 6
    assert drilling.getTypeIdOfProperty("FreeDimensions") == "App::PropertyStringList"
    assert drilling.getGroupOfProperty("FreeDimensions") == "Usinage"
    assert "ReadOnly" in drilling.getPropertyStatus("FreeDimensions")
    assert list(drilling.FreeDimensions) == []
    assert api.machining_constraint(drilling).fully


def test_usinage_de_version_5_migre_en_liste_vide(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank = board(document)
    drilling = hole(blank)
    volume = api.machined_part_of(blank).Shape.Volume
    drilling.removeProperty("FreeDimensions")
    drilling.Version = 5
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == 6
    assert "FreeDimensions" in restored.PropertiesList and list(restored.FreeDimensions) == []
    doc.recompute()
    assert api.machined_part_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume)
    assert not_broken(doc)


def test_cotes_libres_ecrites_relues_et_comptees(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank = board(document)
    drilling = hole(blank)
    volume = api.machined_part_of(blank).Shape.Volume
    api.set_machining(drilling, DESCRIPTION, free=["UOffset", "VOffset"])
    state = api.machining_constraint(drilling)
    assert state.free == ("UOffset", "VOffset") and state.count == 2 and not state.fully
    assert api.machined_part_of(blank).Shape.Volume == pytest.approx(volume)  # information seule
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    assert list(doc.getObject(names[1]).FreeDimensions) == ["UOffset", "VOffset"]


def test_une_expression_fixe_la_cote(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining(drilling, DESCRIPTION, free=["UOffset", "VOffset"])
    api.set_machining_relative(drilling, "UOffset", "1/3")
    assert api.machining_constraint(drilling).free == ("VOffset",)
    drilling.setExpression("VOffset", f"{blank.Name}.Width / 2")
    assert api.machining_constraint(drilling).fully


def test_une_cote_qui_ne_compte_pas_n_est_jamais_libre(document: Any, board: Any) -> None:
    drilling = hole(board(document))
    api.set_machining(drilling, DESCRIPTION, free=["ShapeRotation"])
    assert api.machining_constraint(drilling).fully


def test_l_empreinte_est_toujours_contrainte(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    footprint = api.make_footprint(blank, [post])
    assert api.machining_constraint(footprint).fully


def test_decoupe_par_esquisse_suit_l_etat_du_sketcher(document: Any, board: Any) -> None:
    blank = board(document)
    sketch = rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)  # cotée de part en part
    cut = api.make_sketch_cut(blank, sketch)
    assert sketch.FullyConstrained is True
    assert api.machining_constraint(cut).fully
    volume = api.machined_part_of(blank).Shape.Volume
    sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(10, 5, 0)))  # libre
    document.recompute()
    state = api.machining_constraint(cut)
    assert sketch.FullyConstrained is False
    assert state.sketch_loose and not state.fully and state.count == 0
    assert api.machined_part_of(blank).Shape.Volume == pytest.approx(volume)  # information seule


def test_couleur_entierement_contraint_du_sketcher_lisible() -> None:
    style = pytest.importorskip("freecad.menuiserie.gui.constraint_style")
    assert len(style.fully_constrained_color()) == 3
    assert all(0.0 <= part <= 1.0 for part in style.fully_constrained_color())
