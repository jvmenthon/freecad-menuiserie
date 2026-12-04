# SPDX-License-Identifier: LGPL-2.1-or-later
"""Point d'entrée du résolveur : ``solve`` (ADR 0074, spécification § 4.7)."""

from __future__ import annotations

import math

from .axis import AxisResult, AxisSolver
from .model import (
    ABOVE_MAX,
    AXIS_COUNT,
    AXIS_NAMES,
    BELOW_MIN,
    NOT_POSITIVE,
    Conflict,
    Face,
    LoopPolicy,
    Move,
    Piece,
    Problem,
    Resize,
    Side,
    Solution,
)


def solve(
    problem: Problem,
    policy: LoopPolicy | None = None,
    *,
    tolerance: float,
    min_size: float,
    max_size: float,
) -> Solution:
    """Résout le problème axe par axe.

    ``policy`` est la règle de boucle : ``None`` tant que l'utilisateur n'a pas choisi ; s'il
    reste alors une boucle, la solution n'a aucune action et ``choice_required`` est vrai.
    ``tolerance`` sert aux comparaisons de valeurs, ``min_size`` et ``max_size`` bornent les
    cotes obtenues après un ``Resize`` (une cote nulle ou négative est toujours refusée).
    """
    if not math.isfinite(tolerance) or tolerance < 0 or min_size > max_size:
        raise ValueError("Tolérance négative ou bornes de cote incohérentes.")
    results = [AxisSolver(problem, axis, tolerance).solve(policy) for axis in range(AXIS_COUNT)]
    conflicts = [conflict for result in results for conflict in result.conflicts]
    if any(result.choice_required for result in results):
        return Solution((), tuple(conflicts), True)
    limits = (tolerance, min_size, max_size)
    rigid = {(r.piece, r.axis) for r in problem.rigidities if not r.optional}
    actions: list[Move | Resize] = []
    for piece in sorted(problem.pieces, key=lambda p: p.id):
        actions.extend(_piece_actions(piece, results, limits, conflicts, rigid))
    return Solution(tuple(actions), tuple(conflicts), False)


def _piece_actions(
    piece: Piece,
    results: list[AxisResult],
    limits: tuple[float, float, float],
    conflicts: list[Conflict],
    rigid: set[tuple[str, int]],
) -> list[Move | Resize]:
    """Déplacement puis allongements de ``piece``. Jamais d'allongement sur un axe où elle est
    obligatoirement rigide : ses deux faces y ont reçu des écarts différents, le conflit est déjà
    dans ``conflicts`` et la cote reste telle quelle."""
    tolerance = limits[0]
    lows: list[float] = []
    resizes: list[Resize] = []
    for axis, result in enumerate(results):
        low = result.values[Face(piece.id, axis, Side.LOW)]
        delta = result.values[Face(piece.id, axis, Side.HIGH)] - low
        lows.append(0.0 if abs(low) <= tolerance else low)
        if abs(delta) > tolerance and (piece.id, axis) not in rigid:
            reason = _bounds_reason(piece.size[axis] + delta, limits)
            if reason is None:
                resizes.append(Resize(piece.id, axis, delta))
            else:
                subject = f"{piece.id}@{AXIS_NAMES[axis]}"
                conflicts.append(Conflict(subject, reason, piece.id, axis))
    actions: list[Move | Resize] = []
    if any(lows):
        actions.append(Move(piece.id, (lows[0], lows[1], lows[2])))
    return actions + resizes


def _bounds_reason(size: float, limits: tuple[float, float, float]) -> str | None:
    """Raison du refus de la cote ``size``, ``None`` si elle est acceptée. Bornes strictes, sans
    tolérance : celles que la pièce applique à son recalcul (une cote écrite puis refusée
    laisserait la pièce en erreur)."""
    tolerance, min_size, max_size = limits
    if size <= tolerance:
        return NOT_POSITIVE
    if size < min_size:
        return BELOW_MIN
    if size > max_size:
        return ABOVE_MAX
    return None
