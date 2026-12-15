# SPDX-License-Identifier: LGPL-2.1-or-later
"""Accès aux nœuds de texture d'une pièce dans le graphe de scène, partagé par les vérifications
d'interface et les scénarios QTest (``verifier_atelier.py`` s'exécute à l'import et ne peut pas
être importé par un scénario)."""

from __future__ import annotations

from typing import Any

SWITCH = "MenuiserieTexture"


def commutateur(vobj: Any) -> Any:
    """Le ``SoSwitch`` « MenuiserieTexture » de ``vobj.RootNode``, ou ``None``."""
    racine = vobj.RootNode
    for index in range(racine.getNumChildren()):
        enfant = racine.getChild(index)
        if enfant.getName().getString() == SWITCH:
            return enfant
    return None


def voile_pose(vobj: Any) -> bool:
    """Vrai si le voile de sélection de la pièce affichée par ``vobj`` est posé (ADR 0086)."""
    from freecad.menuiserie.gui.textures import VEIL_INDEX

    switch = commutateur(vobj)
    if switch is None:
        return False
    return bool(switch.getChild(0).getChild(VEIL_INDEX).whichChild.getValue() == 0)


def traces_des_aretes(vobj: Any) -> list[tuple[Any, Any]]:
    """Seconds tracés des arêtes (ADR 0086) sous ``vobj.RootNode`` : couples (switch, parent),
    chacun une fois (le séparateur des arêtes de FreeCAD sert à deux modes d'affichage)."""
    from pivy import coin

    from freecad.menuiserie.gui.plain_edges import PLAIN_EDGES_NAME

    recherche = coin.SoSearchAction()
    recherche.setName(PLAIN_EDGES_NAME)
    recherche.setInterest(coin.SoSearchAction.ALL)
    recherche.setSearchingAll(True)
    recherche.apply(vobj.RootNode)
    chemins = recherche.getPaths()
    traces: dict[int, tuple[Any, Any]] = {}
    for index in range(chemins.getLength()):
        switch = chemins[index].getTail()
        traces.setdefault(int(switch.this), (switch, chemins[index].getNodeFromTail(1)))
    return list(traces.values())


def aretes_gardees(vobj: Any) -> bool:
    """Vrai si un second tracé des arêtes de la pièce est actif (ADR 0086)."""
    from pivy import coin

    return any(
        switch.whichChild.getValue() != coin.SO_SWITCH_NONE for switch, _ in traces_des_aretes(vobj)
    )
