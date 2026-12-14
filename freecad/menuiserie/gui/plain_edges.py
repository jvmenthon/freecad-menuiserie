# SPDX-License-Identifier: LGPL-2.1-or-later
"""Arêtes d'une pièce sélectionnée entière gardées dans leur couleur (ADR 0086, jv 2026-12-14).

Sélectionnée entière, une forme de FreeCAD 26.3 trace ses arêtes dans la couleur de sélection
(``SoBrepEdgeSet``, colorée sans passer par un nœud que l'atelier puisse modifier). Pour garder
le trait noir demandé par jv, un second jeu de lignes, aux mêmes indices que celui des arêtes
(champ connecté), est tracé juste après lui dans le même séparateur : il hérite du matériau et
du style des arêtes (``LineColor``, ``LineWidth``) et recouvre le tracé de la sélection, à la
même profondeur, sans la texture ni le voile de l'atelier, dans son propre séparateur (rien ne
déborde sur les nœuds suivants). Il n'est actif que pendant le voile de sélection.

Le jeu d'arêtes est cherché au premier affichage (les modes d'affichage ne sont pas encore
construits quand le ViewProvider est rattaché) et contrôlé à chaque affichage : si FreeCAD a
reconstruit ses nœuds, le second tracé est détaché (champs déconnectés, nœud retiré) puis
rattaché au nouveau jeu d'arêtes.
"""

from __future__ import annotations

from typing import Any, Final

from pivy import coin

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.gui.textures import TEXTURE_UNIT, texture_unit

__all__ = ["EDGE_SET_TYPE", "PLAIN_EDGES_NAME", "PlainEdges"]

EDGE_SET_TYPE: Final = "SoBrepEdgeSet"
PLAIN_EDGES_NAME: Final = "MenuiseriePlainEdges"
# Profondeur du parcours : les arêtes de FreeCAD sont à 3 niveaux sous la racine du ViewObject.
_MAX_DEPTH: Final = 8
_NOT_FOUND: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Arêtes de FreeCAD ({node}) introuvables : arêtes de la pièce sélectionnée tracées dans la "
    "couleur de sélection.",
)

SoNode = Any


def _edge_set_parent(root: SoNode) -> tuple[SoNode, SoNode] | None:
    """Premier jeu d'arêtes de FreeCAD sous ``root`` (profondeur bornée, groupes partagés vus
    une seule fois) et son groupe parent ; ``None`` s'il n'y en a pas."""
    stack: list[tuple[SoNode, int]] = [(root, 0)]
    seen: set[int] = set()
    while stack:
        node, depth = stack.pop()
        if depth >= _MAX_DEPTH or not isinstance(node, coin.SoGroup):
            continue
        key = int(node.this)  # adresse du nœud : un nouvel objet Python à chaque getChild
        children = [node.getChild(index) for index in range(node.getNumChildren())]
        for child in children:
            if child.getTypeId().getName().getString() == EDGE_SET_TYPE:
                return node, child
        if key in seen:
            continue
        seen.add(key)
        stack.extend((child, depth + 1) for child in reversed(children))
    return None


class PlainEdges:
    """Second tracé des arêtes d'un ViewObject, dans leur couleur, posé à la demande."""

    def __init__(self, root: SoNode) -> None:
        self._root = root
        self._switch = coin.SoSwitch()
        self._switch.setName(PLAIN_EDGES_NAME)
        self._switch.whichChild = coin.SO_SWITCH_NONE
        depth = coin.SoDepthBuffer()
        depth.function = coin.SoDepthBuffer.LEQUAL  # même profondeur que le tracé recouvert
        self._lines = coin.SoIndexedLineSet()
        # Texture et voile de l'atelier (unité 1, ADR 0086) coupés : sans image, une texture
        # désactive son unité. Le séparateur rend l'état Coin aux nœuds suivants.
        group = coin.SoSeparator()
        for child in (depth, texture_unit(TEXTURE_UNIT), coin.SoTexture2(), texture_unit(0)):
            group.addChild(child)
        group.addChild(self._lines)
        self._switch.addChild(group)
        self._parent: SoNode = None
        self._edges: SoNode = None
        self._warned = False

    @property
    def attached(self) -> bool:
        """Vrai si le second tracé est inséré après un jeu d'arêtes de FreeCAD."""
        return self._parent is not None

    @property
    def shown(self) -> bool:
        """Vrai si le second tracé est actif."""
        return bool(self._switch.whichChild.getValue() != coin.SO_SWITCH_NONE)

    def show(self) -> None:
        """Active le second tracé, rattaché au jeu d'arêtes courant de FreeCAD."""
        if not self._current() and not self._attach():
            return
        if not self.shown:
            self._switch.whichChild = coin.SO_SWITCH_ALL

    def hide(self) -> None:
        """Désactive le second tracé (sans effet s'il ne l'est pas)."""
        if self.shown:
            self._switch.whichChild = coin.SO_SWITCH_NONE

    def detach(self) -> None:
        """Retire le second tracé du graphe de FreeCAD et défait les connexions de champs.

        Utile seulement quand FreeCAD reconstruit ses arêtes : à la suppression du ViewProvider,
        Coin défait lui-même les connexions et libère le second tracé avec le graphe."""
        self._lines.coordIndex.disconnect()
        self._lines.materialIndex.disconnect()
        if self._parent is not None:
            index = self._parent.findChild(self._switch)
            if index >= 0:
                self._parent.removeChild(index)
        self._parent = self._edges = None

    def _current(self) -> bool:
        """Vrai si le second tracé suit encore, dans le graphe, le jeu d'arêtes de FreeCAD ;
        sinon (nœuds reconstruits) il est détaché."""
        if self._parent is None:
            return False
        found = _edge_set_parent(self._root)
        edges_index = self._parent.findChild(self._edges)
        in_place = edges_index >= 0 and self._parent.findChild(self._switch) == edges_index + 1
        if in_place and found == (self._parent, self._edges):
            return True
        self.detach()
        return False

    def _attach(self) -> bool:
        """Insère le second tracé juste après le jeu d'arêtes de FreeCAD."""
        found = _edge_set_parent(self._root)
        if found is None:
            if not self._warned:
                self._warned = True
                report_warning(translated(_NOT_FOUND, {"node": EDGE_SET_TYPE}))
            return False
        parent, edges = found
        self._warned = False  # une nouvelle perte sera signalée
        self._lines.coordIndex.connectFrom(edges.coordIndex)
        self._lines.materialIndex.connectFrom(edges.materialIndex)
        parent.insertChild(self._switch, parent.findChild(edges) + 1)
        self._parent, self._edges = parent, edges
        return True
