# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets valeur de la réparation des assemblages (ADR 0074, lot RA-c) : permutation signée des
axes d'une pièce vers le repère de résolution, solutions proposées par raison."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.geometry import Axis
from freecad.menuiserie.core.repair_model import (
    SOLUTION_LABELS,
    SOLUTIONS,
    SUPPORTED_SOLUTIONS,
    Cause,
    Permutation,
    SolutionKind,
)
from freecad.menuiserie.kit.resolve import Face, Side

# Joue debout (rotation de 90° autour de Y) : longueur selon -Z, largeur +Y, épaisseur +X
STANDING = Permutation((Axis.Z_NEG, Axis.Y_POS, Axis.X_POS))


def test_face_locale_vers_face_du_repere() -> None:
    # +Z local (épaisseur) regarde +X : face haute de l'axe X ; -Z local : face basse
    assert STANDING.face("G", Axis.Z_POS) == Face("G", 0, Side.HIGH)
    assert STANDING.face("G", Axis.Z_NEG) == Face("G", 0, Side.LOW)
    # +X local (longueur) regarde -Z : sa face de fin est la face basse de l'axe Z
    assert STANDING.face("G", Axis.X_POS) == Face("G", 2, Side.LOW)
    assert STANDING.face("G", Axis.X_NEG) == Face("G", 2, Side.HIGH)
    assert STANDING.face("G", Axis.Y_POS) == Face("G", 1, Side.HIGH)


def test_axes_et_cotes() -> None:
    assert [STANDING.global_axis(local) for local in range(3)] == [2, 1, 0]
    assert STANDING.local_of(0) == (2, 1)
    assert STANDING.local_of(2) == (0, -1)
    assert STANDING.sized((200.0, 120.0, 20.0)) == (20.0, 120.0, 200.0)
    with pytest.raises(ValueError):
        Permutation((Axis.X_POS, Axis.X_NEG, Axis.Z_POS)).local_of(1)


def test_identite() -> None:
    identity = Permutation((Axis.X_POS, Axis.Y_POS, Axis.Z_POS))
    assert identity.sized((1.0, 2.0, 3.0)) == (1.0, 2.0, 3.0)
    assert identity.face("T", Axis.X_POS) == Face("T", 0, Side.HIGH)


def test_solutions_par_raison_laisser_defait_d_abord() -> None:
    assert set(SOLUTIONS) == set(Cause)
    for cause, solutions in SOLUTIONS.items():
        assert solutions[0] is SolutionKind.LEAVE, cause
        assert set(solutions) <= set(SOLUTION_LABELS)
    assert SOLUTIONS[Cause.EXPRESSION][1] is SolutionKind.REMOVE_EXPRESSION
    assert SOLUTIONS[Cause.COPY][1] is SolutionKind.DISSOCIATE
    assert SOLUTIONS[Cause.MEMBER][1] is SolutionKind.RELEASE_FURNITURE
    assert SOLUTIONS[Cause.OTHER_SHAPED][1] is SolutionKind.EDIT_DRAWING
    assert SOLUTIONS[Cause.BOUNDS][1] is SolutionKind.DELETE_JOINT
    assert SOLUTIONS[Cause.JOINT][1] is SolutionKind.DELETE_JOINT


def test_solutions_ecrites_dans_ce_lot() -> None:
    written = {SolutionKind.LEAVE, SolutionKind.REMOVE_EXPRESSION, SolutionKind.DELETE_JOINT}
    assert written == SUPPORTED_SOLUTIONS
