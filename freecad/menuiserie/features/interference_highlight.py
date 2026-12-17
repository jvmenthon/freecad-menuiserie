# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formes à mettre en évidence pour une paire de pièces de la vérification (ADR 0085).

Lecture seule : le volume commun et les faces de contact sont calculés à partir des formes
globales gardées par la vérification (:attr:`CheckedPart.shape`) et rendus en triangles dans le
repère du document. Rien n'est ajouté au document : la vue 3D les dessine par des nœuds Coin
temporaires (``gui/interference_highlight.py``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

import Part

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.interference.engine import CheckedPart
from freecad.menuiserie.features.interference_occ import common_solids, contact_faces

__all__ = ["PairHighlight", "Triangle", "pair_highlight"]

Triangle = tuple[Vec3, Vec3, Vec3]
_TESSELLATION_MM: Final = 0.5  # écart maximal entre la surface et ses triangles


@dataclass(frozen=True)
class PairHighlight:
    """Triangles du volume commun (rouge) et des faces de contact (orange) d'une paire."""

    common: tuple[Triangle, ...] = ()
    contact: tuple[Triangle, ...] = ()

    @property
    def empty(self) -> bool:
        """Vrai si rien n'est à dessiner (paire à jeu, ou calcul impossible)."""
        return not self.common and not self.contact


def _triangles(shape: Any) -> tuple[Triangle, ...]:
    """Triangles de ``shape`` ; aucun si la forme ne se découpe pas."""
    try:
        vertices, facets = shape.tessellate(_TESSELLATION_MM)
    except (Part.OCCError, RuntimeError, ValueError):
        return ()
    points = [Vec3(v.x, v.y, v.z) for v in vertices]
    return tuple((points[a], points[b], points[c]) for a, b, c in facets)


def pair_highlight(first: CheckedPart, second: CheckedPart, tolerance_mm: float) -> PairHighlight:
    """Volume commun et faces de contact de la paire (``tolerance_mm`` : tolérance de contact)."""
    if first.shape is None or second.shape is None:
        return PairHighlight()
    common = common_solids(first.shape, second.shape)
    faces = contact_faces(first.shape, second.shape, tolerance_mm)
    return PairHighlight(
        common=() if common is None else _triangles(common),
        contact=tuple(triangle for face in faces for triangle in _triangles(face)),
    )
