# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites de l'ADR 0073 : épaisseurs par matériau (format 2) et crans de la poignée."""

from __future__ import annotations

import json

import pytest

from freecad.menuiserie.core.i18n import TemplatedError
from freecad.menuiserie.core.user_dimensions import (
    MAX_MATERIALS,
    UserDimensions,
    dimensions_from_text,
    dimensions_to_text,
    with_thickness,
    without_thickness,
)


def test_ecriture_toujours_au_format_2_apres_lecture_du_format_1() -> None:
    old = dimensions_from_text('{"format": 1, "thicknesses": [12], "sheets": [[2000, 1000]]}')
    written = json.loads(dimensions_to_text(old))
    assert written == {"format": 2, "thicknesses": {}, "sheets": [[2000.0, 1000.0]]}


@pytest.mark.parametrize(
    "text",
    [
        '{"format": 2, "thicknesses": [12]}',  # liste du format 1 sous le format 2
        '{"format": 1, "thicknesses": {"mdf": [12]}}',  # arbre sous le format 1
        '{"format": 2, "thicknesses": {"MDF": [12]}}',  # identifiant non normalisé
        '{"format": 2, "thicknesses": {"mdf": 12}}',  # valeur qui n'est pas une liste
        '{"format": 2, "thicknesses": {"mdf": [0]}}',  # épaisseur nulle
        '{"format": 2, "thicknesses": {"mdf": [-3]}}',  # épaisseur négative
        '{"format": 2, "thicknesses": {"mdf": [true]}}',
        '{"format": 3, "thicknesses": {}}',
    ],
)
def test_format_2_strict(text: str) -> None:
    with pytest.raises(TemplatedError):
        dimensions_from_text(text)


def test_materiau_sans_epaisseur_absent_de_l_arbre() -> None:
    assert dimensions_from_text('{"format": 2, "thicknesses": {"mdf": []}}').thicknesses == ()


def test_materiaux_au_plus_et_ajout_refuse_au_201e() -> None:
    full = UserDimensions(tuple((f"m{i:03d}", (10.0,)) for i in range(MAX_MATERIALS)))
    with pytest.raises(TemplatedError):
        with_thickness(full, "nouveau", 12.0)
    assert with_thickness(full, "m000", 12.0).thicknesses_of("m000") == (10.0, 12.0)


def test_message_du_201e_materiau_cite_la_bonne_limite() -> None:
    full = UserDimensions(tuple((f"m{i:03d}", (10.0,)) for i in range(MAX_MATERIALS)))
    with pytest.raises(TemplatedError) as error:
        with_thickness(full, "nouveau", 12.0)
    assert str(MAX_MATERIALS) in str(error.value)


@pytest.mark.parametrize("bad", ["", "MDF", "a b", "../x"])
def test_ajout_avec_identifiant_invalide(bad: str) -> None:
    with pytest.raises(ValueError):
        with_thickness(UserDimensions(), bad, 12.0)


def test_ajout_proche_a_moins_de_0_05_est_le_meme() -> None:
    once = with_thickness(UserDimensions(), "mdf", 12.0)
    assert with_thickness(once, "mdf", 12.04) == once


def test_retrait_du_dernier_retire_le_noeud() -> None:
    only = with_thickness(UserDimensions(), "mdf", 12.0)
    assert without_thickness(only, "mdf", 12.0).thicknesses == ()
    assert without_thickness(UserDimensions(), "mdf", 12.0) == UserDimensions()
