# SPDX-License-Identifier: LGPL-2.1-or-later
"""Union-find à valeurs et écarts relatifs, déterministe (ADR 0074).

Chaque face a un écart relatif à la racine de sa classe ; une classe porte au plus une valeur
(le déplacement de sa racine). La racine d'une classe est toujours sa plus petite face (ordre de
:class:`Face`), donc le résultat ne dépend pas de l'ordre des unions.
"""

from __future__ import annotations

from typing import Any

from .model import Face


class Partition:
    """Partition de faces avec valeurs, dont les unions refusent toute contradiction."""

    def __init__(self, tolerance: float) -> None:
        self._tolerance = tolerance
        self._parent: dict[Face, Face] = {}
        self._offset: dict[Face, float] = {}
        self._size: dict[Face, int] = {}
        self._value: dict[Face, float | None] = {}
        # Journal d'annulation de ``union_all`` : (table, clé, ancienne valeur) ; ``None`` hors
        # transaction.
        self._journal: list[tuple[dict[Face, Any], Face, Any]] | None = None

    def _write(self, table: dict[Face, Any], key: Face, value: Any) -> None:
        """Écrit ``table[key]`` en gardant l'ancienne valeur au journal s'il est ouvert."""
        if self._journal is not None:
            self._journal.append((table, key, table[key]))
        table[key] = value

    def add(self, face: Face) -> None:
        """Ajoute une face dans sa propre classe, sans valeur."""
        if face not in self._parent:
            self._parent[face] = face
            self._offset[face] = 0.0
            self._size[face] = 1
            self._value[face] = None

    def _find(self, face: Face) -> tuple[Face, float]:
        path: list[Face] = []
        node = face
        while self._parent[node] != node:
            path.append(node)
            node = self._parent[node]
        accumulated = 0.0
        for member in reversed(path):
            accumulated += self._offset[member]
            self._write(self._offset, member, accumulated)
            self._write(self._parent, member, node)
        return node, self._offset[face] if path else 0.0

    def value(self, face: Face) -> float | None:
        """Valeur de la face, ou ``None`` si sa classe n'en a pas."""
        root, offset = self._find(face)
        base = self._value[root]
        return None if base is None else base + offset

    def same(self, first: Face, second: Face) -> bool:
        """Les deux faces sont-elles dans la même classe ?"""
        return self._find(first)[0] == self._find(second)[0]

    def size(self, face: Face) -> int:
        """Nombre de faces de la classe de ``face``."""
        return self._size[self._find(face)[0]]

    def set_value(self, face: Face, value: float) -> bool:
        """Donne une valeur à la face ; ``False`` si la classe en a déjà une autre."""
        root, offset = self._find(face)
        known = self._value[root]
        if known is None:
            self._write(self._value, root, value - offset)
            return True
        return abs(known + offset - value) <= self._tolerance

    def union(self, first: Face, second: Face) -> bool:
        """Réunit les classes : les deux faces ont la même valeur.

        Renvoie ``False``, sans rien changer, si les valeurs connues se contredisent.
        """
        root_a, off_a = self._find(first)
        root_b, off_b = self._find(second)
        if root_a == root_b:
            return abs(off_a - off_b) <= self._tolerance
        shift = off_b - off_a  # valeur(root_a) = valeur(root_b) + shift
        val_a, val_b = self._value[root_a], self._value[root_b]
        if (
            val_a is not None
            and val_b is not None
            and abs(val_a - (val_b + shift)) > self._tolerance
        ):
            return False
        if root_a < root_b:
            self._attach(root_a, root_b, -shift, val_a, None if val_b is None else val_b + shift)
        else:
            self._attach(root_b, root_a, shift, val_b, None if val_a is None else val_a - shift)
        return True

    def _attach(
        self, root: Face, child: Face, offset: float, root_value: float | None, other: float | None
    ) -> None:
        self._write(self._parent, child, root)
        self._write(self._offset, child, offset)
        self._write(self._size, root, self._size[root] + self._size[child])
        self._write(self._value, root, root_value if root_value is not None else other)

    def union_all(self, pairs: list[tuple[Face, Face]]) -> bool:
        """Réunit toutes les paires, ou aucune si l'une d'elles contredit une valeur."""
        self._journal = []
        try:
            if all(self.union(first, second) for first, second in pairs):
                return True
            journal, self._journal = self._journal, None
            for table, key, old in reversed(journal):
                table[key] = old
            return False
        finally:
            self._journal = None

    def classes(self) -> dict[Face, list[Face]]:
        """Classes (racine vers membres triés), triées par racine."""
        groups: dict[Face, list[Face]] = {}
        for face in sorted(self._parent):
            groups.setdefault(self._find(face)[0], []).append(face)
        return groups
