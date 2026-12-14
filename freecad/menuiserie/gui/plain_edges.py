# SPDX-License-Identifier: LGPL-2.1-or-later
"""Arêtes d'une pièce sélectionnée entière gardées dans leur couleur (ADR 0086, jv 2026-12-14).

Sélectionnée entière, une forme de FreeCAD 26.3 trace ses arêtes dans la couleur de sélection
(``SoBrepEdgeSet``, colorée sans passer par un nœud que l'atelier puisse modifier). Pour garder
le trait noir demandé par jv, un second jeu de lignes, aux mêmes indices que celui des arêtes
(champ connecté), est tracé juste après lui dans le même séparateur : il hérite du matériau et
du style des arêtes (``LineColor``, ``LineWidth``) et recouvre le tracé de la sélection, à la
même profondeur, sans la texture ni le voile de l'atelier. Il n'est actif que pendant le voile
de sélection.
"""

from __future__ import annotations

from typing import Any, Final

from pivy import coin

from freecad.menuiserie.gui.textures import TEXTURE_UNIT

__all__ = ["EDGE_SET_TYPE", "PLAIN_EDGES_NAME", "PlainEdges"]

EDGE_SET_TYPE: Final = "SoBrepEdgeSet"
PLAIN_EDGES_NAME: Final = "MenuiseriePlainEdges"

SoNode = Any


def _edge_set_parent(node: SoNode) -> tuple[SoNode, SoNode] | None:
    """Premier jeu d'arêtes de FreeCAD sous ``node`` et son groupe parent ; ``None`` sinon."""
    if not isinstance(node, coin.SoGroup):
        return None
    for index in range(node.getNumChildren()):
        child = node.getChild(index)
        if child.getTypeId().getName().getString() == EDGE_SET_TYPE:
            return node, child
        found = _edge_set_parent(child)
        if found is not None:
            return found
    return None


def _texture_unit(unit: int) -> SoNode:
    node = coin.SoTextureUnit()
    node.unit = unit
    return node


class PlainEdges:
    """Second tracé des arêtes d'un ViewObject, dans leur couleur, posé à la demande."""

    def __init__(self, root: SoNode) -> None:
        self._switch = coin.SoSwitch()
        self._switch.setName(PLAIN_EDGES_NAME)
        self._switch.whichChild = coin.SO_SWITCH_NONE
        depth = coin.SoDepthBuffer()
        depth.function = coin.SoDepthBuffer.LEQUAL  # même profondeur que le tracé recouvert
        self._lines = coin.SoIndexedLineSet()
        # Texture et voile de l'atelier (unité 1, ADR 0086) coupés : sans image, une texture
        # désactive son unité.
        for child in (depth, _texture_unit(TEXTURE_UNIT), coin.SoTexture2()):
            self._switch.addChild(child)
        for child in (_texture_unit(0), self._lines):
            self._switch.addChild(child)
        self._root = root
        self._attached = False

    def _attach(self) -> bool:
        """Insère le second tracé après le jeu d'arêtes de FreeCAD, au premier affichage : les
        modes d'affichage ne sont pas encore construits quand le ViewProvider est rattaché."""
        if not self._attached:
            found = _edge_set_parent(self._root)
            if found is not None:
                parent, edges = found
                self._lines.coordIndex.connectFrom(edges.coordIndex)
                self._lines.materialIndex.connectFrom(edges.materialIndex)
                parent.insertChild(self._switch, parent.findChild(edges) + 1)
                self._attached = True
        return self._attached

    @property
    def attached(self) -> bool:
        """Vrai si le jeu d'arêtes de FreeCAD a été trouvé et le second tracé inséré."""
        return self._attached

    @property
    def shown(self) -> bool:
        """Vrai si le second tracé est actif."""
        return bool(self._switch.whichChild.getValue() != coin.SO_SWITCH_NONE)

    def show(self) -> None:
        """Active le second tracé (sans effet s'il l'est déjà)."""
        if not self.shown and self._attach():
            self._switch.whichChild = coin.SO_SWITCH_ALL

    def hide(self) -> None:
        """Désactive le second tracé (sans effet s'il ne l'est pas)."""
        if self.shown:
            self._switch.whichChild = coin.SO_SWITCH_NONE
