# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes libres d'un usinage dans un vrai document (lot C-b de l'issue #317, ADR 0088) :
propriété ``FixedDimensions`` en lecture seule, migration de la version 5 à la version 6 (liste
vide : toutes les cotes libres), état « entièrement contraint » ou « sous-contraint », cotes fixées
par une valeur tapée, une expression ou une référence, libération par le cadenas, empreinte toujours
contrainte, et une pièce qui ne dépend jamais de cet état."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.test_usinages_empreinte import post_at as footprint_post
from tests.integration.test_usinages_esquisse import drawn_cut, rectangle_sketch
from tests.integration.test_usinages_references import post_at

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]


DESCRIPTION = api.Drilling(params=api.HoleParams(diameter=8.0))


def hole(blank: Any) -> Any:
    return api.make_drilling(blank, DESCRIPTION)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


def test_la_propriete_existe_vide_et_en_lecture_seule(document: Any, board: Any) -> None:
    drilling = hole(board(document))
    assert drilling.Version == 7
    assert drilling.getTypeIdOfProperty("FixedDimensions") == "App::PropertyStringList"
    assert drilling.getGroupOfProperty("FixedDimensions") == "Usinage"
    assert "ReadOnly" in drilling.getPropertyStatus("FixedDimensions")
    assert list(drilling.FixedDimensions) == []


def test_un_usinage_neuf_est_libre_sur_toutes_ses_cotes(document: Any, board: Any) -> None:
    state = api.machining_constraint(hole(board(document)))
    assert not state.fully and state.free == ("UOffset", "VOffset") and state.fixed == ()


def test_usinage_de_version_5_migre_en_liste_vide_toutes_cotes_libres(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank = board(document)
    drilling = hole(blank)
    volume = api.machined_part_of(blank).Shape.Volume
    drilling.removeProperty("FixedDimensions")
    drilling.Version = 5
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == 7
    assert "FixedDimensions" in restored.PropertiesList and list(restored.FixedDimensions) == []
    assert api.machining_constraint(restored).free == (
        "UOffset",
        "VOffset",
    )  # déplaçable à la souris
    doc.recompute()
    assert api.machined_part_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume)
    assert not_broken(doc)


def test_cotes_fixees_ecrites_relues_et_comptees(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank = board(document)
    drilling = hole(blank)
    volume = api.machined_part_of(blank).Shape.Volume
    api.set_machining(drilling, DESCRIPTION, fixed=["UOffset"])
    state = api.machining_constraint(drilling)
    assert state.fixed == ("UOffset",) and state.free == ("VOffset",) and not state.fully
    api.set_machining(drilling, DESCRIPTION, fixed=["UOffset", "VOffset"])
    assert api.machining_constraint(drilling).fully
    assert api.machined_part_of(blank).Shape.Volume == pytest.approx(volume)  # information seule
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    assert list(doc.getObject(names[1]).FixedDimensions) == ["UOffset", "VOffset"]


def test_une_expression_fixe_la_cote(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    assert api.machining_constraint(drilling).fixed == ("UOffset",)
    drilling.setExpression("VOffset", f"{blank.Name}.Width / 2")
    assert api.machining_constraint(drilling).fully


def test_une_reference_fixe_la_cote(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_reference(drilling, api.Slot.U, post_at(document, board, 100.0))
    assert api.machining_constraint(drilling).fixed == ("UOffset",)


def test_une_cote_qui_ne_compte_pas_n_est_jamais_fixee(document: Any, board: Any) -> None:
    drilling = hole(board(document))
    api.set_machining(drilling, DESCRIPTION, fixed=["ShapeRotation"])
    state = api.machining_constraint(drilling)
    assert state.fixed == () and state.free == ("UOffset", "VOffset")


def test_liberer_une_cote_tapee(document: Any, board: Any) -> None:
    drilling = hole(board(document))
    api.set_machining(drilling, DESCRIPTION, fixed=["UOffset", "VOffset"])
    api.release_machining_dimension(drilling, "UOffset")
    assert list(drilling.FixedDimensions) == ["VOffset"]
    assert api.machining_constraint(drilling).free == ("UOffset",)
    document.undo()  # une transaction à part : annulable
    assert list(drilling.FixedDimensions) == ["UOffset", "VOffset"]


def test_liberer_une_part_retire_l_expression_et_garde_la_valeur(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    drilling.FixedDimensions = ["UOffset"]  # comme le panneau, qui y met toute cote tapée
    value = drilling.UOffset.Value
    api.release_machining_dimension(drilling, ["UOffset"])
    assert api.machining_relative(drilling, "UOffset") is None
    assert not [name for name, _text in drilling.ExpressionEngine if name == ".UOffset"]
    assert drilling.UOffset.Value == pytest.approx(value) and value > 0
    assert api.machining_constraint(drilling).free == ("UOffset", "VOffset")


def test_liberer_une_cote_liee_a_une_autre_piece_est_refuse(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    post = post_at(document, board, 100.0)
    api.set_machining_reference(drilling, api.Slot.U, post)
    with pytest.raises(ValueError, match="détacher la référence"):
        api.release_machining_dimension(drilling, "UOffset")
    assert api.machining_reference(drilling, api.Slot.U) is not None
    assert api.machining_constraint(drilling).fixed == ("UOffset",)
    api.clear_machining_reference(drilling, api.Slot.U)  # détachée : libre
    assert api.machining_constraint(drilling).free == ("UOffset", "VOffset")


def test_l_empreinte_est_toujours_contrainte(document: Any, board: Any) -> None:
    blank, post = board(document), footprint_post(document, 100.0)
    footprint = api.make_footprint(blank, [post])
    assert api.machining_constraint(footprint).fully


def test_decoupe_par_esquisse_suit_l_etat_du_sketcher(document: Any, board: Any) -> None:
    blank = board(document)
    sketch = rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)  # cotée de part en part
    cut = drawn_cut(blank, sketch)
    assert sketch.FullyConstrained is True
    assert api.machining_constraint(cut).fully
    volume = api.machined_part_of(blank).Shape.Volume
    sketch.delConstraint(sketch.ConstraintCount - 1)  # une cote de moins : même dessin, libre
    document.recompute()
    state = api.machining_constraint(cut)
    assert sketch.FullyConstrained is False
    assert state.sketch_loose and not state.fully and state.count == 0
    assert api.machined_part_of(blank).Shape.Volume == pytest.approx(volume)  # information seule


def test_couleur_entierement_contraint_du_sketcher_lisible() -> None:
    style = pytest.importorskip("freecad.menuiserie.gui.constraint_style")
    assert len(style.fully_constrained_color()) == 3
    assert all(0.0 <= part <= 1.0 for part in style.fully_constrained_color())
