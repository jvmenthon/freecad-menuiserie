# SPDX-License-Identifier: LGPL-2.1-or-later
"""Graphe des liaisons : meubles physiques, groupes tenus, pièces non tenues et dans le vide.

Deux union-find sur les identifiants de pièces : les **meubles physiques** (composantes connexes
par contacts, collisions et liaisons) et les **groupes tenus** (composantes par liaisons seules).
Dans chaque meuble physique, le groupe principal est le plus haut dans Structure (profondeur de sa
pièce la moins profonde), puis celui dont la boîte englobante est la plus grande, puis le premier
par identifiant ; les autres groupes sont « non tenus ». Aucun calcul géométrique de plus.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from freecad.menuiserie.core.geometry import Box
from freecad.menuiserie.core.interference.model import (
    GroupFinding,
    InterferenceInput,
    Nature,
    PairFinding,
    PairKey,
)
from freecad.menuiserie.core.interference.settings import InterferenceSettings

__all__ = ["HoldingResult", "analyze_holding"]


class UnionFind:
    """Partition d'identifiants en composantes connexes (compression de chemin)."""

    def __init__(self, items: Iterable[str]) -> None:
        self._parent = {item: item for item in items}

    def find(self, item: str) -> str:
        """Représentant de la composante de ``item``."""
        root = item
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[item] != root:
            self._parent[item], item = root, self._parent[item]
        return root

    def union(self, first: str, second: str) -> None:
        """Réunit les composantes de ``first`` et ``second``."""
        root_a, root_b = self.find(first), self.find(second)
        if root_a != root_b:
            self._parent[max(root_a, root_b)] = min(root_a, root_b)

    def groups(self) -> list[tuple[str, ...]]:
        """Composantes (membres triés), triées par premier membre."""
        found: dict[str, list[str]] = {}
        for item in sorted(self._parent):
            found.setdefault(self.find(item), []).append(item)
        return [tuple(members) for members in found.values()]


@dataclass(frozen=True)
class HoldingResult:
    """Lignes « non tenue » et « dans le vide », et paires qui restent des lignes à part."""

    groups: tuple[GroupFinding, ...]
    remaining: tuple[PairFinding, ...]


def _components(parts: Iterable[str], *edge_sets: Iterable[PairKey]) -> UnionFind:
    uf = UnionFind(parts)
    for edges in edge_sets:
        for first, second in edges:
            uf.union(first, second)
    return uf


def _check_known(parts: Mapping[str, Box], *edge_sets: Iterable[PairKey]) -> None:
    for edges in edge_sets:
        for pair in edges:
            unknown = [name for name in pair if name not in parts]
            if unknown:
                raise ValueError(f"Pièce inconnue dans le graphe : {unknown[0]!r}.")


def _volume(boxes: Mapping[str, Box], members: Sequence[str]) -> float:
    """Volume de la boîte englobante de ``members``."""
    volume = 1.0
    for axis in range(3):
        low = min(boxes[m].lo(axis) for m in members)
        high = max(boxes[m].hi(axis) for m in members)
        volume *= high - low
    return volume


def _rank(group: tuple[str, ...], data: InterferenceInput) -> tuple[int, float, str]:
    """Clé de tri du groupe principal : niveau, puis -volume, puis identifiant."""
    level = min(data.depths.get(part, 0) for part in group)
    return (level, -_volume(data.boxes, group), group[0])


def _not_held_groups(
    held: UnionFind, physical: UnionFind, data: InterferenceInput
) -> list[GroupFinding]:
    by_furniture: dict[str, list[tuple[str, ...]]] = {}
    for group in held.groups():
        by_furniture.setdefault(physical.find(group[0]), []).append(group)
    found: list[GroupFinding] = []
    for groups in by_furniture.values():
        main = min(groups, key=lambda g: _rank(g, data))
        found.extend(
            GroupFinding(Nature.NOT_HELD, group, main_parts=main)
            for group in groups
            if group is not main
        )
    return found


def _floating(physical: UnionFind, data: InterferenceInput, near_gap: float) -> list[GroupFinding]:
    found = []
    for group in physical.groups():
        if len(group) == 1 and len(data.boxes) >= 2:
            nearest = data.nearest.get(group[0])
            nearable = nearest is not None and nearest.distance_mm <= near_gap
            found.append(GroupFinding(Nature.FLOATING, group, nearest=nearest, nearable=nearable))
    return found


def _split_contacts(
    groups: list[GroupFinding], findings: Iterable[PairFinding]
) -> tuple[dict[int, list[PairFinding]], list[PairFinding]]:
    """Contacts sans assemblage entre un groupe non tenu et une autre pièce, par groupe ; les
    autres lignes de paires restent à part."""
    owner = {part: index for index, g in enumerate(groups) for part in g.parts}
    attached: dict[int, list[PairFinding]] = {}
    remaining = []
    for finding in findings:
        first, second = owner.get(finding.part_a), owner.get(finding.part_b)
        targets = [i for i in (first, second) if i is not None]
        if finding.nature is Nature.UNJOINED_CONTACT and targets and first != second:
            attached.setdefault(min(targets), []).append(finding)
        else:
            remaining.append(finding)
    return attached, remaining


def _broken_joints(group: GroupFinding, undone: Iterable[PairKey]) -> tuple[PairKey, ...]:
    """Paires défaites (assemblage défait, ADR 0077) qui relient une pièce du groupe à une autre."""
    members = set(group.parts)
    return tuple(sorted(key for key in undone if (key[0] in members) != (key[1] in members)))


def _attach(
    groups: list[GroupFinding], data: InterferenceInput
) -> tuple[list[GroupFinding], list[PairFinding]]:
    """Rattache chaque contact sans assemblage entre un groupe non tenu et une autre pièce, et
    note les assemblages défaits du groupe. Un groupe dont le seul problème est un assemblage
    défait déjà signalé comme « collision malgré un assemblage » n'a pas de ligne à lui : la
    ligne de collision le porte (le problème n'est pas compté deux fois)."""
    attached, remaining = _split_contacts(groups, data.findings)
    reported = {f.key for f in remaining if f.nature is Nature.COLLISION_DESPITE_JOINT and f.repair}
    found = []
    for index, group in enumerate(groups):
        contacts = tuple(sorted(attached.get(index, ()), key=lambda f: f.key))
        broken = _broken_joints(group, data.undone)
        if broken and not contacts and all(key in reported for key in broken):
            continue
        found.append(replace(group, contacts=contacts, broken=broken))
    return found, remaining


def analyze_holding(data: InterferenceInput, settings: InterferenceSettings) -> HoldingResult:
    """Pièces non tenues et dans le vide de ``data``, contacts sans assemblage rattachés.

    Une pièce reliée par une liaison n'est jamais « dans le vide », quel que soit l'écart. Un
    contact sans assemblage entre une pièce non tenue et une autre pièce est rattaché à la ligne
    « non tenue » (il n'est pas compté deux fois) ; les autres paires sont rendues telles quelles.
    Un assemblage défait entre une pièce non tenue et une autre est noté sur sa ligne (``broken``),
    sauf si ce défaut est déjà la « collision malgré un assemblage » d'une ligne de paire : la
    pièce n'a alors pas de ligne « non tenue » en plus.
    """
    _check_known(data.boxes, data.touching, data.links)
    physical = _components(data.boxes, data.touching, data.links)
    held = _components(data.boxes, data.links)
    not_held, remaining = _attach(_not_held_groups(held, physical, data), data)
    floating = _floating(physical, data, settings.near_gap_mm)
    return HoldingResult(tuple(not_held + floating), tuple(remaining))
