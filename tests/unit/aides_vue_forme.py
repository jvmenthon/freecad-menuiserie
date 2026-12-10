# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vue de dessus simulée pour les tests du contrôleur de forme (``ShapeEditor``)."""

from __future__ import annotations


class Dessus:
    """Vue de dessus simulée : 1 pixel par mm, origine au coin (0, 0) de la face."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel

    def mm(self, pixels: float) -> float:
        return pixels
