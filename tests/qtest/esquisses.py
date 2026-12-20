# SPDX-License-Identifier: LGPL-2.1-or-later
"""Esquisses de test partagées par les scénarios QTest (découpes par esquisse)."""

from __future__ import annotations

from typing import Any

import FreeCAD as App
import Part
import Sketcher


def rectangle_droit(esquisse: Any, coins: list[App.Vector]) -> None:
    """Quatre segments joints d'un rectangle de ``coins`` (dans l'ordre), côtés horizontaux et
    verticaux ; les cotes sont ajoutées par l'appelant."""
    for rang in range(4):
        esquisse.addGeometry(Part.LineSegment(coins[rang], coins[(rang + 1) % 4]), False)
    for rang in range(4):
        esquisse.addConstraint(Sketcher.Constraint("Coincident", rang, 2, (rang + 1) % 4, 1))
    esquisse.addConstraint(Sketcher.Constraint("Horizontal", 0))
    esquisse.addConstraint(Sketcher.Constraint("Horizontal", 2))
    esquisse.addConstraint(Sketcher.Constraint("Vertical", 1))
    esquisse.addConstraint(Sketcher.Constraint("Vertical", 3))
