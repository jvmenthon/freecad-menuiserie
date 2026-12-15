# SPDX-License-Identifier: LGPL-2.1-or-later
"""Caisson dans un bureau, pour la réparation des assemblages (ADR 0074, lot RA-d) : le caisson de
référence (``aides_reparation``) devient un sous-ensemble « Caisson » ; un panneau « P », membre du
parent « Bureau », est fixé par des tourillons au bout contre l'extérieur de la joue droite. Module
d'aide des tests d'intégration.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any

import pytest

from tests.integration.aides_reparation import (
    SPAN,
    THICKNESS,
    Caisson,
    build_caisson,
)

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")


@dataclass
class Desk:
    """Caisson, panneau fixé à la joue droite et les deux ensembles qui les rangent."""

    caisson: Caisson
    panel: Any
    sub: Any  # sous-ensemble « Caisson »
    parent: Any  # ensemble « Bureau » : le caisson et le panneau en sont membres

    @property
    def doc(self) -> Any:
        return self.caisson.doc


def build_desk(doc: Any, shaped: str = "T") -> Desk:
    """Bureau recalculé ; ``shaped`` : repères des pièces du caisson converties."""
    caisson = build_caisson(doc, shaped=shaped)
    panel = api.make_wood_part(100.0, 120.0, THICKNESS, "chene", mark="P", doc=doc)
    right = caisson.parts["D"].Placement.Base
    panel.Placement = App.Placement(App.Vector(right.x + THICKNESS, 0, 100), App.Rotation())
    doc.recompute()
    api.make_dowels(caisson.parts["D"], panel)
    doc.recompute()
    sub, _ = api.make_furniture(list(caisson.parts.values()), label="Caisson")
    parent, _ = api.make_furniture([sub, panel], label="Bureau")
    doc.recompute()
    return Desk(caisson, panel, sub, parent)


__all__ = ["SPAN", "Desk", "build_desk"]
