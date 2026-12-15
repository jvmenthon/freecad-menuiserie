# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conflits, soudures, familles, liens facultatifs et bornes du résolveur (ADR 0074)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.kit.resolve import (
    ABOVE_MAX,
    BELOW_MIN,
    BLOCKED,
    NOT_POSITIVE,
    TWO_VALUES,
    Block,
    Conflict,
    FaceLink,
    LoopPolicy,
    Piece,
    Problem,
    Weld,
    family_links,
    solve,
)
from tests.unit.aides_resolve import (
    HIGH,
    LOW,
    MAX_SIZE,
    MIN_SIZE,
    TOLERANCE,
    caisson_problem,
    face,
    impose,
    link,
    moves,
    piece,
    resizes,
    rigid,
    run,
)


def test_conflit_attribue_au_premier_lien_trie() -> None:
    """Le premier lien (ordre trié) qui réunit deux valeurs différentes est le fautif ; il n'est
    pas appliqué."""
    problem = Problem(
        pieces=tuple(piece(n) for n in "ABC"),
        links=(link("B", LOW, "C", LOW), link("A", LOW, "B", LOW)),
        imposed=(impose("A", LOW, 1.0), impose("B", LOW, 2.0), impose("C", LOW, 2.0)),
    )
    solution = run(problem)
    assert solution.conflicts[0] == Conflict("A:X-~B:X-", TWO_VALUES)
    assert Conflict("B:X-~C:X-", TWO_VALUES) not in solution.conflicts


def test_conflit_porte_piece_axe_et_lien_sans_relire_le_libelle() -> None:
    """Le conflit désigne la pièce, l'axe et le lien fautif par des champs typés."""
    broken = link("A", LOW, "B", LOW, axis=1)
    problem = Problem(
        pieces=(piece("A"), piece("B")),
        links=(broken,),
        imposed=(impose("A", LOW, 1.0, 1), impose("B", LOW, 2.0, 1)),
    )
    (conflict,) = run(problem).conflicts
    assert (conflict.piece, conflict.axis, conflict.link) == ("A", 1, broken)


def test_conflit_blocage_porte_piece_et_axe() -> None:
    problem = Problem(
        pieces=(piece("A"),), blocks=(Block("A"),), imposed=(impose("A", LOW, 1.0, 2),)
    )
    (conflict,) = run(problem).conflicts
    assert (conflict.piece, conflict.axis, conflict.link) == ("A", 2, None)


def test_conflit_deux_valeurs_imposees_sur_une_face() -> None:
    """Deux écarts imposés différents sur la même face : conflit sur la face."""
    problem = Problem(pieces=(piece("A"),), imposed=(impose("A", LOW, 1.0), impose("A", LOW, 2.0)))
    assert run(problem).conflicts == (Conflict("A:X-", TWO_VALUES),)


def test_conflit_piece_bloquee() -> None:
    """Une pièce bloquée qu'il faudrait déplacer : conflit sur la pièce, le reste est résolu."""
    problem = Problem(
        pieces=tuple(piece(n) for n in "ABC"),
        links=(link("A", HIGH, "B", LOW),),
        blocks=(Block("B"),),
        imposed=(impose("A", LOW, 0.0), impose("A", HIGH, 10.0), impose("C", LOW, 2.0)),
    )
    solution = run(problem)
    assert solution.conflicts == (Conflict("B@X", BLOCKED),)
    assert moves(solution)["C"] == (2.0, 0.0, 0.0)


def test_blocage_d_une_face_a_zero() -> None:
    """Face bloquée : un lien l'y réunit sans conflit si l'écart est nul."""
    problem = Problem(
        pieces=(piece("A"), piece("B")),
        links=(link("A", HIGH, "B", LOW),),
        blocks=(Block("B", face("B", LOW)),),
        imposed=(impose("A", HIGH, 0.0),),
    )
    assert not run(problem).conflicts


def test_soudure_deplace_les_deux_pieces() -> None:
    """Deux pièces soudées suivent le même écart sur leurs faces, sans déformation."""
    problem = Problem(
        pieces=(piece("A"), piece("B")),
        welds=(Weld("A", "B"),),
        imposed=(impose("A", LOW, 6.0),),
    )
    solution = run(problem)
    assert moves(solution) == {"A": (6.0, 0.0, 0.0), "B": (6.0, 0.0, 0.0)}
    assert resizes(solution) == {}


def test_soudure_en_conflit_n_est_pas_appliquee() -> None:
    """Soudure entre deux pièces imposées différemment : conflit sur la soudure."""
    problem = Problem(
        pieces=(piece("A"), piece("B")),
        welds=(Weld("A", "B"),),
        imposed=(impose("A", LOW, 3.0), impose("B", LOW, 4.0)),
    )
    solution = run(problem)
    assert solution.conflicts == (Conflict("A=B@X", TWO_VALUES),)
    assert moves(solution) == {"A": (3.0, 0.0, 0.0), "B": (4.0, 0.0, 0.0)}


def test_famille_la_copie_suit_la_source() -> None:
    """Copie à pas fixe : mêmes écarts que la source, déplacement et allongement compris."""
    problem = Problem(
        pieces=(piece("S"), piece("C")),
        links=family_links("S", "C"),
        imposed=(impose("S", LOW, 7.0), impose("S", HIGH, 17.0)),
    )
    solution = run(problem)
    assert moves(solution) == {"C": (7.0, 0.0, 0.0), "S": (7.0, 0.0, 0.0)}
    assert resizes(solution) == {("C", 0): 10.0, ("S", 0): 10.0}


def test_lien_facultatif_applique() -> None:
    """Lien « à fleur » sans conflit : la face rejoint celle de la joue, la pièce garde sa
    longueur au lieu d'être raccourcie."""
    problem = _caisson_avec(FaceLink(face("T", HIGH), face("G", HIGH), optional=True))
    solution = run(problem, LoopPolicy.KEEP_OUTSIDE)
    assert not solution.conflicts
    assert ("T", 0) not in resizes(solution)
    assert moves(solution)["D"] == (8.0, 0.0, 0.0)


def test_lien_facultatif_ignore_s_il_cree_un_conflit() -> None:
    """Lien facultatif entre deux faces d'écarts différents : ignoré, sans conflit signalé."""
    problem = _caisson_avec(FaceLink(face("S", LOW), face("G", LOW), optional=True))
    reference = run(caisson_problem(), LoopPolicy.KEEP_OUTSIDE)
    solution = run(problem, LoopPolicy.KEEP_OUTSIDE)
    assert solution == reference
    assert not solution.conflicts


def _caisson_avec(extra: FaceLink) -> Problem:
    base = caisson_problem()
    return Problem(
        pieces=base.pieces,
        links=(*base.links, extra),
        rigidities=base.rigidities,
        imposed=base.imposed,
    )


def _borne(delta: float) -> Problem:
    return Problem(
        pieces=(Piece("A", (20.0, 20.0, 20.0)),),
        imposed=(impose("A", LOW, 0.0), impose("A", HIGH, delta)),
    )


@pytest.mark.parametrize(
    ("delta", "reason"),
    [
        (-20.0, NOT_POSITIVE),
        (-25.0, NOT_POSITIVE),
        (-19.95, BELOW_MIN),
        (-19.905, BELOW_MIN),  # 0,095 mm : sous le minimum même dans la tolérance de contact
        (4980.005, ABOVE_MAX),  # juste au-dessus du maximum
        (5000.0, ABOVE_MAX),
    ],
)
def test_bornes_refusees(delta: float, reason: str) -> None:
    """Cote à 0, juste sous le minimum ou au-dessus du maximum : conflit, pas de ``Resize``."""
    solution = run(_borne(delta))
    assert solution.conflicts == (Conflict("A@X", reason),)
    assert resizes(solution) == {}


@pytest.mark.parametrize("delta", [-19.9, 4980.0])
def test_bornes_au_minimum_et_au_maximum(delta: float) -> None:
    """Cote exactement au minimum ou au maximum : acceptée."""
    solution = run(_borne(delta))
    assert not solution.conflicts
    assert resizes(solution) == {("A", 0): delta}


def test_piece_rigide_jamais_redimensionnee() -> None:
    """Deux écarts différents sur les faces d'une pièce obligatoirement rigide : conflit, et sa
    cote reste telle quelle (pas de ``Resize``), les autres actions sont gardées."""
    problem = Problem(
        pieces=(Piece("A", (20.0, 20.0, 20.0)), Piece("B", (20.0, 20.0, 20.0))),
        rigidities=(rigid("A"),),
        imposed=(impose("A", LOW, 0.0), impose("A", HIGH, 5.0), impose("B", LOW, 3.0)),
    )
    solution = run(problem)
    assert any(conflict.reason_code == TWO_VALUES for conflict in solution.conflicts)
    assert ("A", 0) not in resizes(solution)
    assert "B" in moves(solution)


def test_parametres_refuses() -> None:
    """Tolérance négative ou bornes inversées : erreur expliquée."""
    problem = _borne(1.0)
    with pytest.raises(ValueError, match="Tolérance"):
        solve(problem, tolerance=-1.0, min_size=MIN_SIZE, max_size=MAX_SIZE)
    with pytest.raises(ValueError, match="bornes"):
        solve(problem, tolerance=TOLERANCE, min_size=10.0, max_size=1.0)


def test_problemes_invalides() -> None:
    """Pièce inconnue ou en double, axe invalide, lien entre deux axes : refusés."""
    with pytest.raises(ValueError, match="inconnues"):
        Problem(pieces=(piece("A"),), links=(link("A", LOW, "Z", LOW),))
    with pytest.raises(ValueError, match="même identifiant"):
        Problem(pieces=(piece("A"), piece("A")))
    with pytest.raises(ValueError, match="Axe"):
        face("A", LOW, 3)
    with pytest.raises(ValueError, match="même axe"):
        FaceLink(face("A", LOW, 0), face("B", LOW, 1))
