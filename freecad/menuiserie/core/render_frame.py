# SPDX-License-Identifier: LGPL-2.1-or-later
"""Projection avec laquelle Coin dessine réellement une vue 3D, relue pendant le rendu.

``getPointOnScreen`` de FreeCAD projette avec la taille de vue de son gestionnaire de rendu ; sous
Windows avec FreeCAD 26.3, elle peut différer de celle de l'image dessinée (traces de jv du
2026-12-16 : étiquettes dessinées 1,3 fois plus loin du milieu en hauteur que prévu). Une sonde
posée dans l'incrustation des poignées relit, à chaque rendu, la matrice et la zone d'affichage
de Coin : :class:`RenderFrame` en tire, pour un point de la scène, sa place dans l'image
(fraction de la largeur et de la hauteur, origine en bas à gauche), et l'inverse.

Module pur : aucun import de FreeCAD, de Qt ni de pivy. Longueurs en mm.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.geometry import Vec3

__all__ = ["RenderFrame", "invert"]

Matrix = tuple[float, ...]  # 16 valeurs, ligne par ligne, vecteurs lignes (v * M) comme Coin
_SINGULAR: Final = 1e-12


def invert(matrix: Sequence[float]) -> Matrix | None:
    """Inverse d'une matrice 4 x 4 (16 valeurs ligne par ligne) ; ``None`` si elle n'en a pas."""
    rows = [
        [*matrix[4 * r : 4 * r + 4], *(1.0 if c == r else 0.0 for c in range(4))] for r in range(4)
    ]
    for col in range(4):
        pivot = max(range(col, 4), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < _SINGULAR:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = rows[col][col]
        rows[col] = [value / scale for value in rows[col]]
        for r in range(4):
            if r != col and rows[r][col] != 0.0:
                factor = rows[r][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col], strict=True)]
    return tuple(value for row in rows for value in row[4:])


def _apply(
    matrix: Matrix, x: float, y: float, z: float, *, ahead: bool = False
) -> tuple[float, float, float] | None:
    """Point ``(x, y, z)`` transformé par ``matrix`` (vecteur ligne, division par w) ; ``None``
    si w est nul, ou négatif avec ``ahead`` (point derrière la caméra en perspective)."""
    w = x * matrix[3] + y * matrix[7] + z * matrix[11] + matrix[15]
    if abs(w) < _SINGULAR or (ahead and w < 0):
        return None
    return tuple(  # type: ignore[return-value]
        (x * matrix[c] + y * matrix[4 + c] + z * matrix[8 + c] + matrix[12 + c]) / w
        for c in range(3)
    )


@dataclass(frozen=True)
class RenderFrame:
    """Rendu d'une vue : ``matrix`` (modèle, vue et projection de Coin), zone d'affichage
    (``origin`` et ``size`` en pixels du rendu) dans une fenêtre de ``window`` pixels."""

    matrix: Matrix
    origin: tuple[float, float]
    size: tuple[float, float]
    window: tuple[float, float]

    def valid(self) -> bool:
        """Vrai pour une matrice de 16 nombres finis et des tailles positives."""
        numbers = (*self.matrix, *self.origin, *self.size, *self.window)
        return (
            len(self.matrix) == 16
            and all(math.isfinite(value) for value in numbers)
            and min(*self.size, *self.window) > 0
        )

    def to_unit(self, point: Vec3) -> tuple[float, float] | None:
        """Place de ``point`` dans l'image : fractions de la largeur et de la hauteur de la
        fenêtre (origine en bas à gauche) ; ``None`` si la projection est impossible."""
        projected = _apply(self.matrix, point.x, point.y, point.z, ahead=True)
        if projected is None:
            return None
        return tuple(  # type: ignore[return-value]
            (self.origin[axis] + (projected[axis] + 1.0) / 2.0 * self.size[axis])
            / self.window[axis]
            for axis in (0, 1)
        )

    def from_unit(self, at: tuple[float, float]) -> tuple[Vec3, Vec3] | None:
        """Points de la scène, au plus près puis au plus loin, sous la place ``at`` de l'image
        (inverse de :meth:`to_unit`) ; ``None`` si la matrice n'a pas d'inverse."""
        inverse = invert(self.matrix)
        if inverse is None or not all(math.isfinite(value) for value in at):
            return None
        ndc = [
            (at[axis] * self.window[axis] - self.origin[axis]) / self.size[axis] * 2.0 - 1.0
            for axis in (0, 1)
        ]
        near = _apply(inverse, ndc[0], ndc[1], -1.0)
        far = _apply(inverse, ndc[0], ndc[1], 1.0)
        if near is None or far is None or not all(map(math.isfinite, (*near, *far))):
            return None
        return Vec3(near[0], near[1], near[2]), Vec3(far[0], far[1], far[2])
