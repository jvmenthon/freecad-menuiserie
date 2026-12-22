# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Structure » : les usinages sous leur pièce (demande de jv du 2026-12-18)."""

from __future__ import annotations

from collections.abc import Collection, Iterator, Sequence
from typing import Any, ClassVar

import pytest

from freecad.menuiserie.core.structure.actions import DRAGGABLE_KINDS, NO_DROP_KINDS
from freecad.menuiserie.core.structure.highlight import scope_of
from freecad.menuiserie.core.structure.icons import (
    CUTOUT_SUBTYPE,
    DRILL_SUBTYPE,
    FOOTPRINT_SUBTYPE,
    icon_name,
)
from freecad.menuiserie.core.structure.tree import NodeKind, StructureNode, build_structure
from tests.unit.aides_debit_document import Doc, Obj, World, simulated_world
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
    assert icon_name(NodeKind.MACHINING, CUTOUT_SUBTYPE) == "Menuiserie_Cutout.svg"
    assert icon_name(NodeKind.MACHINING) == "Menuiserie_Cutout.svg"


def test_usinage_ni_glisse_ni_cible_d_un_depot_ni_mis_en_evidence() -> None:
    assert NodeKind.MACHINING not in DRAGGABLE_KINDS
    assert NodeKind.MACHINING in NO_DROP_KINDS
    assert scope_of(NodeKind.MACHINING.value) is None


# --- revue du 2026-12-18 : copie de répétition, fichier abîmé ---------------------------------


class AvecCopiesUsinees(AvecUsinages):
    """P2, copie de la répétition R1, porte le perçage M4."""

    LABELS: ClassVar[dict[str, str]] = {**AvecUsinages.LABELS, "R1": "Caisson", "M4": "Perçage"}


class ExtrasCopies(ExtrasUsinages):
    def repetitions(self, container: str | None) -> Sequence[str]:
        return ["R1"] if container == "Bureau" else []

    def copies(self, repetition: str) -> Sequence[str]:
        return ["P2"]

    def all_copies(self) -> Collection[str]:
        return {"P2"}

    def machinings(self, piece: str) -> Sequence[str]:
        return ["M4"] if piece == "P2" else super().machinings(piece)


def test_percage_d_une_copie_de_repetition_sous_sa_copie() -> None:
    keys = [*AvecCopiesUsinees.LABELS]
    roots = build_structure(AvecCopiesUsinees(), ExtrasCopies(keys))
    copy = next(node for root in roots for node in root.walk() if node.kind is NodeKind.COPY)
    assert copy.key == "P2" and not copy.expanded
    assert [(child.kind, child.key) for child in copy.children] == [(NodeKind.MACHINING, "M4")]
    assert not any(node.kind is NodeKind.LEFTOVERS for node in roots)


class Supprime:
    """Objet FreeCAD supprimé du document : tout accès lève ``ReferenceError``."""

    def __getattr__(self, name: str) -> Any:
        raise ReferenceError(name)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    with simulated_world(monkeypatch) as simulated:
        yield simulated


def test_fichier_abime_seuls_les_usinages_de_l_atelier_sous_la_piece(world: World) -> None:
    """Revue sécurité : ``Machinings`` d'un fichier abîmé ou hostile (rien, objet supprimé,
    objet d'un autre atelier, homonyme d'un autre document, doublon, la pièce elle-même)."""
    from freecad.menuiserie.features.part_machining import PartMachining
    from freecad.menuiserie.features.structure_source import DocumentStructure

    def machining(name: str) -> Obj:
        return Obj(name, "Part::FeaturePython", Proxy=PartMachining.__new__(PartMachining))

    drilling, box = machining("M1"), Obj("Box", "Part::Box")
    homonym = machining("M2")  # même nom qu'un objet du document, mais pas lui
    piece = Obj("MP", "Part::FeaturePython")
    piece.props["Machinings"] = [None, Supprime(), box, homonym, drilling, drilling, piece]
    other = Obj("MP2", "Part::FeaturePython", Machinings=[drilling])  # le même perçage
    doc: Any = Doc(piece, other, drilling, box, machining("M2"))
    source = DocumentStructure(doc, repetition_reader_vide())
    assert source.machinings("MP") == ["M1"]
    assert source.machinings("MP2") == []  # montré une seule fois, sous la première pièce
    assert source.machinings("MP") == ["M1"]
    assert source.machinings("Absent") == []
    del world


def repetition_reader_vide() -> Any:
    """Lecteur de répétitions d'un document sans répétition."""
    from types import SimpleNamespace

    return SimpleNamespace(
        all_repetitions=list,
        container_of=lambda _repetition: None,
        copies_of=lambda _repetition: [],
        every_copy=list,
        furniture_copies=list,
    )
