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

__all__ = ["MAX_SAMPLES", "MIN_SPREAD", "REPLACE_AFTER", "PixelFit"]

Point = tuple[float, float]

MAX_SAMPLES: Final = 64  # couples gardés (les plus récents)
MIN_COUPLES: Final = 3  # deux couples tiennent toujours sur une droite, même faux
MIN_SPREAD: Final = 8.0  # écart minimal des points Qt sur un axe pour en tirer une pente
MIN_SLOPE: Final = 0.25  # pentes plausibles (rapport de pixels de 0,25 à 8, retourné ou non)
MAX_SLOPE: Final = 8.0
MAX_RESIDUAL: Final = 2.0  # écart maximal toléré d'un couple à la droite (pixels)
SAME_POINT: Final = 0.5  # deux points Qt plus proches que ceci sont le même point
REPLACE_AFTER: Final = 3  # couples hors de la droite, d'accord entre eux, pour la remplacer
MAX_COORD: Final = 1e6  # au-delà, un point ou un pixel est aberrant (écran ou vue impossible)


Lines = tuple[tuple[float, float], tuple[float, float]]


def _off(lines: Lines, point: Point, pixel: Point) -> bool:
    """Vrai si le couple s'écarte de plus de :data:`MAX_RESIDUAL` des droites ``lines``."""
    return any(
        abs(slope * point[axis] + offset - pixel[axis]) > MAX_RESIDUAL
        for axis, (slope, offset) in enumerate(lines)
    )


def _fit(samples: Sequence[tuple[Point, Point]]) -> Lines | None:
    """Droites des deux axes tirées de ``samples`` ; ``None`` si l'une manque."""
    first, second = (
        _line([s[0][axis] for s in samples], [s[1][axis] for s in samples]) for axis in (0, 1)
    )
    return None if first is None or second is None else (first, second)


def _line(points: Sequence[float], pixels: Sequence[float]) -> tuple[float, float] | None:
    """Pente et décalage des moindres carrés de ``pixels`` selon ``points`` ; ``None`` si les
    points sont trop groupés, la pente invraisemblable ou les couples trop dispersés."""
    count = len(points)
    if count < MIN_COUPLES or max(points) - min(points) < MIN_SPREAD:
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
        self._lines: Lines | None = None
        self._outliers: list[tuple[Point, Point]] = []  # couples hors de la droite, en attente

    def add(self, point: Point, pixel: Point) -> None:
        """Couple observé : ``point`` (Qt, à l'écran) s'affiche au pixel ``pixel`` de la vue.
        Un couple non fini ou démesuré est ignoré. Un couple qui contredit la droite apprise est
        mis de côté : un seul (mouvement mal apparié) ne change rien ; :data:`REPLACE_AFTER`
        d'accord entre eux (vue déplacée ou redimensionnée, écran changé) remplacent les anciens."""
        if not all(math.isfinite(v) and abs(v) < MAX_COORD for v in (*point, *pixel)):
            return
        if self._lines is not None and _off(self._lines, point, pixel):
            self._outliers.append((point, pixel))
            if len(self._outliers) < REPLACE_AFTER:
                return
            replacement = _fit(self._outliers)
            if replacement is None:  # désaccord : le plus ancien est oublié
                self._outliers.pop(0)
                return
            self._samples.clear()
            self._samples.extend(self._outliers)
            self._outliers.clear()
            self._lines = replacement
            return
        self._outliers.clear()
        self._samples.append((point, pixel))
        self._lines = _fit(self._samples) or self._without_one()

    def _without_one(self) -> Lines | None:
        """Droites des couples retenus sauf un, quand un seul couple faux (appris avant toute
        droite) les empêche ; ce couple est alors oublié."""
        samples = list(self._samples)
        spreads = (
            max(s[0][axis] for s in samples) - min(s[0][axis] for s in samples) for axis in (0, 1)
        )
        if len(samples) < REPLACE_AFTER or min(spreads) < MIN_SPREAD:  # souris presque immobile
            return None
        for index in range(len(samples)):
            rest = samples[:index] + samples[index + 1 :]
            lines = _fit(rest)
            if lines is not None:
                self._samples = deque(rest, maxlen=MAX_SAMPLES)
                return lines
        return None

    def pixel(self, point: Point) -> Point | None:
        """Pixel de la vue du point Qt ``point`` : celui d'un couple observé au même point, sinon
        celui de la droite apprise ; ``None`` sans l'un ni l'autre (ou point non fini)."""
        if not all(math.isfinite(value) for value in point):
            return None
        for seen, pixel in reversed(self._samples):  # couples retenus seulement
            if math.dist(seen, point) < SAME_POINT:
                return pixel
        if self._lines is None:
            return None
        (slope_x, offset_x), (slope_y, offset_y) = self._lines
        return slope_x * point[0] + offset_x, slope_y * point[1] + offset_y

    def point(self, pixel: Point) -> Point | None:
        """Point Qt sous le pixel ``pixel`` de la vue (inverse de :meth:`pixel`) ; ``None`` sans
        droite apprise."""
        if self._lines is None or not all(math.isfinite(value) for value in pixel):
            return None
        (slope_x, offset_x), (slope_y, offset_y) = self._lines
        return (pixel[0] - offset_x) / slope_x, (pixel[1] - offset_y) / slope_y

    def clear(self) -> None:
        """Couples oubliés (vue fermée ou changée)."""
        self._samples.clear()
        self._outliers.clear()
        self._lines = None
