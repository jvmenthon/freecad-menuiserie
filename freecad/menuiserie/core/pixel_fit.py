# SPDX-License-Identifier: LGPL-2.1-or-later
"""Correspondance apprise entre les points Qt du pointeur et les pixels de la vue 3D.

FreeCAD convertit lui-même chaque mouvement de la souris en évènement Coin, dans le repère où il
dessine la scène (celui de sa sélection). :class:`PixelFit` retient des couples (point Qt à
l'écran, pixel Coin) observés pendant les survols et en déduit, axe par axe, la droite
``pixel = pente * point + décalage`` : un clic est ensuite converti exactement comme FreeCAD le
ferait, quelle que soit l'échelle de l'écran annoncée par Qt (retour de jv du 2026-12-15).

Module pur : aucun import de FreeCAD, de Qt ni de pivy. Unités : points Qt et pixels de la vue.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence
from typing import Final

__all__ = ["MAX_SAMPLES", "MIN_SPREAD", "PixelFit"]

Point = tuple[float, float]

MAX_SAMPLES: Final = 64  # couples gardés (les plus récents)
MIN_SPREAD: Final = 8.0  # écart minimal des points Qt sur un axe pour en tirer une pente
MIN_SLOPE: Final = 0.25  # pentes plausibles (rapport de pixels de 0,25 à 8, retourné ou non)
MAX_SLOPE: Final = 8.0
MAX_RESIDUAL: Final = 2.0  # écart maximal toléré d'un couple à la droite (pixels)
SAME_POINT: Final = 0.5  # deux points Qt plus proches que ceci sont le même point


def _line(points: Sequence[float], pixels: Sequence[float]) -> tuple[float, float] | None:
    """Pente et décalage des moindres carrés de ``pixels`` selon ``points`` ; ``None`` si les
    points sont trop groupés, la pente invraisemblable ou les couples trop dispersés."""
    count = len(points)
    if count < 2 or max(points) - min(points) < MIN_SPREAD:
        return None
    mean_p, mean_q = sum(points) / count, sum(pixels) / count
    spread = sum((p - mean_p) ** 2 for p in points)
    slope = sum((p - mean_p) * (q - mean_q) for p, q in zip(points, pixels, strict=True)) / spread
    if not MIN_SLOPE <= abs(slope) <= MAX_SLOPE:
        return None
    offset = mean_q - slope * mean_p
    worst = max(abs(slope * p + offset - q) for p, q in zip(points, pixels, strict=True))
    return (slope, offset) if worst <= MAX_RESIDUAL else None


class PixelFit:
    """Couples (point Qt, pixel de la vue) observés, et conversion d'un point Qt en pixel."""

    def __init__(self) -> None:
        self._samples: deque[tuple[Point, Point]] = deque(maxlen=MAX_SAMPLES)
        self._lines: tuple[tuple[float, float], tuple[float, float]] | None = None

    def add(self, point: Point, pixel: Point) -> None:
        """Couple observé : ``point`` (Qt, à l'écran) s'affiche au pixel ``pixel`` de la vue.
        Un couple non fini est ignoré ; un couple qui contredit la droite apprise (vue déplacée,
        écran changé) efface les anciens."""
        if not all(math.isfinite(value) for value in (*point, *pixel)):
            return
        if self._off_line(point, pixel):
            self._samples.clear()
        self._samples.append((point, pixel))
        self._lines = self._fit()

    def _off_line(self, point: Point, pixel: Point) -> bool:
        return self._lines is not None and any(
            abs(slope * point[axis] + offset - pixel[axis]) > MAX_RESIDUAL
            for axis, (slope, offset) in enumerate(self._lines)
        )

    def _fit(self) -> tuple[tuple[float, float], tuple[float, float]] | None:
        lines = [
            _line([s[0][axis] for s in self._samples], [s[1][axis] for s in self._samples])
            for axis in (0, 1)
        ]
        first, second = lines
        return None if first is None or second is None else (first, second)

    def pixel(self, point: Point) -> Point | None:
        """Pixel de la vue du point Qt ``point`` : celui d'un couple observé au même point, sinon
        celui de la droite apprise ; ``None`` sans l'un ni l'autre (ou point non fini)."""
        if not all(math.isfinite(value) for value in point):
            return None
        for seen, pixel in reversed(self._samples):
            if math.dist(seen, point) < SAME_POINT:
                return pixel
        if self._lines is None:
            return None
        return tuple(  # type: ignore[return-value]
            slope * point[axis] + offset for axis, (slope, offset) in enumerate(self._lines)
        )

    def point(self, pixel: Point) -> Point | None:
        """Point Qt sous le pixel ``pixel`` de la vue (inverse de :meth:`pixel`) ; ``None`` sans
        droite apprise."""
        if self._lines is None or not all(math.isfinite(value) for value in pixel):
            return None
        return tuple(  # type: ignore[return-value]
            (pixel[axis] - offset) / slope for axis, (slope, offset) in enumerate(self._lines)
        )

    def clear(self) -> None:
        """Couples oubliés (vue fermée ou changée)."""
        self._samples.clear()
        self._lines = None
