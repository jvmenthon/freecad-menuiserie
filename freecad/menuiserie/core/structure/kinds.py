# SPDX-License-Identifier: LGPL-2.1-or-later
"""Genres de ligne du panneau « Structure » (ADR 0046) qu'on glisse ou qui refusent un dépôt,
sans FreeCAD ni Qt (sortis de ``actions.py``, revue du 2026-12-18)."""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.structure.tree import NodeKind

__all__ = ["DRAGGABLE_KINDS", "NO_DROP_KINDS"]

# Lignes qu'on glisse : les pièces et les ensembles (pas les assemblages).
DRAGGABLE_KINDS: Final = frozenset({NodeKind.PIECE, NodeKind.FURNITURE})
# Lignes qui ne reçoivent jamais de dépôt (une répétition gère ses copies, les autres objets
# ne se touchent pas) : y glisser une pièce est refusé, pas interprété comme « hors ensemble ».
NO_DROP_KINDS: Final = frozenset(
    {
        NodeKind.REPEAT,
        NodeKind.COPY,
        NodeKind.CUTLIST,
        NodeKind.MACHINING,
        NodeKind.OTHERS,
        NodeKind.OTHER,
        NodeKind.LEFTOVERS,
        NodeKind.LEFTOVER,
    }
)
