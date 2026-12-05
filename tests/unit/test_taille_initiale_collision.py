# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille initiale d'une pièce limitée par la collision : géométrie pure (cotes par défaut)."""

from __future__ import annotations

import pytest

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


def test_piece_touchee_au_depart_ignoree_sur_la_largeur() -> None:
    """Pièce 0 chevauchée même à largeur minimale : ignorée ; la largeur s'arrête à la pièce 1."""

    def hits(d: Dimensions) -> frozenset[int]:
        return frozenset({0}) | (frozenset({1}) if d.width > 40 else NONE)

    assert limit_dimensions(Dimensions(300, 100, 20), hits) == Dimensions(300, 40, 20)


def test_piece_touchee_au_depart_ignoree_sur_l_epaisseur() -> None:
    def hits(d: Dimensions) -> frozenset[int]:
        return frozenset({0}) | (frozenset({1}) if d.thickness > 7 else NONE)

    assert limit_dimensions(Dimensions(300, 100, 20), hits) == Dimensions(300, 100, 7)


def test_obstacle_deja_touche_qui_grandit_aussi_reste_ignore() -> None:
    """L'obstacle 0, touché au minimum, est aussi touché à toute longueur : il ne limite rien ;
    l'obstacle 1 limite à 350."""

    def hits(d: Dimensions) -> frozenset[int]:
        return frozenset({0, 1}) if d.length > 350 else frozenset({0})

    assert limit_dimensions(DEFAULT, hits) == Dimensions(350, 100, 20)


def test_seules_des_pieces_deja_touchees_cotes_inchangees() -> None:
    """Toutes les collisions existent déjà au minimum : aucune cote ne bouge."""
    assert limit_dimensions(DEFAULT, lambda _d: frozenset({0, 1, 2})) == DEFAULT


def test_nouvelle_piece_a_cote_minimale_limite_a_la_valeur_minimale() -> None:
    """Obstacle qui apparaît dès que la longueur dépasse le minimum : cote ramenée au minimum."""
    low = 0.1
    result = limit_dimensions(DEFAULT, lambda d: NONE if d.length <= low else frozenset({1}))
    assert result.length == pytest.approx(low, abs=1.0)
    assert (result.width, result.thickness) == (100, 20)


def test_seule_la_longueur_limitee_quand_la_section_vient_de_la_face() -> None:
    """Pièce perpendiculaire : la largeur reste la longueur du chant même si un montant gêne."""

    def hits(d: Dimensions) -> frozenset[int]:
        return (frozenset({1}) if d.length > 350 else NONE) | (
            frozenset({2}) if d.width > 78 else NONE
        )

    assert limit_dimensions(DEFAULT, hits, ("length",)) == Dimensions(350, 100, 20)


def test_toutes_les_cotes_limitees_par_defaut() -> None:
    """Sans liste d'axes, la largeur est limitée quand la longueur ne libère rien."""

    def hits(d: Dimensions) -> frozenset[int]:
        return frozenset({2}) if d.width > 78 else NONE

    assert limit_dimensions(DEFAULT, hits) == Dimensions(1000, 78, 20)
