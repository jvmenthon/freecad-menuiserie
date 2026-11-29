# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas d'usage U1 à U3 du résolveur générique (``kit/resolve``, ADR 0074)."""

from __future__ import annotations

from freecad.menuiserie.kit.resolve import LoopPolicy, Move, Problem, Resize, Side
from tests.unit.aides_resolve import (
    HIGH,
    LOW,
    caisson_problem,
    impose,
    link,
    moves,
    piece,
    resizes,
    rigid,
    run,
    tablette_problem,
)


def test_u1_tablette_allongee_sans_choix() -> None:
    """Joue droite déplacée de +10, dessus et fond allongés de 10, joue gauche immobile ; aucune
    boucle : aucune règle demandée."""
    solution = run(tablette_problem())
    assert not solution.choice_required
    assert not solution.conflicts
    assert moves(solution) == {"D": (10.0, 0.0, 0.0)}
    assert resizes(solution) == {("F", 0): 10.0, ("S", 0): 10.0, ("T", 0): 10.0}
    assert all(a.side is Side.HIGH for a in solution.actions if isinstance(a, Resize))


def test_u2_choix_requis_sans_regle() -> None:
    """Joue épaissie : il reste une boucle, la règle est demandée, aucune action n'est écrite."""
    solution = run(caisson_problem())
    assert solution.choice_required
    assert solution.actions == ()


def test_u2_garder_les_cotes_exterieures() -> None:
    """Tablette, dessus et fond raccourcis de 8, joue droite immobile."""
    solution = run(caisson_problem(), LoopPolicy.KEEP_OUTSIDE)
    assert not solution.choice_required
    assert moves(solution) == {n: (8.0, 0.0, 0.0) for n in ("F", "S", "T")}
    assert resizes(solution) == {("F", 0): -8.0, ("G", 0): 8.0, ("S", 0): -8.0, ("T", 0): -8.0}


def test_u2_garder_l_interieur() -> None:
    """Le reste du caisson est poussé de 8, sans changer de longueur."""
    solution = run(caisson_problem(), LoopPolicy.KEEP_INSIDE)
    assert moves(solution) == {n: (8.0, 0.0, 0.0) for n in ("D", "F", "S", "T")}
    assert resizes(solution) == {("G", 0): 8.0}


def test_u3_pied_raccourci_la_traverse_descend() -> None:
    """Pied P raccourci de 20 par le haut : le plateau Q et la traverse R descendent, sans se
    raccourcir (bout libre de R)."""
    z = 2
    problem = Problem(
        pieces=tuple(piece(n) for n in ("P", "Q", "R")),
        links=(link("Q", LOW, "P", HIGH, z), link("R", HIGH, "Q", LOW, z)),
        rigidities=(rigid("Q", z),),
        imposed=(impose("P", LOW, 0.0, z), impose("P", HIGH, -20.0, z)),
    )
    solution = run(problem)
    assert not solution.choice_required
    assert moves(solution) == {"Q": (0.0, 0.0, -20.0), "R": (0.0, 0.0, -20.0)}
    assert resizes(solution) == {("P", z): -20.0}


def test_tablette_tenue_d_un_seul_cote_suit() -> None:
    """Une pièce tenue d'un seul côté suit sa partenaire : elle ne s'étire pas."""
    problem = Problem(
        pieces=(piece("G"), piece("T")),
        links=(link("T", LOW, "G", HIGH),),
        imposed=(impose("G", LOW, 5.0), impose("G", HIGH, 5.0)),
    )
    solution = run(problem)
    assert moves(solution) == {"G": (5.0, 0.0, 0.0), "T": (5.0, 0.0, 0.0)}
    assert not any(isinstance(a, Resize) for a in solution.actions)


def test_piece_sans_lien_ne_bouge_pas_et_ne_demande_rien() -> None:
    """Une pièce isolée reste en place sans déclencher la question de la boucle."""
    problem = Problem(
        pieces=(piece("A"), piece("B")),
        imposed=(impose("A", LOW, 3.0), impose("A", HIGH, 3.0)),
    )
    solution = run(problem)
    assert not solution.choice_required
    assert moves(solution) == {"A": (3.0, 0.0, 0.0)}


def test_deplacement_sur_un_autre_axe() -> None:
    """Les trois axes sont indépendants : le déplacement est écrit sur le bon axe."""
    problem = Problem(
        pieces=(piece("A"),),
        imposed=(impose("A", LOW, 4.0, 1), impose("A", HIGH, 4.0, 1)),
    )
    assert moves(run(problem)) == {"A": (0.0, 4.0, 0.0)}
    assert Move("A", (0.0, 4.0, 0.0)) in run(problem).actions
