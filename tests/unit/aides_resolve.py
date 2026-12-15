# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fabriques des tests du résolveur générique (``kit/resolve``, ADR 0074)."""

from __future__ import annotations

from freecad.menuiserie.kit.resolve import (
    Face,
    FaceLink,
    Imposed,
    LoopPolicy,
    Move,
    Piece,
    Problem,
    Resize,
    Rigidity,
    Side,
    Solution,
    solve,
)

LOW, HIGH = Side.LOW, Side.HIGH
TOLERANCE = 1e-6
MIN_SIZE = 0.1
MAX_SIZE = 5000.0


def piece(name: str, size: float = 50.0) -> Piece:
    """Pièce cubique de côté ``size``."""
    return Piece(name, (size, size, size))


def face(name: str, side: Side, axis: int = 0) -> Face:
    """Face d'une pièce sur un axe (X par défaut)."""
    return Face(name, axis, side)


def link(first: str, first_side: Side, second: str, second_side: Side, axis: int = 0) -> FaceLink:
    """Lien obligatoire entre deux faces."""
    return FaceLink(face(first, first_side, axis), face(second, second_side, axis))


def impose(name: str, side: Side, value: float, axis: int = 0) -> Imposed:
    """Écart imposé à une face."""
    return Imposed(face(name, side, axis), value)


def rigid(name: str, axis: int = 0, *, optional: bool = False) -> Rigidity:
    """Rigidité d'une pièce sur un axe."""
    return Rigidity(name, axis, optional)


def run(problem: Problem, policy: LoopPolicy | None = None) -> Solution:
    """Résout avec la tolérance et les bornes des tests."""
    return solve(
        problem,
        policy,
        tolerance=TOLERANCE,
        min_size=MIN_SIZE,
        max_size=MAX_SIZE,
    )


def moves(solution: Solution) -> dict[str, tuple[float, float, float]]:
    """Déplacements par pièce."""
    return {a.piece: a.vector for a in solution.actions if isinstance(a, Move)}


def resizes(solution: Solution) -> dict[tuple[str, int], float]:
    """Allongements par (pièce, axe)."""
    return {(a.piece, a.axis): a.delta for a in solution.actions if isinstance(a, Resize)}


def tablette_problem() -> Problem:
    """U1 : tablette T allongée de 10 à droite, dans les rainures des joues G et D ; dessus S et
    fond F assemblés aux deux joues."""
    names = ("D", "F", "G", "S", "T")
    return Problem(
        pieces=tuple(piece(n) for n in names),
        links=(
            link("T", HIGH, "D", LOW),
            link("T", LOW, "G", HIGH),
            link("S", HIGH, "D", LOW),
            link("S", LOW, "G", HIGH),
            link("F", HIGH, "D", LOW),
            link("F", LOW, "G", HIGH),
        ),
        rigidities=(rigid("D"), rigid("G")),
        imposed=(impose("T", LOW, 0.0), impose("T", HIGH, 10.0)),
    )


def caisson_problem() -> Problem:
    """U2 : joue G épaissie de 8 vers l'intérieur ; tablette T, dessus S et fond F libres, joue D
    rigide."""
    names = ("D", "F", "G", "S", "T")
    free = ("F", "S", "T")
    return Problem(
        pieces=tuple(piece(n) for n in names),
        links=tuple(lk for n in free for lk in (link(n, LOW, "G", HIGH), link(n, HIGH, "D", LOW))),
        rigidities=(rigid("D"), *(rigid(n, optional=True) for n in free)),
        imposed=(impose("G", LOW, 0.0), impose("G", HIGH, 8.0)),
    )
