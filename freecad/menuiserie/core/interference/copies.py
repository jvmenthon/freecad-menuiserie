# SPDX-License-Identifier: LGPL-2.1-or-later
"""Regroupement des paires répétées à l'identique sur des copies de répétition (ADR 0044).

L'appelant donne, pour chaque pièce, sa clé d'origine (la pièce répétée) ; deux lignes de même
nature, de mêmes origines et de mêmes mesures (à 0,001 près) forment une seule ligne qui porte le
nombre de copies en plus de la première (« et N copies »).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace

from freecad.menuiserie.core.interference.model import Nature, PairFinding, pair_key

__all__ = ["group_copies"]

_DECIMALS = 3
_GroupKey = tuple[object, ...]


def _signature(finding: PairFinding, origins: Mapping[str, str]) -> _GroupKey:
    """Ce qui rend deux lignes « identiques » : nature, origines des deux pièces, mesures."""
    m = finding.measures
    origin_a = origins.get(finding.part_a, finding.part_a)
    origin_b = origins.get(finding.part_b, finding.part_b)
    numbers = (
        m.common_volume_mm3,
        *sorted(m.common_dimensions_mm),
        m.distance_mm,
        m.contact_area_mm2,
    )
    return (
        finding.nature,
        pair_key(origin_a, origin_b),
        tuple(round(x, _DECIMALS) for x in numbers),
        m.joined,
        finding.repair,
    )


def _merged(members: list[PairFinding]) -> PairFinding:
    """Première ligne (par identifiants) portant les autres comme copies."""
    ordered = sorted(members, key=lambda f: f.key)
    first = ordered[0]
    if len(ordered) == 1:
        return first
    return replace(first, copies=len(ordered) - 1, copy_pairs=tuple(f.key for f in ordered[1:]))


def _order(finding: PairFinding) -> tuple[int, str, str]:
    return (list(Nature).index(finding.nature), finding.part_a, finding.part_b)


def group_copies(
    findings: Collection[PairFinding], origins: Mapping[str, str] | None = None
) -> tuple[PairFinding, ...]:
    """Lignes regroupées, triées par nature puis par pièces ; ``origins`` : pièce -> clé d'origine
    (une pièce absente est son propre origine)."""
    source = origins if origins is not None else {}
    groups: dict[_GroupKey, list[PairFinding]] = {}
    for finding in findings:
        groups.setdefault(_signature(finding, source), []).append(finding)
    return tuple(sorted((_merged(members) for members in groups.values()), key=_order))
