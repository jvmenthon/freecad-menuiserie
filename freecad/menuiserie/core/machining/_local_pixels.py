# SPDX-License-Identifier: LGPL-2.1-or-later
"""Écart en pixels entre le curseur et un point de la face, lu par le même chemin que le
glissement des poignées : le point de la face sous le curseur (``to_plane``).

Les clics sur les étiquettes et les cercles des poignées ne passent plus par la projection d'un
point de la face vers l'écran (``to_screen``) : sous Windows, elle peut s'écarter de l'image
dessinée (traces de jv du 2026-12-16 et du 2026-12-17), alors que le point sous le curseur est
celui que FreeCAD lui-même donne et que le glissement suit fidèlement. Autour du curseur, la
face se lit comme une application affine des pixels : trois points sous le curseur suffisent à
l'inverser (exact en caméra orthogonale, au dixième de pixel près en perspective sur la
distance d'une étiquette).
"""

from __future__ import annotations

import math
from typing import Final, Protocol

from freecad.menuiserie.core._extrusion import Point2

__all__ = ["LocalPixels", "PlaneReader"]

STEP_PX: Final = 8.0  # écart (pixels) des points relus autour du curseur
_MIN_DET: Final = 1e-9  # face vue de chant : aucun écart lisible (rapport à l'échelle²)


class PlaneReader(Protocol):
    """La vue vue par les gestes : point (u, v) de la face sous un pixel."""

    def to_plane(self, pixel: Point2) -> Point2 | None:
        """Point (u, v) de la face sous le pixel ; ``None`` si la vue est de chant."""


class LocalPixels:
    """Pixels de la vue autour du curseur ``pixel`` : :meth:`offset` donne l'écart en pixels
    entre le curseur et un point de la face, ``None`` si la face ne se lit pas sous lui."""

    def __init__(self, screen: PlaneReader, pixel: Point2) -> None:
        x, y = pixel
        self._base = screen.to_plane(pixel)
        right = screen.to_plane((x + STEP_PX, y))
        up = screen.to_plane((x, y + STEP_PX))
        self._inverse: tuple[float, float, float, float] | None = None
        if self._base is None or right is None or up is None:
            return
        a, c = (right[0] - self._base[0]) / STEP_PX, (right[1] - self._base[1]) / STEP_PX
        b, d = (up[0] - self._base[0]) / STEP_PX, (up[1] - self._base[1]) / STEP_PX
        det = a * d - b * c
        scale = max(a * a + c * c, b * b + d * d)  # seuil relatif : juste à tout zoom
        if math.isfinite(det) and math.isfinite(scale) and abs(det) > _MIN_DET * scale:
            self._inverse = (d / det, -b / det, -c / det, a / det)

    @property
    def at(self) -> Point2 | None:
        """Point (u, v) de la face sous le curseur, ``None`` s'il ne se lit pas."""
        return self._base

    def offset(self, at: Point2) -> Point2 | None:
        """Écart (pixels, x vers la droite, y vers le haut) du point ``at`` de la face par
        rapport au curseur ; ``None`` sans lecture possible."""
        if self._inverse is None or self._base is None:
            return None
        du, dv = at[0] - self._base[0], at[1] - self._base[1]
        p, q, r, s = self._inverse
        dx, dy = p * du + q * dv, r * du + s * dv
        return (dx, dy) if math.isfinite(dx) and math.isfinite(dy) else None

    def distance(self, at: Point2) -> float:
        """Distance en pixels entre le curseur et le point ``at`` (infinie sans lecture)."""
        gap = self.offset(at)
        return math.inf if gap is None else math.hypot(*gap)

    def within(self, at: Point2, half_width: float, half_height: float) -> bool:
        """Vrai si le curseur est dans le rectangle centré sur ``at`` (demi-côtés en pixels)."""
        gap = self.offset(at)
        return gap is not None and abs(gap[0]) <= half_width and abs(gap[1]) <= half_height
