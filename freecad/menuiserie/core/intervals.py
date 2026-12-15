# SPDX-License-Identifier: LGPL-2.1-or-later
"""Recouvrement d'intervalles sur un axe (audit du 2026-12-06, m5), avec la tolérance à fournir.

Un seul endroit pour le test « ces deux étendues se recouvrent-elles ? », que ``joints``,
``furniture`` et ``magnet`` écrivaient chacun avec leur tolérance.
"""

from __future__ import annotations

__all__ = ["intervals_overlap", "intervals_touch"]


def intervals_overlap(
    low_a: float, high_a: float, low_b: float, high_b: float, tolerance: float
) -> bool:
    """Vrai si les intervalles ``[low_a, high_a]`` et ``[low_b, high_b]`` se recouvrent de **plus**
    de ``tolerance`` (un simple contact ne compte pas)."""
    return min(high_a, high_b) - max(low_a, low_b) > tolerance


def intervals_touch(
    low_a: float, high_a: float, low_b: float, high_b: float, tolerance: float
) -> bool:
    """Vrai si les intervalles se recouvrent **ou se touchent**, à ``tolerance`` près."""
    return low_b <= high_a + tolerance and high_b >= low_a - tolerance
