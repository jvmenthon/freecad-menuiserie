# SPDX-License-Identifier: LGPL-2.1-or-later
"""Encombrement du dessin d'une pièce en bois : validation, écarts par face, tolérance et quarts de
tour de la référence (ADR 0074, spécification « Réparer les assemblages », § 4.1)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.drawn_bounds import (
    IDENTITY_TURN,
    Bounds,
    bounds_deltas,
    quarter_turn,
    rotated_bounds,
    validated_bounds,
)
from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM, Matrix3

# Axes : colonnes X, Y, Z dans le repère de la source.
IDENTITY: Matrix3 = IDENTITY_TURN
# Quart de tour autour de Z : X -> Y, Y -> -X.
TURN_Z: Matrix3 = ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
TURN_X: Matrix3 = ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
HALF = math.sqrt(0.5)
BOX = Bounds((0.0, 0.0, 0.0), (720.0, 95.0, 45.0))


def shifted(
    box: Bounds, low: tuple[float, float, float], high: tuple[float, float, float]
) -> Bounds:
    """``box`` dont chaque coin est déplacé de ``low`` et ``high``."""
    return Bounds(
        tuple(a + b for a, b in zip(box.low, low, strict=True)),  # type: ignore[arg-type]
        tuple(a + b for a, b in zip(box.high, high, strict=True)),  # type: ignore[arg-type]
    )


# --- Validation à la lecture ----------------------------------------------------------------


def test_deux_points_valides_donnent_un_encombrement() -> None:
    assert validated_bounds([(0, 0, 0), (1, 2, 3)]) == Bounds((0.0, 0.0, 0.0), (1.0, 2.0, 3.0))


def test_un_encombrement_reduit_a_un_point_est_valide() -> None:
    assert validated_bounds([(1, 1, 1), (1, 1, 1)]) is not None


@pytest.mark.parametrize(
    "points",
    [
        [],
        [(0, 0, 0)],
        [(0, 0, 0), (1, 1, 1), (2, 2, 2)],
        [(0, 0), (1, 1, 1)],
        [(0, 0, 0), (1, 1, 1, 1)],
        [(math.nan, 0, 0), (1, 1, 1)],
        [(0, 0, 0), (1, math.inf, 1)],
        [(2, 0, 0), (1, 1, 1)],
        [(0, 0, 5), (1, 1, 1)],
    ],
    ids=[
        "vide",
        "un",
        "trois",
        "deux_coord",
        "quatre_coord",
        "nan",
        "inf",
        "x_inverse",
        "z_inverse",
    ],
)
def test_une_valeur_invalide_est_vue_comme_absente(points: list[tuple[float, ...]]) -> None:
    assert validated_bounds(points) is None


def test_le_constructeur_refuse_un_coin_minimal_au_dela_du_maximal() -> None:
    with pytest.raises(ValueError, match="coin minimal"):
        Bounds((1.0, 0.0, 0.0), (0.0, 1.0, 1.0))


# --- Écarts par face ------------------------------------------------------------------------


def test_dessin_inchange_aucun_ecart() -> None:
    deltas = bounds_deltas(BOX, BOX)
    assert all(axis.low == 0.0 and axis.high == 0.0 for axis in deltas.axes)
    assert not deltas.modified(CONTACT_TOLERANCE_MM)


def test_esquisse_allongee_vers_le_bas_de_x() -> None:
    deltas = bounds_deltas(shifted(BOX, (-50.0, 0.0, 0.0), (0.0, 0.0, 0.0)), BOX)
    assert (deltas.axes[0].low, deltas.axes[0].high) == (-50.0, 0.0)
    assert (deltas.axes[1].low, deltas.axes[1].high) == (0.0, 0.0)
    assert deltas.modified(CONTACT_TOLERANCE_MM)


def test_ecart_de_la_face_haute_seule() -> None:
    deltas = bounds_deltas(shifted(BOX, (0.0, 0.0, 0.0), (0.0, 10.0, 0.0)), BOX)
    assert (deltas.axes[1].low, deltas.axes[1].high) == (0.0, 10.0)


def test_translation_pure_les_deux_faces_bougent_pareil() -> None:
    deltas = bounds_deltas(shifted(BOX, (0.0, 0.0, 30.0), (0.0, 0.0, 30.0)), BOX)
    assert (deltas.axes[2].low, deltas.axes[2].high) == (30.0, 30.0)
    assert deltas.modified(CONTACT_TOLERANCE_MM)  # aucun cas particulier : la pièce suit


def test_raccourcissement_donne_des_ecarts_negatifs_en_haut() -> None:
    deltas = bounds_deltas(shifted(BOX, (0.0, 0.0, 0.0), (-20.0, 0.0, 0.0)), BOX)
    assert (deltas.axes[0].low, deltas.axes[0].high) == (0.0, -20.0)


# --- Tolérance de contact -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("gap", "expected"),
    [
        (0.0, False),
        (CONTACT_TOLERANCE_MM * 0.99, False),
        (CONTACT_TOLERANCE_MM, False),
        (CONTACT_TOLERANCE_MM * 1.01, True),
        (1.0, True),
    ],
    ids=["zero", "juste_sous", "egal", "juste_au_dessus", "un_mm"],
)
@pytest.mark.parametrize("sign", [1.0, -1.0], ids=["plus", "moins"])
@pytest.mark.parametrize("face", ["low", "high"])
def test_seuil_de_la_tolerance(gap: float, expected: bool, sign: float, face: str) -> None:
    low = (sign * gap, 0.0, 0.0) if face == "low" else (0.0, 0.0, 0.0)
    high = (sign * gap, 0.0, 0.0) if face == "high" else (0.0, 0.0, 0.0)
    drawn = Bounds(
        (BOX.low[0] + low[0], 0.0, 0.0), (BOX.high[0] + high[0], BOX.high[1], BOX.high[2])
    )
    assert bounds_deltas(drawn, BOX).modified(CONTACT_TOLERANCE_MM) is expected


# --- Quarts de tour de la référence ---------------------------------------------------------


def test_memes_axes_rotation_nulle() -> None:
    assert quarter_turn(IDENTITY, IDENTITY) == IDENTITY_TURN
    assert rotated_bounds(BOX, IDENTITY, IDENTITY) == BOX


def test_quart_de_tour_autour_de_z_echange_x_et_y() -> None:
    # Les nouveaux axes sont ceux de TURN_Z : un point (x, y) de l'ancien repère devient (y, -x).
    turned = rotated_bounds(BOX, IDENTITY, TURN_Z)
    assert turned == Bounds((0.0, -720.0, 0.0), (95.0, 0.0, 45.0))


def test_quart_de_tour_autour_de_x() -> None:
    turned = rotated_bounds(BOX, IDENTITY, TURN_X)
    assert turned == Bounds((0.0, 0.0, -95.0), (720.0, 45.0, 0.0))


def test_quatre_quarts_de_tour_ramenent_la_reference() -> None:
    current: Bounds | None = BOX
    previous = IDENTITY
    axes = IDENTITY
    for _ in range(4):
        assert current is not None
        axes = _product(axes, TURN_Z)
        current = rotated_bounds(current, previous, axes)
        previous = axes
    assert current == BOX


def test_un_quart_de_tour_puis_son_inverse_est_exact() -> None:
    turned = rotated_bounds(BOX, IDENTITY, TURN_Z)
    assert turned is not None
    assert rotated_bounds(turned, TURN_Z, IDENTITY) == BOX


def test_quart_de_tour_sans_ecart_apres_rotation_du_dessin() -> None:
    """Le dessin, mesuré dans les nouveaux axes, coïncide avec la référence tournée."""
    reference = rotated_bounds(BOX, IDENTITY, TURN_Z)
    drawn = Bounds((0.0, -720.0, 0.0), (95.0, 0.0, 45.0))  # même dessin, mesuré dans TURN_Z
    assert reference is not None
    assert not bounds_deltas(drawn, reference).modified(CONTACT_TOLERANCE_MM)


def test_un_bruit_numerique_ne_gene_pas_le_quart_de_tour() -> None:
    noisy: Matrix3 = ((1e-12, -1.0, 0.0), (1.0, -1e-12, 0.0), (0.0, 0.0, 1.0))
    assert rotated_bounds(BOX, IDENTITY, noisy) == rotated_bounds(BOX, IDENTITY, TURN_Z)


@pytest.mark.parametrize(
    "after",
    [
        (
            (math.sqrt(0.5), -math.sqrt(0.5), 0.0),
            (math.sqrt(0.5), math.sqrt(0.5), 0.0),
            (0, 0, 1.0),
        ),
        ((0.99, -0.14, 0.0), (0.14, 0.99, 0.0), (0.0, 0.0, 1.0)),
        ((math.nan, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),  # symétrie, pas une rotation
        ((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),  # pas une permutation
    ],
    ids=["quarante_cinq", "quinze_degres", "nan", "symetrie", "colonne_doublee"],
)
def test_rotation_qui_n_est_pas_un_quart_de_tour_exact_est_refusee(after: Matrix3) -> None:
    assert quarter_turn(IDENTITY, after) is None
    assert rotated_bounds(BOX, IDENTITY, after) is None


def _product(left: Matrix3, right: Matrix3) -> Matrix3:
    rows = [
        tuple(sum(left[i][k] * right[k][j] for k in range(3)) for j in range(3)) for i in range(3)
    ]
    return (
        (rows[0][0], rows[0][1], rows[0][2]),
        (rows[1][0], rows[1][1], rows[1][2]),
        (rows[2][0], rows[2][1], rows[2][2]),
    )
