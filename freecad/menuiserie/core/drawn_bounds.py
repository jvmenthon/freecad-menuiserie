# SPDX-License-Identifier: LGPL-2.1-or-later
"""Encombrement du dessin d'une pièce en bois et écart à sa référence (ADR 0074, spécification
« Réparer les assemblages », § 4.1).

L'encombrement est l'intervalle ``[min, max]`` de la forme sur chaque axe de la pièce, mesuré dans
le repère de ``SourceAxes`` avant que la forme soit ramenée à l'origine. Comparé à une référence
mémorisée, il donne l'écart de chaque face (``Δ⁻`` de la face basse, ``Δ⁺`` de la face haute) :
une pièce est dite modifiée quand un écart dépasse la tolérance de contact. Une translation pure
du dessin donne ``Δ⁻ = Δ⁺`` et compte comme une modification : la pièce suit son dessin. Rien ici
ne lit FreeCAD. Toutes les longueurs sont en mm.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.geometry import Matrix3

__all__ = [
    "AXIS_COUNT",
    "IDENTITY_TURN",
    "Bounds",
    "BoundsDeltas",
    "Corner",
    "FaceDeltas",
    "bounds_deltas",
    "quarter_turn",
    "rotated_bounds",
    "validated_bounds",
]

AXIS_COUNT: Final = 3
# Écart toléré entre un coefficient de rotation et 0, 1 ou -1 pour y voir un quart de tour exact.
_QUARTER_TURN_EPSILON: Final = 1e-6

Corner = tuple[float, float, float]
# Rotation nulle : mêmes axes avant et après.
IDENTITY_TURN: Final[Matrix3] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@dataclass(frozen=True)
class Bounds:
    """Encombrement : coins minimal ``low`` et maximal ``high``, avec ``low <= high`` sur chaque
    axe et des coordonnées finies."""

    low: Corner
    high: Corner

    def __post_init__(self) -> None:
        """``ValueError`` si une coordonnée n'est pas finie ou si ``low`` dépasse ``high``."""
        coordinates = (*self.low, *self.high)
        if not all(math.isfinite(value) for value in coordinates):
            raise ValueError("encombrement : coordonnée non finie")
        if any(low > high for low, high in zip(self.low, self.high, strict=True)):
            raise ValueError("encombrement : coin minimal au-delà du coin maximal")

    def points(self) -> tuple[Corner, Corner]:
        """Les deux coins, minimal puis maximal (forme écrite dans les propriétés)."""
        return (self.low, self.high)


@dataclass(frozen=True)
class FaceDeltas:
    """Écart de la face basse (``low``) et de la face haute (``high``) sur un axe : positif quand
    la face s'est déplacée dans le sens de l'axe."""

    low: float
    high: float

    def exceeds(self, tolerance: float) -> bool:
        """Vrai si l'une des deux faces s'est déplacée de plus que ``tolerance``."""
        return abs(self.low) > tolerance or abs(self.high) > tolerance


@dataclass(frozen=True)
class BoundsDeltas:
    """Écarts des six faces d'un encombrement à sa référence, un :class:`FaceDeltas` par axe."""

    axes: tuple[FaceDeltas, FaceDeltas, FaceDeltas]

    def modified(self, tolerance: float) -> bool:
        """Vrai si un écart dépasse ``tolerance`` (strictement) : la pièce est modifiée."""
        return any(axis.exceeds(tolerance) for axis in self.axes)


def validated_bounds(points: Sequence[Sequence[float]]) -> Bounds | None:
    """Encombrement lu dans ``points`` (propriété ``DrawnBounds`` ou ``SourceBounds``), ``None`` si
    la valeur est absente ou invalide : pas exactement deux points de trois coordonnées finies, ou
    coin minimal au-delà du coin maximal."""
    if len(points) != 2 or any(len(point) != AXIS_COUNT for point in points):
        return None
    low, high = (tuple(float(value) for value in point) for point in points)
    try:
        return Bounds((low[0], low[1], low[2]), (high[0], high[1], high[2]))
    except ValueError:
        return None


def bounds_deltas(drawn: Bounds, reference: Bounds) -> BoundsDeltas:
    """Écarts de ``drawn`` (dessin actuel) à ``reference``, face par face et axe par axe :
    ``Δ⁻ = min(drawn) - min(reference)`` et ``Δ⁺ = max(drawn) - max(reference)``."""
    x, y, z = (
        FaceDeltas(drawn.low[axis] - reference.low[axis], drawn.high[axis] - reference.high[axis])
        for axis in range(AXIS_COUNT)
    )
    return BoundsDeltas((x, y, z))


def quarter_turn(before: Matrix3, after: Matrix3) -> Matrix3 | None:
    """Rotation qui passe des coordonnées mesurées dans le repère ``before`` à celles du repère
    ``after`` (``afterᵀ · before``, les repères étant donnés par leurs colonnes dans le repère de
    la source), si c'est une permutation signée des axes de déterminant 1 (quart de tour exact ou
    identité) ; ``None`` sinon (rotation quelconque, coefficient non fini)."""
    product = [
        tuple(sum(after[k][i] * before[k][j] for k in range(AXIS_COUNT)) for j in range(AXIS_COUNT))
        for i in range(AXIS_COUNT)
    ]
    first, second, third = (_snapped_row(row) for row in product)
    if first is None or second is None or third is None:
        return None
    exact = (first, second, third)
    if not _is_signed_permutation(exact) or _determinant(exact) != 1:
        return None
    return (
        (float(first[0]), float(first[1]), float(first[2])),
        (float(second[0]), float(second[1]), float(second[2])),
        (float(third[0]), float(third[1]), float(third[2])),
    )


def rotated_bounds(reference: Bounds, before: Matrix3, after: Matrix3) -> Bounds | None:
    """``reference``, mesurée dans les axes ``before``, exprimée dans les axes ``after`` ;
    ``None`` si le passage de l'un à l'autre n'est pas un quart de tour exact (la référence est
    alors à réinitialiser). Exacte : une permutation signée ne fait qu'échanger et opposer les
    coordonnées."""
    turn = quarter_turn(before, after)
    if turn is None:
        return None
    first = _apply(turn, reference.low)
    second = _apply(turn, reference.high)
    low = (min(first[0], second[0]), min(first[1], second[1]), min(first[2], second[2]))
    high = (max(first[0], second[0]), max(first[1], second[1]), max(first[2], second[2]))
    return Bounds(low, high)


def _snapped_row(row: Sequence[float]) -> tuple[int, int, int] | None:
    """Ligne dont les trois coefficients valent 0, 1 ou -1 (à l'epsilon près), ``None`` sinon."""
    x, y, z = (_snapped(value) for value in row)
    if x is None or y is None or z is None:
        return None
    return (x, y, z)


def _snapped(value: float) -> int | None:
    """0, 1 ou -1 si ``value`` en est à moins de l'epsilon, ``None`` sinon."""
    if not math.isfinite(value):
        return None
    for exact in (0, 1, -1):
        if abs(value - exact) <= _QUARTER_TURN_EPSILON:
            return exact
    return None


def _is_signed_permutation(rows: Sequence[Sequence[int]]) -> bool:
    """Vrai si chaque ligne et chaque colonne a exactement un coefficient non nul (±1)."""
    columns = list(zip(*rows, strict=True))
    return all(sum(map(abs, line)) == 1 for line in (*rows, *columns))


def _determinant(m: Sequence[Sequence[int]]) -> int:
    """Déterminant d'une matrice 3 x 3 d'entiers."""
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _apply(matrix: Matrix3, corner: Corner) -> Corner:
    """Produit ``matrix · corner``."""
    return (
        sum(matrix[0][k] * corner[k] for k in range(AXIS_COUNT)),
        sum(matrix[1][k] * corner[k] for k in range(AXIS_COUNT)),
        sum(matrix[2][k] * corner[k] for k in range(AXIS_COUNT)),
    )
