# SPDX-License-Identifier: LGPL-2.1-or-later
"""Voile de sélection des pièces texturées (ADR 0086) : couleur des préférences, opacité, pièces
sélectionnées entières."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.display_layers import EDIT_TRANSPARENCY
from freecad.menuiserie.core.selection_veil import (
    DEFAULT_SELECTION_COLOR,
    VEIL_OPACITY,
    rgb_of_packed,
    whole_objects,
)


def test_couleur_rgba_lue_sans_l_alpha() -> None:
    assert rgb_of_packed(0xFF8000FF) == (1.0, 128 / 255, 0.0)
    assert rgb_of_packed(0x00000000) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("hors_bornes", [-1, 0x1_0000_0000, 2**63])
def test_couleur_hors_bornes_remplacee_par_celle_de_freecad(hors_bornes: int) -> None:
    assert rgb_of_packed(hors_bornes) == rgb_of_packed(DEFAULT_SELECTION_COLOR)


def test_voile_aussi_transparent_qu_une_piece_en_edition() -> None:
    assert pytest.approx(1 - EDIT_TRANSPARENCY / 100) == VEIL_OPACITY
    assert 0 < VEIL_OPACITY < 1


def test_seules_les_pieces_entieres_sont_voilees() -> None:
    selection = [
        ("Doc", "Planche", ()),
        ("Doc", "Montant", ("Face3",)),
        ("Autre", "Planche", ("",)),
        ("Doc", "Traverse", ("Edge1", "Face2")),
    ]
    assert whole_objects(selection) == {("Doc", "Planche"), ("Autre", "Planche")}


def test_selection_vide() -> None:
    assert whole_objects([]) == set()
