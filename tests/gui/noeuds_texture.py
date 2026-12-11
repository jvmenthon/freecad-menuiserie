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
