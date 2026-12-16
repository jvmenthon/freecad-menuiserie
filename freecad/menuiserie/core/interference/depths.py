# SPDX-License-Identifier: LGPL-2.1-or-later
"""Profondeur des pièces dans l'arbre « Structure » (ADR 0046), pour choisir le groupe principal."""

from __future__ import annotations

from collections.abc import Iterable

from freecad.menuiserie.core.structure.tree import NodeKind, StructureNode

__all__ = ["part_depths"]

_PART_KINDS = (NodeKind.PIECE, NodeKind.COPY)


def part_depths(roots: Iterable[StructureNode]) -> dict[str, int]:
    """Profondeur de chaque pièce (clé du nœud) : 0 à la racine, +1 par niveau d'ensemble.

    Une pièce hors ensemble est donc au niveau 0, une pièce d'un ensemble de plus haut niveau au
    niveau 1, celle de son sous-ensemble au niveau 2. Une clé qui apparaît plusieurs fois garde
    sa plus petite profondeur.
    """
    depths: dict[str, int] = {}
    stack = [(node, 0) for node in roots]
    while stack:
        node, depth = stack.pop()
        if node.kind in _PART_KINDS and node.key:
            depths[node.key] = min(depth, depths.get(node.key, depth))
        stack.extend((child, depth + 1) for child in node.children)
    return depths
