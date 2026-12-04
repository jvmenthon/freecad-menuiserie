# SPDX-License-Identifier: LGPL-2.1-or-later
"""Familles de répétition dans le problème du résolveur (ADR 0074, spécification « Réparer les
assemblages », § 4.5 et 5). Lecture seule.

Pas fixe : chaque copie liée est attachée à sa source par des liens « mêmes écarts » sur tous les
axes (``family_links`` du kit) ; seule la source est écrite, les copies suivent par leurs
expressions. Sous « Suivre le redimensionnement » : le pas est une expression, la source et ses
copies sont bloquées sur l'axe répété (conflit, solution « Décocher »), liées sur les autres.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair_model import Modified, Permutation, Spacing
from freecad.menuiserie.features.joint_repair_scope import Family, resolution_axes, size_along
from freecad.menuiserie.features.thickness_common import size_state
from freecad.menuiserie.kit.resolve import (
    AXIS_COUNT,
    AXIS_NAMES,
    Block,
    Face,
    FaceLink,
    Side,
    Weld,
    family_links,
)

__all__ = ["FamilyProblem", "distinct_families", "family_problem"]


@dataclass
class FamilyProblem:
    """Ce que les familles ajoutent au problème : liens, soudures et blocages ; la copie qui porte
    chaque lien (par son nom lisible), l'axe bloqué (``Pièce@X``) et sa répétition, les copies dont
    les actions ne sont pas écrites (elles suivent leur source), les pas gardés."""

    links: list[FaceLink] = field(default_factory=list)
    welds: list[Weld] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)
    owners: dict[str, str] = field(default_factory=dict)
    followed: dict[str, str] = field(default_factory=dict)
    silent: set[str] = field(default_factory=set)
    spacing: list[Spacing] = field(default_factory=list)


def distinct_families(parts: Iterable[Family]) -> list[Family]:
    """Familles de ``parts`` sans doublon, par répétition puis source (``Name``)."""
    found = {(family.repeat.Name, family.source.Name): family for family in parts}
    return [found[key] for key in sorted(found)]


def family_problem(
    frame: DocumentObject,
    families: Collection[Family],
    permutations: Mapping[str, Permutation | None],
    olds: Mapping[str, Modified],
) -> FamilyProblem:
    """Liens, soudures et blocages des ``families`` dont la source est dans le groupe (``frame`` :
    première pièce modifiée, repère de résolution ; ``olds`` : pièces dont le dessin a changé,
    avec leurs cotes d'avant)."""
    found = FamilyProblem()
    for family in families:
        if family.source.Name not in permutations:
            continue
        blocked = resolution_axes(frame, family)
        for name in (part.Name for part in family.parts if part.Name in permutations):
            _block(found, family, name, permutations[name], blocked)
        for copy in family.copies:
            if copy.Name in permutations:
                _tie(found, family, copy.Name, permutations, blocked)
        found.spacing.extend(_spacings(family, olds))
    return found


def _block(
    found: FamilyProblem,
    family: Family,
    name: str,
    turn: Permutation | None,
    axes: frozenset[int],
) -> None:
    """Sous « Suivre le redimensionnement » : faces de ``name`` bloquées sur les axes ``axes``."""
    if not family.followed:
        return
    for axis in range(AXIS_COUNT) if turn is None else sorted(axes):
        found.followed[f"{name}@{AXIS_NAMES[axis]}"] = family.repeat.Name
    if turn is None:
        found.blocks.append(Block(name))
        return
    found.blocks.extend(
        Block(name, Face(name, axis, side)) for axis in sorted(axes) for side in Side
    )


def _tie(
    found: FamilyProblem,
    family: Family,
    copy: str,
    permutations: Mapping[str, Permutation | None],
    blocked: frozenset[int],
) -> None:
    """Copie attachée à sa source : mêmes écarts sur les axes non bloqués (soudure si la pièce est
    en biais) ; ses actions ne sont pas écrites."""
    found.silent.add(copy)
    source = family.source.Name
    if permutations[source] is None or permutations[copy] is None:
        if not family.followed:
            weld = Weld(source, copy)
            found.welds.append(weld)
            found.owners.update({weld.label(axis): copy for axis in range(AXIS_COUNT)})
        return
    for link in family_links(source, copy):
        if link.first.axis not in blocked:
            found.links.append(link)
            found.owners[link.label] = copy


def _spacings(family: Family, olds: Mapping[str, Modified]) -> list[Spacing]:
    """Pas fixe de chaque ligne de la répétition : cote de la source le long de l'axe, avant."""
    if family.followed:
        return []
    old = olds.get(family.source.Name)
    sizes = old.old_size if old is not None else size_state(family.source)
    found = []
    for line in family.lines:
        extent = size_along(family.source, line.axis, sizes)
        if extent is not None:
            found.append(Spacing(family.repeat, family.source, line.axis, line.step, extent))
    return found
