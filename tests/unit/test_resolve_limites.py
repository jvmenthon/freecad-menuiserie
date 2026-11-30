# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolveur générique (``kit/resolve``, ADR 0074) : tolérance sur les valeurs imposées et entrées
non finies. Les cas « défaut constaté » sont des ``xfail`` stricts : ils passent au rouge, et
signalent donc leur propre retrait, quand le défaut est corrigé."""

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
def test_face_imposee_a_l_infini_est_un_conflit_de_bornes(value: float) -> None:
    problem = Problem(
        pieces=(piece("A"),), imposed=(impose("A", LOW, 0.0), impose("A", HIGH, value))
    )
    solution = run(problem)
    assert [c.subject for c in solution.conflicts] == ["A@X"]
    assert not [a for a in solution.actions if type(a).__name__ == "Resize"]


@pytest.mark.xfail(strict=True, reason="défaut : Imposed accepte une valeur NaN (voir rapport)")
def test_valeur_imposee_nan_est_refusee() -> None:
    with pytest.raises(ValueError):
        Imposed(face("A", HIGH), math.nan)


@pytest.mark.xfail(strict=True, reason="défaut : un NaN imposé ne produit ni action ni conflit")
def test_face_imposee_a_nan_n_est_jamais_silencieuse() -> None:
    problem = Problem(
        pieces=(piece("A"),), imposed=(impose("A", LOW, 0.0), impose("A", HIGH, math.nan))
    )
    solution = run(problem)
    assert solution.conflicts or solution.actions


@pytest.mark.xfail(strict=True, reason="défaut : FaceLink accepte un écart gardé NaN")
def test_ecart_garde_nan_est_refuse() -> None:
    with pytest.raises(ValueError):
        FaceLink(face("A", HIGH), face("B", LOW), math.nan)


@pytest.mark.xfail(strict=True, reason="défaut : Piece accepte une cote NaN ou nulle")
@pytest.mark.parametrize("size", [math.nan, 0.0, -1.0])
def test_piece_a_cote_non_valide_est_refusee(size: float) -> None:
    with pytest.raises(ValueError):
        Piece("A", (size, 10.0, 10.0))
