# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Structure » : les usinages sous leur pièce (demande de jv du 2026-12-18)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

from freecad.menuiserie.core.structure.actions import DRAGGABLE_KINDS, NO_DROP_KINDS
from freecad.menuiserie.core.structure.highlight import scope_of
from freecad.menuiserie.core.structure.icons import (
    DRILL_SUBTYPE,
    FOOTPRINT_SUBTYPE,
    icon_name,
)
from freecad.menuiserie.core.structure.tree import NodeKind, StructureNode, build_structure
from tests.unit.test_structure_arbre import FakeSource
from tests.unit.test_structure_orphelins import AllObjects


class AvecUsinages(FakeSource):
    """Le plateau P1 a un perçage et une découpe ; la planche hors ensemble, une empreinte."""

    LABELS: ClassVar[dict[str, str]] = {
        **FakeSource.LABELS,
        "M1": "Perçage",
        "M2": "Découpe",
        "M3": "Empreinte",
    }
    SUBTYPES: ClassVar[dict[str, str]] = {"M1": DRILL_SUBTYPE, "M3": FOOTPRINT_SUBTYPE}

    def subtype(self, key: str) -> str:
        return self.SUBTYPES.get(key, "")


class ExtrasUsinages(AllObjects):
    def machinings(self, piece: str) -> Sequence[str]:
        return {"P1": ["M1", "M2"], "Loose": ["M3"]}.get(piece, [])


def _tree() -> tuple[StructureNode, ...]:
    keys = [*FakeSource.LABELS, "M1", "M2", "M3"]
    return build_structure(AvecUsinages(), ExtrasUsinages(keys))


def _node(key: str) -> StructureNode:
    return next(node for root in _tree() for node in root.walk() if node.key == key)


def test_usinages_sous_leur_piece_replies() -> None:
    plateau = _node("P1")
    assert plateau.kind is NodeKind.PIECE and not plateau.expanded
    assert [(child.kind, child.key, child.label) for child in plateau.children] == [
        (NodeKind.MACHINING, "M1", "Perçage"),
        (NodeKind.MACHINING, "M2", "Découpe"),
    ]
    assert [child.key for child in _node("Loose").children] == ["M3"]


def test_piece_sans_usinage_reste_une_feuille() -> None:
    joue = _node("P2")
    assert joue.children == () and joue.expanded


def test_usinages_plus_dans_les_autres_objets_de_l_atelier() -> None:
    leftovers = [node for node in _tree() if node.kind is NodeKind.LEFTOVERS]
    assert leftovers == []
    shown = [node.key for root in _tree() for node in root.walk() if node.key]
    assert sorted(key for key in shown if key.startswith("M")) == ["M1", "M2", "M3"]


def test_icone_de_la_commande_de_chaque_usinage() -> None:
    assert icon_name(NodeKind.MACHINING, DRILL_SUBTYPE) == "Menuiserie_Drill.svg"
    assert icon_name(NodeKind.MACHINING, FOOTPRINT_SUBTYPE) == "Menuiserie_Footprint.svg"
    assert icon_name(NodeKind.MACHINING) == "Menuiserie_Cutout.svg"


def test_usinage_ni_glisse_ni_cible_d_un_depot_ni_mis_en_evidence() -> None:
    assert NodeKind.MACHINING not in DRAGGABLE_KINDS
    assert NodeKind.MACHINING in NO_DROP_KINDS
    assert scope_of(NodeKind.MACHINING.value) is None
