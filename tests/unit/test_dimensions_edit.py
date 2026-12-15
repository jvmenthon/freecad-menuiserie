# SPDX-License-Identifier: LGPL-2.1-or-later
"""Éditeur des dimensions personnelles, partie sans Qt (``features/dimensions_edit``, ADR 0069)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from typing import Any

import pytest

from freecad.menuiserie.core.user_dimensions import DEFAULT_SHEETS, UserDimensions
from tests.unit.aides_freecad import simulated_freecad

DIMENSIONS = UserDimensions((("cp-bouleau", (30.0,)), ("mdf", (15.0, 27.0))), ((2800.0, 2070.0),))
NAMES = {"mdf": "MDF", "cp-bouleau": "Contreplaqué bouleau"}


@pytest.fixture
def edit(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.dimensions_edit")


def test_resume(edit: Any) -> None:
    assert edit.summary(DIMENSIONS) == "3 épaisseurs, 1 format"
    one = (("mdf", (12.0,)),)
    assert edit.summary(UserDimensions(one, ((2000.0, 1000.0), (2400.0, 1200.0)))) == (
        "1 épaisseur, 2 formats"
    )
    assert edit.summary(UserDimensions(one)) == "1 épaisseur, 0 format"
    assert edit.summary(UserDimensions()) == "aucune valeur personnelle"


def test_resume_traduit(edit: Any) -> None:
    def english(text: str) -> str:
        return {"{count} épaisseurs": "{count} thicknesses", "{count} format": "{count} sheet"}.get(
            text, text
        )

    assert edit.summary(DIMENSIONS, english) == "3 thicknesses, 1 sheet"


def test_valeurs_ecrites_pour_l_utilisateur(edit: Any) -> None:
    assert edit.format_mm(19.0) == "19"
    assert edit.format_mm(12.5) == "12,5"
    assert edit.format_sheet(2800.0, 2070.0) == "2800 x 2070"
    assert edit.describe(DIMENSIONS) == "cp-bouleau : 30 mm ; mdf : 15, 27 mm ; 2800 x 2070 mm"
    named = edit.describe(DIMENSIONS, names=NAMES)
    assert named == "Contreplaqué bouleau : 30 mm ; MDF : 15, 27 mm ; 2800 x 2070 mm"
    assert edit.describe(UserDimensions((("mdf", (15.0,)),)), names=NAMES) == "MDF : 15 mm"
    assert edit.describe(UserDimensions()) == "aucune"


def test_description_limitee_en_longueur(edit: Any) -> None:
    many = UserDimensions((("mdf", tuple(float(value) for value in range(1, 12))),))
    assert edit.describe(many) == "mdf : 1, 2, 3, 4, 5, 6, … mm"


def test_ligne_d_apercu_des_dimensions(edit: Any) -> None:
    current = UserDimensions((("mdf", (15.0, 27.0)),))
    row = edit.import_row(current, DIMENSIONS, names=NAMES)
    assert (row.key, row.group, row.label) == (
        "dimensions",
        "Épaisseurs et formats",
        "Épaisseurs et formats personnels",
    )
    assert (row.current, row.value) == ("MDF : 15, 27 mm", DIMENSIONS)
    assert row.imported == "Contreplaqué bouleau : 30 mm ; MDF : 15, 27 mm ; 2800 x 2070 mm"
    assert edit.import_row(DIMENSIONS, DIMENSIONS) is None  # rien à changer : pas de ligne


def test_materiaux_tries_par_nom(edit: Any) -> None:
    choices = edit.material_choices([("mdf", "MDF"), ("chene", "Chêne")])
    assert [(c.id, c.name) for c in choices] == [("chene", "Chêne"), ("mdf", "MDF")]
    assert edit.material_choices([]) == ()


def test_arbre_des_epaisseurs_par_materiau(edit: Any) -> None:
    """Maquette B : un nœud par matériau qui a des épaisseurs personnelles, rangés par nom ;
    un matériau qui n'est plus dans la bibliothèque garde son identifiant."""
    materials = edit.material_choices([("mdf", "MDF"), ("cp-bouleau", "Contreplaqué bouleau")])
    groups = edit.thickness_groups(materials, DIMENSIONS)
    assert [(g.id, g.name, g.values) for g in groups] == [
        ("cp-bouleau", "Contreplaqué bouleau", (30.0,)),
        ("mdf", "MDF", (15.0, 27.0)),
    ]
    assert [g.name for g in edit.thickness_groups((), DIMENSIONS)] == ["cp-bouleau", "mdf"]
    assert edit.thickness_groups(materials, UserDimensions()) == []


def test_formats_de_l_editeur_integres_puis_personnels(edit: Any) -> None:
    sheets = edit.sheet_entries(DIMENSIONS)
    assert [entry.personal for entry in sheets] == [False] * len(DEFAULT_SHEETS) + [True]
    assert sheets[-1].value == (2800.0, 2070.0)
    assert sheets[-1].text == "2800 x 2070"
