# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille initiale d'une pièce limitée par la collision : géométrie pure (cotes par défaut)."""

from __future__ import annotations

from freecad.menuiserie.core.part_model import Dimensions
from freecad.menuiserie.core.snap import limit_dimensions

DEFAULT = Dimensions(1000, 100, 20)


NONE: frozenset[int] = frozenset()


def test_libre_cotes_inchangees() -> None:
    assert limit_dimensions(DEFAULT, lambda _d: NONE) == DEFAULT


def test_longueur_limitee_au_voisin() -> None:
    """Une pièce voisine à x = 640 : la longueur s'arrête à 640."""
    hits = lambda d: NONE if d.length <= 640 else frozenset({1})  # noqa: E731
    assert limit_dimensions(DEFAULT, hits) == Dimensions(640, 100, 20)


def test_longueur_limitee_en_premier() -> None:
    hits = lambda d: NONE if d.length <= 300 or d.width <= 50 else frozenset({1})  # noqa: E731
    assert limit_dimensions(DEFAULT, hits) == Dimensions(300, 100, 20)


def test_deja_en_collision_au_minimum_laisse_la_cote() -> None:
    assert limit_dimensions(DEFAULT, lambda _d: frozenset({1})) == DEFAULT


def test_piece_touchee_au_depart_ignoree_s_arrete_a_la_suivante() -> None:
    """Un montant déjà chevauché au départ (pièce 0) n'arrête rien : la longueur s'arrête à la
    planche suivante (pièce 1, à 350 mm), et non à 0,1 mm ni à la longueur par défaut."""

    def hits(d: Dimensions) -> frozenset[int]:
        return frozenset({0}) | (frozenset({1}) if d.length > 350 else NONE)

    assert limit_dimensions(DEFAULT, hits) == Dimensions(350, 100, 20)
