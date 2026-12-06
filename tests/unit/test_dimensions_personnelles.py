# SPDX-License-Identifier: LGPL-2.1-or-later
"""Épaisseurs et formats de panneaux personnels (issue #71, ADR 0028) : lecture, ajout, refus.
Épaisseurs rangées par matériau depuis le 2026-11-29 (format 2)."""

from __future__ import annotations

from typing import Final

import pytest

from freecad.menuiserie.core.i18n import TemplatedError
from freecad.menuiserie.core.user_dimensions import (
    MAX_FILE_BYTES,
    MAX_MATERIALS,
    MAX_SHEETS,
    UserDimensions,
    dimensions_from_text,
    dimensions_to_text,
    listed_thicknesses,
    with_sheet,
    with_thickness,
    without_sheet,
    without_thickness,
)

MDF: Final = (("mdf", (12.0, 19.0)),)


def test_aller_retour() -> None:
    dimensions = UserDimensions((("cp-bouleau", (8.0,)), *MDF), ((2800.0, 2070.0),))
    assert dimensions_from_text(dimensions_to_text(dimensions)) == dimensions
    assert dimensions.thicknesses_of("mdf") == (12.0, 19.0)
    assert dimensions.thicknesses_of("chene") == ()


def test_fichier_minimal_et_valeurs_triees_sans_doublon() -> None:
    assert dimensions_from_text('{"format": 2}') == UserDimensions()
    text = (
        '{"format": 2, "thicknesses": {"mdf": [19, 12, 19.01], "chene": []},'
        ' "sheets": [[2000, 1000], [2000, 1000]]}'
    )
    assert dimensions_from_text(text) == UserDimensions(MDF, ((2000.0, 1000.0),))


def test_ancien_format_epaisseurs_communes_ignorees() -> None:
    """Format 1 (une liste pour tous les matériaux) : formats gardés, épaisseurs ignorées (on ne
    sait à quel matériau les rattacher) ; une valeur invalide rend toujours le fichier invalide."""
    text = '{"format": 1, "thicknesses": [19, 12], "sheets": [[2000, 1000]]}'
    assert dimensions_from_text(text) == UserDimensions((), ((2000.0, 1000.0),))
    with pytest.raises(TemplatedError, match="invalide"):
        dimensions_from_text('{"format": 1, "thicknesses": [0]}')


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[]",
        '{"format": 3}',
        '{"format": true}',
        '{"format": 2, "thicknesses": [12]}',
        '{"format": 2, "thicknesses": {"MDF": [12]}}',
        '{"format": 2, "thicknesses": {"mdf": 12}}',
        '{"format": 2, "thicknesses": {"mdf": [0]}}',
        '{"format": 1, "thicknesses": "12"}',
        '{"format": 1, "thicknesses": [0]}',
        '{"format": 1, "thicknesses": [301]}',
        '{"format": 1, "thicknesses": [NaN]}',
        '{"format": 1, "thicknesses": [true]}',
        '{"format": 1, "thicknesses": ["12"]}',
        '{"format": 1, "sheets": [[2000]]}',
        '{"format": 1, "sheets": [[2000, 0]]}',
        '{"format": 1, "sheets": [[2000, 30000]]}',
        '{"format": 1, "sheets": [["a", 1000]]}',
        "[" * 10000,
        '{"format": 2, "sheets": [[1' + "0" * 400 + ", 500]]}",
        '{"format": 2, "thicknesses": {"mdf": [1' + "0" * 400 + "]}}",
        '{"format": 2, "thicknesses": {"mdf": [12], "mdf": [19]}}',
    ],
)
def test_fichier_refuse(text: str) -> None:
    with pytest.raises(TemplatedError, match="invalide"):
        dimensions_from_text(text)


def test_fichier_trop_gros_ou_trop_de_valeurs() -> None:
    with pytest.raises(TemplatedError, match="volumineux"):
        dimensions_from_text('{"format": 1, "x": "' + "a" * MAX_FILE_BYTES + '"}')
    sheets = ",".join(f"[{1000 + i}, 500]" for i in range(MAX_SHEETS + 1))
    with pytest.raises(TemplatedError, match="trop de valeurs"):
        dimensions_from_text('{"format": 1, "sheets": [' + sheets + "]}")
    many = ",".join(f'"m{i}": [10]' for i in range(MAX_MATERIALS + 1))
    with pytest.raises(TemplatedError, match="trop de valeurs"):
        dimensions_from_text('{"format": 2, "thicknesses": {' + many + "}}")


def test_ajout_d_une_epaisseur_au_seul_materiau() -> None:
    dimensions = with_thickness(UserDimensions((("mdf", (19.0,)),)), "mdf", 12.0)
    assert dimensions.thicknesses == MDF
    assert with_thickness(dimensions, "mdf", 19.0) == dimensions  # déjà présente
    both = with_thickness(dimensions, "cp-bouleau", 8.0)
    assert both.thicknesses_of("cp-bouleau") == (8.0,)
    assert both.thicknesses_of("mdf") == (12.0, 19.0)  # les autres matériaux ne changent pas
    with pytest.raises(ValueError, match="identifiant"):
        with_thickness(dimensions, "MDF !", 8.0)


@pytest.mark.parametrize("value", [0.0, -3.0, 301.0, float("nan"), float("inf")])
def test_epaisseur_refusee(value: float) -> None:
    with pytest.raises(TemplatedError, match="comprise entre"):
        with_thickness(UserDimensions(), "mdf", value)


def test_ajout_d_un_format() -> None:
    dimensions = with_sheet(UserDimensions(), 2800.0, 2070.0)
    assert dimensions.sheets == ((2800.0, 2070.0),)
    assert with_sheet(dimensions, 2800.0, 2070.0) == dimensions


@pytest.mark.parametrize("size", [(0.0, 100.0), (100.0, 20001.0), (float("nan"), 100.0)])
def test_format_refuse(size: tuple[float, float]) -> None:
    with pytest.raises(TemplatedError, match="comprises entre"):
        with_sheet(UserDimensions(), *size)


def test_liste_pleine() -> None:
    full = UserDimensions((("mdf", tuple(float(i + 1) for i in range(50))),))
    with pytest.raises(TemplatedError, match="Trop de valeurs"):
        with_thickness(full, "mdf", 99.5)
    assert with_thickness(full, "chene", 99.5).thicknesses_of("chene") == (99.5,)


def test_epaisseur_aux_bornes() -> None:
    assert with_thickness(UserDimensions(), "mdf", 0.1).thicknesses_of("mdf") == (0.1,)
    assert with_thickness(UserDimensions(), "mdf", 300.0).thicknesses_of("mdf") == (300.0,)
    with pytest.raises(TemplatedError, match="comprise entre"):
        with_thickness(UserDimensions(), "mdf", 0.09)  # juste sous le minimum
    with pytest.raises(TemplatedError, match="comprise entre"):
        with_thickness(UserDimensions(), "mdf", 300.1)


def test_format_aux_bornes() -> None:
    assert with_sheet(UserDimensions(), 0.1, 20000.0).sheets == ((0.1, 20000.0),)
    with pytest.raises(TemplatedError, match="comprises entre"):
        with_sheet(UserDimensions(), 0.09, 100.0)
    with pytest.raises(TemplatedError, match="comprises entre"):
        with_sheet(UserDimensions(), 100.0, 20000.1)


def test_suppression_d_une_epaisseur() -> None:
    dimensions = UserDimensions((("cp-bouleau", (8.0,)), *MDF), ((2800.0, 2070.0),))
    expected = UserDimensions((("cp-bouleau", (8.0,)), ("mdf", (12.0,))), ((2800.0, 2070.0),))
    assert without_thickness(dimensions, "mdf", 19.0) == expected
    assert without_thickness(dimensions, "mdf", 19.02) == expected  # à 0,05 mm près
    assert without_thickness(dimensions, "mdf", 22.0) == dimensions  # absente : rien ne change
    assert without_thickness(dimensions, "chene", 12.0) == dimensions  # autre matériau
    emptied = without_thickness(dimensions, "cp-bouleau", 8.0)
    assert emptied.thicknesses == MDF  # matériau sans épaisseur : retiré de la liste


def test_suppression_d_un_format() -> None:
    dimensions = UserDimensions(MDF, ((2000.0, 1000.0), (2800.0, 2070.0)))
    assert without_sheet(dimensions, 2800.0, 2070.0).sheets == ((2000.0, 1000.0),)
    assert without_sheet(dimensions, 2800.0, 2000.0) == dimensions  # largeur différente
    assert without_sheet(dimensions, 2800.0, 2070.0).thicknesses == MDF


def test_menu_sans_doublon_avec_le_materiau() -> None:
    assert listed_thicknesses((12.0, 18.0), (8.0, 18.02, 22.0)) == (12.0, 18.0, 8.0, 22.0)


def test_chaque_motif_de_refus_est_un_gabarit_declare() -> None:
    """M2 : ``_invalid`` ne reçoit que des constantes de ``REASONS`` (marquées pour la
    traduction), jamais un texte ou une f-string écrits sur place."""
    import ast
    from pathlib import Path

    from freecad.menuiserie.core import user_dimensions

    tree = ast.parse(Path(user_dimensions.__file__).read_text(encoding="utf-8"))
    arguments = [
        node.args[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_invalid" and node.args
    ]
    assert len(arguments) >= 11
    assert all(isinstance(argument, ast.Name) for argument in arguments)
    declared = {name for name in vars(user_dimensions) if name.startswith("_")}
    assert {argument.id for argument in arguments if isinstance(argument, ast.Name)} <= declared
    assert len(set(user_dimensions.REASONS)) == len(user_dimensions.REASONS)
