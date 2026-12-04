# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolveur générique (``kit/resolve``, ADR 0074) : tolérance sur les valeurs imposées et entrées
non finies, refusées dès la construction du problème."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.kit.resolve import FaceLink, Imposed, Piece, Problem, solve
from freecad.menuiserie.kit.resolve.partition import Partition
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


@pytest.mark.parametrize("tolerance", [math.nan, math.inf, -1.0])
def test_tolerance_non_valide_est_refusee(tolerance: float) -> None:
    with pytest.raises(ValueError):
        solve(Problem(pieces=(piece("A"),)), tolerance=tolerance, min_size=0.1, max_size=10.0)


def test_union_all_refusee_ne_laisse_aucune_trace() -> None:
    """Une réunion groupée qui contredit une valeur est annulée en entier, compressions de chemin
    comprises."""
    part = Partition(TOLERANCE)
    faces = [face(name, LOW) for name in "ABCDE"]
    for item in faces:
        part.add(item)
    assert part.union_all([(faces[0], faces[1]), (faces[1], faces[2])])
    part.set_value(faces[2], 1.0)
    part.set_value(faces[4], 5.0)
    before = {item: part.value(item) for item in faces}
    assert not part.union_all([(faces[3], faces[0]), (faces[0], faces[4])])
    assert {item: part.value(item) for item in faces} == before
    assert not part.same(faces[3], faces[0])
    assert part.size(faces[0]) == 3
