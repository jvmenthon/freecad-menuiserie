# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolution d'un axe (ADR 0074, spécification § 4.7).

Ordre : écarts imposés, liens obligatoires et soudures, rigidités obligatoires et blocages,
bouts libres, puis règle de boucle et liens facultatifs, puis zéro pour le reste. Tout est trié
par identifiant : le résultat ne dépend pas de l'ordre des données.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .model import (
    AXIS_NAMES,
    BLOCKED,
    TWO_VALUES,
    Block,
    Conflict,
    Face,
    FaceLink,
    Imposed,
    LoopPolicy,
    Problem,
    Rigidity,
    Side,
    Weld,
)
from .partition import Partition

Pairs = list[tuple[Face, Face]]


@dataclass(frozen=True)
class AxisResult:
    """Écart de chaque face d'un axe, conflits trouvés et besoin de choisir une règle."""

    values: dict[Face, float]
    conflicts: tuple[Conflict, ...]
    choice_required: bool


@dataclass(frozen=True)
class _Mandatory:
    """Lien obligatoire ou soudure : libellé, paires à réunir, première pièce et lien éventuel."""

    label: str
    pairs: Pairs
    piece: str
    link: FaceLink | None = None


class AxisSolver:
    """Résout un axe d'un problème."""

    def __init__(self, problem: Problem, axis: int, tolerance: float) -> None:
        self._problem = problem
        self._axis = axis
        self._tolerance = tolerance
        self._part = Partition(tolerance)
        self._conflicts: list[Conflict] = []
        self._pieces = sorted(piece.id for piece in problem.pieces)
        self._families = _families(problem.links)
        for name in self._pieces:
            self._part.add(self._face(name, Side.LOW))
            self._part.add(self._face(name, Side.HIGH))

    def _face(self, piece: str, side: Side) -> Face:
        return Face(piece, self._axis, side)

    def _ends(self, piece: str) -> tuple[Face, Face]:
        return self._face(piece, Side.LOW), self._face(piece, Side.HIGH)

    def _conflict(
        self, subject: str, reason: str, piece: str, link: FaceLink | None = None
    ) -> None:
        self._conflicts.append(Conflict(subject, reason, piece, self._axis, link))

    def solve(self, policy: LoopPolicy | None) -> AxisResult:
        """Applique les étapes et renvoie les écarts de toutes les faces de l'axe."""
        self._apply_imposed()
        self._apply_mandatory_links()
        self._apply_rigidities_and_blocks()
        self._follow_free_ends()
        if policy is None and self._needs_choice():
            return AxisResult({}, tuple(self._conflicts), True)
        if policy is LoopPolicy.KEEP_INSIDE:
            self._add_optional_rigidities()
        self._follow_free_ends()
        self._add_optional_links()
        self._follow_free_ends()
        self._zero_the_rest()
        values = {
            face: value
            for name in self._pieces
            for face in self._ends(name)
            if (value := self._part.value(face)) is not None
        }
        return AxisResult(values, tuple(self._conflicts), False)

    # 1. Écarts imposés
    def _apply_imposed(self) -> None:
        items: list[Imposed] = sorted(
            item for item in self._problem.imposed if item.face.axis == self._axis
        )
        for item in items:
            if not self._part.set_value(item.face, item.value):
                self._conflict(item.face.label, TWO_VALUES, item.face.piece)

    # 2. Liens obligatoires et soudures, dans l'ordre trié des noms
    def _apply_mandatory_links(self) -> None:
        items: list[_Mandatory] = [
            _Mandatory(link.label, [(link.first, link.second)], link.first.piece, link)
            for link in self._problem.links
            if link.first.axis == self._axis and not link.optional
        ]
        items.extend(self._weld_item(weld) for weld in self._problem.welds)
        for item in sorted(items, key=lambda entry: entry.label):
            if not self._part.union_all(item.pairs):
                self._conflict(item.label, TWO_VALUES, item.piece, item.link)

    def _weld_item(self, weld: Weld) -> _Mandatory:
        first_low, first_high = self._ends(weld.first)
        second_low, second_high = self._ends(weld.second)
        pairs = [(first_low, first_high), (first_low, second_low), (first_low, second_high)]
        return _Mandatory(weld.label(self._axis), pairs, weld.first)

    # 3. Rigidités obligatoires et blocages
    def _apply_rigidities_and_blocks(self) -> None:
        rigidities: list[Rigidity] = sorted(
            (r for r in self._problem.rigidities if r.axis == self._axis and not r.optional),
            key=lambda rigidity: rigidity.label,
        )
        for rigidity in rigidities:
            if not self._part.union_all([self._ends(rigidity.piece)]):
                self._conflict(rigidity.label, TWO_VALUES, rigidity.piece)
        for block in sorted(self._problem.blocks, key=lambda b: (b.piece, str(b.face))):
            self._apply_block(block)

    def _apply_block(self, block: Block) -> None:
        if block.face is None:
            faces = list(self._ends(block.piece))
        elif block.face.axis == self._axis:
            faces = [block.face]
        else:
            return
        known = [self._part.value(face) for face in faces]
        if any(v is not None and abs(v) > self._tolerance for v in known):
            self._conflict(f"{block.piece}@{AXIS_NAMES[self._axis]}", BLOCKED, block.piece)
            return
        for face in faces:
            self._part.set_value(face, 0.0)

    # 5. Bouts libres
    def _follow_free_ends(self) -> None:
        # Les classes ne changent plus ici (seules des valeurs sont données) : lues une fois.
        members = {face: group for group in self._part.classes().values() for face in group}
        # Chaque tour donne une valeur à au moins une classe : 2 par pièce au plus.
        for _ in range(2 * len(self._pieces) + 1):
            changed = False
            for name in self._pieces:
                changed = self._follow_piece(name, members) or changed
            if not changed:
                return
        raise RuntimeError("bouts libres : la propagation ne converge pas")

    def _follow_piece(self, name: str, members: Mapping[Face, list[Face]]) -> bool:
        low, high = self._ends(name)
        if self._part.same(low, high):
            return False
        changed = False
        for end, other in ((low, high), (high, low)):
            value = self._part.value(other)
            if value is None or self._part.value(end) is not None or not self._free(end, members):
                continue
            changed = self._part.set_value(end, value) or changed
        return changed

    def _free(self, end: Face, members: Mapping[Face, list[Face]]) -> bool:
        """Bout libre : sa classe ne contient que lui et, pour une famille de répétition, la même
        face de ses copies (liens homologues), qui sont donc libres elles aussi."""
        family = self._families.get(end.piece, frozenset((end.piece,)))
        return all(face.side == end.side and face.piece in family for face in members[end])

    # 6. Boucle : y a-t-il un choix à faire ?
    def _needs_choice(self) -> bool:
        for name in self._pieces:
            low, high = self._ends(name)
            values = (self._part.value(low), self._part.value(high))
            if None in values and any(v is not None and abs(v) > self._tolerance for v in values):
                return True
        return False

    # 7. KEEP_INSIDE : rigidités facultatives, de la plus proche de la pièce modifiée
    def _add_optional_rigidities(self) -> None:
        optional: dict[str, list[Rigidity]] = {}
        for rigidity in self._problem.rigidities:
            if rigidity.axis == self._axis and rigidity.optional:
                optional.setdefault(rigidity.piece, []).append(rigidity)
        for name in self._breadth_first_order():
            if name in optional:
                self._part.union_all([self._ends(name)])

    def _breadth_first_order(self) -> list[str]:
        neighbours = self._neighbours()
        sources = sorted({i.face.piece for i in self._problem.imposed if i.face.axis == self._axis})
        seen = set(sources)
        queue = deque(sources)
        order: list[str] = []
        while queue:
            name = queue.popleft()
            order.append(name)
            for other in sorted(neighbours[name] - seen):
                seen.add(other)
                queue.append(other)
        order.extend(name for name in self._pieces if name not in seen)
        return order

    def _neighbours(self) -> dict[str, set[str]]:
        neighbours: dict[str, set[str]] = {name: set() for name in self._pieces}
        for members in self._part.classes().values():
            names = {face.piece for face in members}
            for name in names:
                neighbours[name] |= names - {name}
        return neighbours

    # 7. Liens facultatifs (« à fleur »), seulement s'ils ne créent pas de conflit
    def _add_optional_links(self) -> None:
        links: list[FaceLink] = sorted(
            (k for k in self._problem.links if k.first.axis == self._axis and k.optional),
            key=lambda link: link.label,
        )
        for link in links:
            self._part.union_all([(link.first, link.second)])

    def _zero_the_rest(self) -> None:
        for name in self._pieces:
            for face in self._ends(name):
                if self._part.value(face) is None:
                    self._part.set_value(face, 0.0)


def _families(links: Iterable[FaceLink]) -> dict[str, frozenset[str]]:
    """Pièces reliées par des liens homologues (source et copies liées), par pièce."""
    groups: dict[str, set[str]] = {}
    for link in links:
        if not link.homologous:
            continue
        first, second = link.first.piece, link.second.piece
        merged = groups.get(first, {first}) | groups.get(second, {second})
        for name in merged:
            groups[name] = merged
    return {name: frozenset(group) for name, group in groups.items()}
