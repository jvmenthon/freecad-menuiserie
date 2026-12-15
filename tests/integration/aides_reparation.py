# SPDX-License-Identifier: LGPL-2.1-or-later
"""Caisson de référence de la réparation des assemblages (ADR 0074, lot RA-c) : deux joues G et D
(épaisseur selon X), un dessus S, une tablette T et un fond F entre elles, chacun assemblé aux
joues par un tenon-mortaise. Chaque pièce est une pièce de bois ou, si on le demande, une pièce en
bois tirée d'une esquisse (même encombrement). Module d'aide des tests d'intégration.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import pytest

from tests.integration.test_piece_en_bois import rectangle

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

THICKNESS = 20.0
WIDTH = 120.0
SPAN = 320.0  # distance entre les joues
HEIGHT = 200.0
SIDE = (HEIGHT, WIDTH, THICKNESS)  # joue : longueur selon -Z, épaisseur selon +X
SHELF = (SPAN, WIDTH, THICKNESS)
STAND = App.Rotation(App.Vector(0, 1, 0), 90)  # épaisseur de la joue selon +X, longueur selon -Z
# repère -> (cotes, placement) ; les joues touchent les bouts des planches horizontales
LAYOUT = {
    "G": (SIDE, App.Placement(App.Vector(0, 0, HEIGHT), STAND)),
    "D": (SIDE, App.Placement(App.Vector(THICKNESS + SPAN, 0, HEIGHT), STAND)),
    "S": (SHELF, App.Placement(App.Vector(THICKNESS, 0, 180), App.Rotation())),
    "T": (SHELF, App.Placement(App.Vector(THICKNESS, 0, 100), App.Rotation())),
    "F": (SHELF, App.Placement(App.Vector(THICKNESS, 0, 0), App.Rotation())),
}
JOINTS = (("G", "S"), ("G", "T"), ("G", "F"), ("D", "S"), ("D", "T"), ("D", "F"))


@dataclass
class Caisson:
    """Pièces par repère, esquisses des pièces en bois, assemblages par (hôte, invitée)."""

    doc: Any
    parts: dict[str, Any]
    sketches: dict[str, Any]
    joints: dict[tuple[str, str], Any]

    def x_range(self, mark: str) -> tuple[float, float]:
        """Étendue de la pièce brute de ``mark`` selon X (repère global)."""
        box = self.parts[mark].Shape.BoundBox
        return round(box.XMin, 3), round(box.XMax, 3)

    def sizes(self, mark: str) -> tuple[float, float, float]:
        part = self.parts[mark]
        return (part.Length.Value, part.Width.Value, part.Thickness.Value)


def sketch_piece(
    doc: Any, mark: str, size: tuple[float, float, float], where: Any
) -> tuple[Any, Any]:
    """Esquisse rectangulaire de ``size`` et pièce en bois qui en est tirée, posée en ``where``."""
    sketch = doc.addObject("Sketcher::SketchObject", f"Profil{mark}")
    rectangle(sketch, size[0], size[1])
    doc.recompute()
    part = api.make_shaped_part(sketch, mark=mark, profile_thickness=size[2])
    part.Placement = where
    doc.recompute()
    return sketch, part


def build_caisson(doc: Any, shaped: Iterable[str] = (), joints: bool = True) -> Caisson:
    """Caisson de référence recalculé ; les repères de ``shaped`` sont des pièces en bois."""
    caisson = Caisson(doc, {}, {}, {})
    for mark, (size, where) in LAYOUT.items():
        if mark in shaped:
            caisson.sketches[mark], caisson.parts[mark] = sketch_piece(doc, mark, size, where)
        else:
            part = api.make_wood_part(*size, "chene", mark=mark, doc=doc)
            part.Placement = where
            caisson.parts[mark] = part
    doc.recompute()
    for host, guest in JOINTS if joints else ():
        caisson.joints[host, guest] = api.make_mortise_tenon(
            caisson.parts[host], caisson.parts[guest]
        )
    doc.recompute()
    return caisson
