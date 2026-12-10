# SPDX-License-Identifier: LGPL-2.1-or-later
"""Alertes du panneau « Structure » : nombre d'objets cassés d'un sous-arbre (maquette A)."""

from __future__ import annotations

from freecad.menuiserie.core.structure.alerts import hidden_alerts
from freecad.menuiserie.core.structure.tree import NodeKind, StructureNode

JOINT = StructureNode(NodeKind.JOINT, "Tourillons", "J1")
ASSEMBLAGES = StructureNode(NodeKind.JOINTS, "Assemblages (2)", "", children=(JOINT,))
PIECE = StructureNode(NodeKind.PIECE, "Étagère", "P1")
BUFFET = StructureNode(NodeKind.FURNITURE, "Buffet", "F1", children=(PIECE, ASSEMBLAGES))


def test_rien_de_casse() -> None:
    assert hidden_alerts(BUFFET, {}) == 0


def test_la_ligne_elle_meme_n_est_pas_comptee() -> None:
    assert hidden_alerts(JOINT, {"J1": "erreur"}) == 0
    assert hidden_alerts(BUFFET, {"F1": "erreur"}) == 0


def test_descendants_a_toute_profondeur() -> None:
    alerts = {"J1": "Les pièces ne se touchent pas.", "P1": "dessin changé"}
    assert hidden_alerts(ASSEMBLAGES, alerts) == 1
    assert hidden_alerts(BUFFET, alerts) == 2


def test_un_objet_sur_deux_lignes_compte_une_fois() -> None:
    double = StructureNode(NodeKind.FURNITURE, "Buffet", "F1", children=(PIECE, PIECE))
    assert hidden_alerts(double, {"P1": "x"}) == 1


def test_cle_inconnue_ignoree() -> None:
    assert hidden_alerts(BUFFET, {"autre": "x"}) == 0
