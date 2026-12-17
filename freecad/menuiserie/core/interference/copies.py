# SPDX-License-Identifier: LGPL-2.1-or-later
"""Regroupement des lignes répétées à l'identique sur des copies de répétition (ADR 0044).

L'appelant donne, pour chaque pièce, sa clé d'origine (la pièce répétée). Deux lignes de même
nature qui portent sur les mêmes origines, avec les mêmes mesures (à 0,001 près) pour une paire, ou
les mêmes contacts rattachés pour un groupe « non tenu » ou « dans le vide », forment une seule
ligne qui porte le nombre de copies en plus de la première (« et N copies »). Les paires
(:class:`PairFinding`) et les groupes (:class:`GroupFinding`) passent par les mêmes fonctions.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace
from typing import TypeVar

from freecad.menuiserie.core.interference.model import (
    NATURE_ORDER,
    GroupFinding,
    PairFinding,
    pair_key,
)

__all__ = ["group_copies"]

_DECIMALS = 3
_GroupKey = tuple[object, ...]
_Line = TypeVar("_Line", PairFinding, GroupFinding)


def _rounded(numbers: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(round(x, _DECIMALS) for x in numbers)


def _pair_signature(finding: PairFinding, origins: Mapping[str, str]) -> _GroupKey:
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
        finding.nature.value,
        pair_key(origin_a, origin_b),
        _rounded(numbers),
        m.joined,
        finding.repair,
    )


def _group_signature(finding: GroupFinding, origins: Mapping[str, str]) -> _GroupKey:
    parts = tuple(sorted(origins.get(part, part) for part in finding.parts))
    contacts = sorted(_pair_signature(contact, origins) for contact in finding.contacts)
    return (finding.nature.value, parts, tuple(contacts), finding.repair)


def _signature(line: PairFinding | GroupFinding, origins: Mapping[str, str]) -> _GroupKey:
    """Ce qui rend deux lignes « identiques », ``origins`` : pièce -> clé d'origine.

    Paire : nature, origines des deux pièces, mesures, assemblage déclaré et à réparer. Groupe :
    nature, multi-ensemble trié des origines de ses pièces, signatures des contacts rattachés
    (triées) et assemblage à réparer.

    Entrées non regroupées : une pièce absente de ``origins`` est sa propre origine, donc une ligne
    dont aucune pièce n'est une copie de répétition garde une signature unique et n'est jamais
    regroupée ; l'écart à la pièce la plus proche d'une pièce « dans le vide » n'entre pas dans la
    signature (la ligne gardée est celle de la première copie)."""
    if isinstance(line, PairFinding):
        return _pair_signature(line, origins)
    return _group_signature(line, origins)


def _merged(members: list[_Line]) -> _Line:
    """Première ligne (par identité) portant les autres comme copies."""
    ordered = sorted(members, key=lambda line: line.key)
    first, others = ordered[0], ordered[1:]
    if not others:
        return first
    return replace(first, copies=len(others), copy_keys=tuple(line.key for line in others))


def _order(line: PairFinding | GroupFinding) -> tuple[int, tuple[str, ...]]:
    return (NATURE_ORDER[line.nature], line.key)


def group_copies(
    lines: Collection[_Line], origins: Mapping[str, str] | None = None
) -> tuple[_Line, ...]:
    """Lignes regroupées, triées par nature puis par pièces ; ``origins`` : pièce -> clé d'origine
    (une pièce absente est sa propre origine). Fonctionne pour des paires comme pour des groupes
    (pas pour un mélange des deux : appeler une fois par type)."""
    source = origins if origins is not None else {}
    groups: dict[_GroupKey, list[_Line]] = {}
    for line in lines:
        groups.setdefault(_signature(line, source), []).append(line)
    return tuple(sorted((_merged(members) for members in groups.values()), key=_order))
