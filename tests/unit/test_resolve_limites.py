# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolveur générique (``kit/resolve``, ADR 0074) : tolérance sur les valeurs imposées et entrées
non finies, refusées dès la construction du problème."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.kit.resolve import FaceLink, Imposed, Piece, Problem
from tests.unit.aides_resolve import (
    HIGH,
    LOW,
    TOLERANCE,
    face,
    impose,
    link,
    piece,
    run,
)


def _facing(gap: float) -> Problem:
    """A et B face à face ; A imposée à 0 et B à ``gap`` : deux valeurs dans une même classe."""
    return Problem(
        pieces=(piece("A"), piece("B")),
        links=(link("A", HIGH, "B", LOW),),
        imposed=(impose("A", HIGH, 0.0), impose("B", LOW, gap)),
    )


@pytest.mark.parametrize("gap", [0.0, TOLERANCE / 2, -TOLERANCE / 2, TOLERANCE])
def test_valeurs_imposees_dans_la_tolerance_ne_sont_pas_un_conflit(gap: float) -> None:
    solution = run(_facing(gap))
    assert not solution.conflicts and not solution.actions


@pytest.mark.parametrize("gap", [TOLERANCE * 2, -TOLERANCE * 2, 1e-3, 5.0])
def test_valeurs_imposees_au_dela_de_la_tolerance_sont_un_conflit(gap: float) -> None:
    solution = run(_facing(gap))
    assert [c.reason_code for c in solution.conflicts] == ["two_values"]


@pytest.mark.parametrize("value", [math.inf, -math.inf])
def test_valeur_imposee_infinie_est_refusee(value: float) -> None:
    with pytest.raises(ValueError):
        Imposed(face("A", HIGH), value)


def test_valeur_imposee_nan_est_refusee() -> None:
    with pytest.raises(ValueError):
        Imposed(face("A", HIGH), math.nan)


def test_face_imposee_a_nan_n_est_jamais_silencieuse() -> None:
    with pytest.raises(ValueError):
        Problem(pieces=(piece("A"),), imposed=(impose("A", LOW, 0.0), impose("A", HIGH, math.nan)))


def test_ecart_garde_nan_est_refuse() -> None:
    with pytest.raises(ValueError):
        FaceLink(face("A", HIGH), face("B", LOW), math.nan)


@pytest.mark.parametrize("size", [math.nan, 0.0, -1.0])
def test_piece_a_cote_non_valide_est_refusee(size: float) -> None:
    with pytest.raises(ValueError):
        Piece("A", (size, 10.0, 10.0))
