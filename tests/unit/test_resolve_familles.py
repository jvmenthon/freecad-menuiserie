# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolveur : bouts libres d'une famille de répétition (source et copies liées, ADR 0074)."""

from __future__ import annotations

from freecad.menuiserie.kit.resolve import LoopPolicy, Problem, family_links
from tests.unit.aides_resolve import HIGH, LOW, impose, link, moves, piece, resizes, run


def _tablettes(*, tenue_a_droite: bool) -> Problem:
    """Joue J épaissie de 8 vers la droite ; tablette T et sa copie T2 (pas fixe) posées contre
    elle à gauche ; tenues aussi à droite par la joue D si ``tenue_a_droite``."""
    links = [link("J", HIGH, "T", LOW), link("J", HIGH, "T2", LOW), *family_links("T", "T2")]
    names = ["J", "T", "T2"]
    if tenue_a_droite:
        names.append("D")
        links += [link("T", HIGH, "D", LOW), link("T2", HIGH, "D", LOW)]
    return Problem(
        pieces=tuple(piece(n) for n in names),
        links=tuple(links),
        imposed=(impose("J", LOW, 0.0), impose("J", HIGH, 8.0)),
    )


def test_copies_tenues_d_un_seul_cote_suivent_sans_choix() -> None:
    """Bout libre à droite pour la source comme pour sa copie : elles suivent la joue de 8 mm,
    sans règle de boucle à choisir ni raccourcissement."""
    solution = run(_tablettes(tenue_a_droite=False))
    assert not solution.choice_required
    assert moves(solution)["T"] == (8.0, 0.0, 0.0)
    assert ("T", 0) not in resizes(solution)


def test_copies_tenues_des_deux_cotes_restent_une_boucle() -> None:
    """Un appui extérieur sur la face homologue : ce n'est plus un bout libre."""
    assert run(_tablettes(tenue_a_droite=True)).choice_required
    solution = run(_tablettes(tenue_a_droite=True), LoopPolicy.KEEP_OUTSIDE)
    assert resizes(solution)[("T", 0)] == -8.0
