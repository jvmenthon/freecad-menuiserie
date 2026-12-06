# SPDX-License-Identifier: LGPL-2.1-or-later
"""Source d'une pièce en bois en lien global (ADR 0076) : l'atelier range la source avec la pièce
quand elle entre dans un ensemble ou en sort, sauf si une autre pièce en bois restée là la lie ;
migration du lien local d'un ancien document."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.integration.cadre import stale_or_invalid
from tests.integration.pieces_galbees import curved_rail
from tests.integration.test_piece_en_bois import box

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")
container = importlib.import_module("freecad.menuiserie.features.furniture_container")
schema = importlib.import_module("freecad.menuiserie.features.schema")
shaped_schema = importlib.import_module("freecad.menuiserie.features.shaped_part_schema")
is_furniture = importlib.import_module("freecad.menuiserie.features.furniture").is_furniture

SIZE = (200.0, 100.0, 50.0)


def shaped_box(doc: Any, mark: str = "Pied") -> Any:
    part = api.make_shaped_part(box(doc, SIZE, f"Boite{mark}"), mark=mark)
    doc.recompute()
    return part


def one_copy(doc: Any, part: Any) -> Any:
    rep = api.make_repeat([part], api.RepeatParams(count=1, axis="X", step=400.0))
    doc.recompute()
    (copy,) = repeat.copies_of(rep)
    return copy


def test_fonction_d_un_corps_le_corps_suit_la_piece(document: Any) -> None:
    body = curved_rail(document)
    part = api.make_shaped_part(body.Tip, mark="Galbe")
    document.recompute()
    furniture, _ = api.make_furniture([part], "Banc")
    document.recompute()
    std = container.std_part_of(furniture)
    assert body.getParentGeoFeatureGroup() == std  # le corps entier, pas la fonction seule
    assert container.own_std_part(furniture) == std  # le corps n'empêche pas de le tourner
    api.remove_from_furniture([part])
    document.recompute()
    assert part.getParentGeoFeatureGroup() is None
    assert body.getParentGeoFeatureGroup() is None
    assert stale_or_invalid(document) == []


def test_original_et_copie_ranges_ensemble_emmenent_la_source(document: Any) -> None:
    pied = shaped_box(document)
    copy = one_copy(document, pied)
    furniture, _ = api.make_furniture([pied, copy], "Table")
    document.recompute()
    assert pied.Source.getParentGeoFeatureGroup() == container.std_part_of(furniture)
    assert stale_or_invalid(document) == []


def test_original_range_seul_copie_restee_dehors_la_source_reste(document: Any) -> None:
    pied = shaped_box(document)
    copy = one_copy(document, pied)
    api.make_furniture([pied], "Table")
    document.recompute()
    assert copy.getParentGeoFeatureGroup() is None
    assert pied.Source.getParentGeoFeatureGroup() is None  # la copie restée là la lie encore
    assert stale_or_invalid(document) == []


def test_ensemble_copie_supprime_la_source_de_l_original_reste(document: Any) -> None:
    pied = shaped_box(document)
    planche = api.make_wood_part(600, 400, 18, "chene", mark="Plateau", doc=document)
    document.recompute()
    furniture, _ = api.make_furniture([planche, pied], "Table")
    document.recompute()
    rep = api.make_repeat([furniture], api.RepeatParams(count=1, axis="X", step=900.0))
    document.recompute()
    copies = [c for c in repeat.copies_of(rep) if is_furniture(c)]
    api.delete_furniture(copies)
    document.recompute()
    assert pied.Source is not None and document.getObject(pied.Source.Name) is not None
    assert pied.Source.getParentGeoFeatureGroup() == container.std_part_of(furniture)
    assert stale_or_invalid(document) == []


def test_globalize_links_garde_expression_et_lien_vide(document: Any) -> None:
    holder = document.addObject("App::FeaturePython", "Porteur")
    target = document.addObject("App::FeaturePython", "Cible")
    (spec,) = [s for s in shaped_schema.PROPERTIES if s.name == "Source"]
    holder.addProperty("App::PropertyLink", "Source", "Forme")
    holder.addProperty("App::PropertyLink", "Vide", "Forme")
    holder.Source = target
    holder.setExpression("Source", "Cible")
    empty = schema.PropertySpec("Vide", "App::PropertyLinkGlobal", "Forme", "")
    done = schema.globalize_links(holder, [spec, empty])
    assert done == ["Source", "Vide"]
    assert holder.getTypeIdOfProperty("Source") == "App::PropertyLinkGlobal"
    assert holder.Source == target and holder.Vide is None
    assert dict(holder.ExpressionEngine).get("Source") == "Cible"
    assert schema.globalize_links(holder, [spec, empty]) == []  # déjà global : rien à faire
