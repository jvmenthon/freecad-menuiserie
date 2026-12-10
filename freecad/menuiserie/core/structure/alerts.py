# SPDX-License-Identifier: LGPL-2.1-or-later
"""Alertes du panneau « Structure » (jv, 2026-12-01, maquette A) : une ligne dont l'objet est
cassé porte un triangle rouge sur son icône, et chaque ligne qui en contient (ensemble,
« Assemblages (N) ») le porte aussi, pour rester visible quand elle est repliée.

Logique pure : les alertes arrivent en ``{clé de ligne: message}`` (lues par
``features/structure_alerts``) ; ce module compte celles d'un sous-arbre.
"""

from __future__ import annotations

from collections.abc import Mapping

from freecad.menuiserie.core.structure.tree import StructureNode

__all__ = ["hidden_alerts"]


def hidden_alerts(node: StructureNode, alerts: Mapping[str, str]) -> int:
    """Nombre d'objets en alerte parmi les descendants de ``node`` (lui exclu), chacun compté une
    fois même s'il apparaît sur plusieurs lignes."""
    keys = {child.key for child in node.walk()[1:] if child.key}
    return len(keys & alerts.keys())
