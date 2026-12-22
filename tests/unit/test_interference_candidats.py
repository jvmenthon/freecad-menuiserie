# SPDX-License-Identifier: LGPL-2.1-or-later
"""Paires candidates par balayage et élagage (ADR 0085) : exactitude, portée, performance."""

from __future__ import annotations

import itertools
import time

import pytest

from freecad.menuiserie.core.geometry import Box
from freecad.menuiserie.core.interference import candidate_pairs
from tests.unit.aides_interference import box, cube

TOL = 0.01


def test_croisement_et_boites_disjointes() -> None:
    boites = {"a": cube(0), "b": cube(5, 5, 5), "c": cube(100)}
    assert candidate_pairs(boites, TOL) == [("a", "b")]


def test_faces_jointives_sont_candidates() -> None:
    assert candidate_pairs({"a": cube(0), "b": cube(10)}, TOL) == [("a", "b")]


def test_jeu_au_dela_de_la_tolerance_elargie_n_est_pas_candidat() -> None:
    assert candidate_pairs({"a": cube(0), "b": cube(10.5)}, TOL) == []
    assert candidate_pairs({"a": cube(0), "b": cube(10.005)}, TOL) == [("a", "b")]


def test_recouvrement_sur_l_axe_de_tri_seulement_n_est_pas_candidat() -> None:
    boites = {"a": cube(0, 0, 0), "b": cube(5, 50, 0), "c": cube(1000)}
    assert candidate_pairs(boites, TOL) == []


def test_axe_de_plus_grande_etendue_y() -> None:
    boites = {
        "a": box((0, 10), (0, 10), (0, 10)),
        "b": box((0, 10), (10, 20), (0, 10)),
        "c": box((0, 10), (500, 510), (0, 10)),
    }
    assert candidate_pairs(boites, TOL) == [("a", "b")]


def test_paires_canoniques_triees_sans_doublon() -> None:
    boites = {name: cube(i * 5) for i, name in enumerate(["d", "b", "c", "a"])}
    paires = candidate_pairs(boites, TOL)
    assert paires == sorted(set(paires))
    assert all(a < b for a, b in paires)


def test_resultat_independant_de_l_ordre_d_insertion() -> None:
    noms = [f"p{i:02d}" for i in range(30)]
    boites = {n: cube(i * 37 % 80, i * 53 % 80, i * 71 % 80) for i, n in enumerate(noms)}
    attendu = candidate_pairs(boites, TOL)
    items = list(boites.items())
    for decalage in range(1, 5):
        melange = items[decalage * 5 :] + items[: decalage * 5]
        assert candidate_pairs(dict(melange), TOL) == attendu
    assert candidate_pairs(dict(reversed(items)), TOL) == attendu


def test_identique_a_la_comparaison_de_toutes_les_paires() -> None:
    boites: dict[str, Box] = {
        f"p{i}": box(
            (i * 37 % 100, i * 37 % 100 + 1 + i % 30),
            (i * 53 % 100, i * 53 % 100 + 1 + i * 7 % 30),
            (i * 71 % 100, i * 71 % 100 + 1 + i * 11 % 30),
        )
        for i in range(60)
    }
    attendu = sorted(
        (a, b)
        for a, b in itertools.combinations(sorted(boites), 2)
        if all(
            boites[a].lo(i) - TOL <= boites[b].hi(i) + TOL
            and boites[b].lo(i) - TOL <= boites[a].hi(i) + TOL
            for i in range(3)
        )
    )
    assert candidate_pairs(boites, TOL) == attendu


def test_portee_selection_garde_les_paires_d_une_piece_selectionnee() -> None:
    boites = {"a": cube(0), "b": cube(10), "c": cube(20), "d": cube(30)}
    assert candidate_pairs(boites, TOL) == [("a", "b"), ("b", "c"), ("c", "d")]
    assert candidate_pairs(boites, TOL, selection={"b"}) == [("a", "b"), ("b", "c")]
    assert candidate_pairs(boites, TOL, selection={"a", "d"}) == [("a", "b"), ("c", "d")]
    assert candidate_pairs(boites, TOL, selection=set()) == []
    assert candidate_pairs(boites, TOL, selection=None) == candidate_pairs(boites, TOL)


def test_zero_ou_une_boite() -> None:
    assert candidate_pairs({}, TOL) == []
    assert candidate_pairs({"a": cube(0)}, TOL) == []


def test_tolerance_invalide() -> None:
    with pytest.raises(ValueError, match="tolérance"):
        candidate_pairs({"a": cube(0)}, -1.0)


def test_cinq_cents_boites_en_grille_en_moins_de_200_ms() -> None:
    boites = {
        f"p{x:02d}_{y:02d}_{z}": cube(x * 10, y * 10, z * 10)
        for x in range(10)
        for y in range(10)
        for z in range(5)
    }
    assert len(boites) == 500
    # Meilleur de trois essais : la CI mesure sous couverture, sur une machine partagée.
    durees = []
    for _ in range(3):
        debut = time.perf_counter()
        paires = candidate_pairs(boites, TOL)
        durees.append(time.perf_counter() - debut)
    assert min(durees) < 0.2, f"{min(durees):.3f} s"
    # Voisins par face, arête ou coin : ((3a-2)(3b-2)(3c-2) - abc) / 2 paires pour a x b x c.
    assert len(paires) == (28 * 28 * 13 - 500) // 2
