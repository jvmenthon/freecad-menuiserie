# SPDX-License-Identifier: LGPL-2.1-or-later
"""Mise en évidence 3D de la ligne choisie du tableau de la vérification (ADR 0085).

Le volume commun est dessiné en rouge et la face de contact en orange par des nœuds Coin
temporaires (:class:`~freecad.menuiserie.gui.drag.overlay.Overlay`) : rien n'est écrit dans le
document, aucune entrée d'annulation. Le dessin est retiré à la fermeture du tableau, au changement
de ligne et à la fermeture du document.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.interference import CheckedPart, PairKey
from freecad.menuiserie.features.interference_highlight import (
    PairHighlight,
    Triangle,
    pair_highlight,
)
from freecad.menuiserie.gui.camera import scene_graph
from freecad.menuiserie.gui.drag.drawing import Color, Drawing, Solid
from freecad.menuiserie.gui.drag.overlay import Overlay

__all__ = ["MAX_PAIRS", "NODE_NAME", "PairOverlay", "highlight_drawing", "merged_highlight"]

NODE_NAME: Final = "MenuiserieInterference"
MAX_PAIRS: Final = 12  # paires dessinées au plus pour une ligne (un groupe non tenu en a peu)
RED: Final[Color] = (0.80, 0.0, 0.0)  # volume commun
ORANGE: Final[Color] = (0.96, 0.47, 0.0)  # face de contact
_COMMON_TRANSPARENCY: Final = 0.35
_CONTACT_TRANSPARENCY: Final = 0.2


def merged_highlight(
    parts: Mapping[str, CheckedPart], pairs: Iterable[PairKey], tolerance_mm: float
) -> PairHighlight:
    """Mise en évidence cumulée de ``pairs`` (les paires dont une pièce n'est plus connue sont
    ignorées ; au plus :data:`MAX_PAIRS` paires)."""
    common: list[Triangle] = []
    contact: list[Triangle] = []
    drawn = 0
    for first, second in pairs:
        if first not in parts or second not in parts or drawn >= MAX_PAIRS:
            continue
        found = pair_highlight(parts[first], parts[second], tolerance_mm)
        common += found.common
        contact += found.contact
        drawn += 1
    return PairHighlight(tuple(common), tuple(contact))


def _faces(triangles: Iterable[Triangle]) -> tuple[tuple[Vec3, ...], ...]:
    return tuple(tuple(triangle) for triangle in triangles)


def highlight_drawing(highlight: PairHighlight) -> Drawing:
    """Dessin du volume commun (rouge) et des faces de contact (orange), dans le repère du
    document."""
    solids = []
    if highlight.common:
        solids.append(Solid(RED, _faces(highlight.common), _COMMON_TRANSPARENCY))
    if highlight.contact:
        solids.append(Solid(ORANGE, _faces(highlight.contact), _CONTACT_TRANSPARENCY))
    return Drawing(solids=tuple(solids))


class PairOverlay:
    """Incrustation de la ligne choisie, posée sur la vue 3D du document ``doc_name``."""

    def __init__(self) -> None:
        self._overlay: Overlay | None = None

    @property
    def shown(self) -> bool:
        """Vrai si un dessin est posé sur une vue."""
        return self._overlay is not None and self._overlay.shows()

    def show(self, doc_name: str, highlight: PairHighlight) -> None:
        """Remplace la mise en évidence par celle de ``highlight`` (rien à dessiner : retirée)."""
        self.clear()
        root = scene_graph(doc_name)
        if root is None or highlight.empty:
            return
        overlay = Overlay(root, NODE_NAME)
        overlay.draw(highlight_drawing(highlight))
        self._overlay = overlay

    def clear(self) -> None:
        """Retire la mise en évidence (sans effet s'il n'y en a pas)."""
        overlay, self._overlay = self._overlay, None
        if overlay is not None:
            overlay.remove()
