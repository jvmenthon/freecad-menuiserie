# SPDX-License-Identifier: LGPL-2.1-or-later
"""Périmètre d'une réparation des assemblages : familles de répétition et ensembles libérés (ADR
0074, spécification « Réparer les assemblages », § 4.5, 4.6, 5 et 6). Lecture seule.

Une **famille** est une source de répétition et ses copies liées : à pas fixe, une copie suit sa
source sur tous les axes (mêmes écarts) ; sous « Suivre le redimensionnement », le pas est une
expression et la source ne peut pas changer de cote sur l'axe répété. Les **ensembles libérés**
sont ceux qui ont un membre dans le groupe réparé, et leurs parents ; un ensemble copie ou piloté
par une formule (ADR 0065 points 3 et 6) ne l'est pas, sauf choix de l'utilisateur.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.repeat import AxisRepeat, RepeatAxis, axis_index
from freecad.menuiserie.features.distance import distances_touching, kept_gap_of
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import ancestors, furniture_of, is_furniture
from freecad.menuiserie.features.furniture_envelope import is_driven
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.repeat import (
    copies_of,
    is_copy,
    is_inner_copy,
    is_repeat,
    sources_of,
    stored_lines,
)
from freecad.menuiserie.features.thickness_common import attached
from freecad.menuiserie.kit.resolve import AXIS_COUNT

__all__ = [
    "ALIGNED",
    "MAX_PARTS",
    "Family",
    "axis_in_frame",
    "blocked_furniture",
    "closure",
    "families_of",
    "free_furnitures",
    "is_family_copy",
    "resolution_axes",
    "size_along",
]

MAX_PARTS: Final = 2000  # au-delà, la résolution est refusée (interface figée sinon)
_TOO_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Plus de {count} pièces sont liées à cet assemblage : réparez-les par parties.",
)

_UNIT = (App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1))
ALIGNED: Final = 0.999  # produit scalaire au-delà duquel une direction suit un axe


@dataclass(frozen=True)
class Family:
    """Source d'une répétition et ses copies liées ; ``followed`` : axes de la répétition sous
    « Suivre le redimensionnement » (vide à pas fixe)."""

    repeat: DocumentObject
    source: DocumentObject
    copies: tuple[DocumentObject, ...]
    followed: frozenset[RepeatAxis]

    @property
    def parts(self) -> tuple[DocumentObject, ...]:
        """La source, puis ses copies."""
        return (self.source, *self.copies)

    @property
    def lines(self) -> tuple[AxisRepeat, ...]:
        """Lignes de la répétition (axe, pas)."""
        return stored_lines(self.repeat)


def is_family_copy(part: DocumentObject) -> bool:
    """Vrai pour une copie liée d'une pièce (pièce de bois ou pièce en bois), même membre d'un
    ensemble ; faux pour la copie d'un membre rangée dans un ensemble copie, qui reste bloquée."""
    return (
        is_copy(part)
        and not is_inner_copy(part)
        and part.RepeatSource is not None
        and not is_furniture(part.RepeatSource)
    )


def families_of(part: DocumentObject) -> list[Family]:
    """Familles où ``part`` est la source ou une copie, par répétition (``Name``)."""
    pairs = [(rep, part) for rep in part.InList if is_repeat(rep) and part in sources_of(rep)]
    if is_family_copy(part):
        pairs.append((part.Repeat, part.RepeatSource))
    found: dict[tuple[str, str], Family] = {}
    for repeat, source in pairs:
        copies = tuple(c for c in copies_of(repeat, source) if is_family_copy(c))
        follow = bool(repeat.FollowResize)
        axes = frozenset(line.axis for line in stored_lines(repeat)) if follow else frozenset()
        found.setdefault((repeat.Name, source.Name), Family(repeat, source, copies, axes))
    return [found[key] for key in sorted(found)]


def _kept_partners(part: DocumentObject) -> list[DocumentObject]:
    """Pièces liées à ``part`` par une Distance gardée (ADR 0022)."""
    found: list[DocumentObject] = []
    for item in distances_touching(part.Document, {part.Name}):
        gap = kept_gap_of(item)
        names = () if gap is None else (gap.a, gap.b)
        found.extend(obj for name in names if (obj := part.Document.getObject(name)) is not None)
    return [other for other in found if other != part]


def closure(root: DocumentObject) -> list[DocumentObject]:
    """``root``, les pièces qui lui sont assemblées de proche en proche, celles qu'une Distance
    gardée lui lie et les familles de répétition de chacune (la source d'une copie assemblée entre
    dans la résolution avec ses propres assemblages)."""
    found = list(attached(root))
    seen = {part.Name for part in found}
    index = 0
    while index < len(found):
        linked = [p for family in families_of(found[index]) for p in family.parts]
        for part in (*linked, *_kept_partners(found[index])):
            if part.Name in seen:
                continue
            for other in attached(part):
                if other.Name not in seen:
                    seen.add(other.Name)
                    found.append(other)
        if len(found) > MAX_PARTS:
            raise ValueError(translated(_TOO_MANY, {"count": str(MAX_PARTS)}))
        index += 1
    return found


def axis_in_frame(
    frame: DocumentObject, holder: DocumentObject | None, axis: int
) -> tuple[int, int] | None:
    """Axe du repère de résolution (celui de ``frame``) et sens (+1 ou -1) de l'axe ``axis`` d'un
    conteneur ``holder`` (``None`` : la racine) ; ``None`` si cet axe est en biais."""
    turn = holder.getGlobalPlacement().Rotation if holder is not None else App.Rotation()
    local = frame.getGlobalPlacement().Rotation.inverted().multVec(turn.multVec(_UNIT[axis]))
    parts = (local.x, local.y, local.z)
    best = max(range(AXIS_COUNT), key=lambda index: abs(parts[index]))
    if abs(parts[best]) <= ALIGNED:
        return None
    return best, 1 if parts[best] > 0 else -1


def resolution_axes(frame: DocumentObject, family: Family) -> frozenset[int]:
    """Axes du repère de résolution (celui de ``frame``) qui suivent les axes de la répétition
    sous « Suivre le redimensionnement » ; les trois si un axe est en biais (prudence)."""
    found: set[int] = set()
    holder = family.source.getParentGeoFeatureGroup()
    for axis in family.followed:
        mapped = axis_in_frame(frame, holder, axis_index(axis))
        found |= set(range(AXIS_COUNT)) if mapped is None else {mapped[0]}
    return frozenset(found)


def size_along(
    part: DocumentObject, axis: RepeatAxis, sizes: tuple[float, float, float]
) -> float | None:
    """Cote de ``part`` (``sizes``, repère de la pièce) le long de l'axe ``axis`` de son
    conteneur ; ``None`` si aucun de ses axes n'y est aligné."""
    turn = part.Placement.Rotation
    for local in range(AXIS_COUNT):
        direction = turn.multVec(_UNIT[local])
        if abs(direction.dot(_UNIT[axis_index(axis)])) > ALIGNED:
            return sizes[local]
    return None


def blocked_furniture(furniture: DocumentObject) -> bool:
    """Vrai pour un ensemble qu'on ne libère pas : ensemble copie de répétition, ou piloté par
    une formule (« Suivre le redimensionnement » : sa boîte n'est pas recalée, ADR 0065)."""
    return is_copy(furniture) or is_driven(furniture)


def free_furnitures(
    parts: Iterable[DocumentObject], released: Collection[str] = ()
) -> tuple[DocumentObject, ...]:
    """Ensembles libérés : ceux qui ont un membre parmi ``parts``, avec leurs parents, par
    ``Name``, sauf ceux de :func:`blocked_furniture` que l'utilisateur n'a pas choisi de libérer
    (``released`` : leurs ``Name``)."""
    found: dict[str, DocumentObject] = {}
    for part in parts:
        owner = furniture_of(part)
        if owner is None or not _freeable(owner, released):
            continue
        for item in (owner, *ancestors(owner)):
            if _freeable(item, released):
                found.setdefault(item.Name, item)
    return tuple(found[name] for name in sorted(found))


def _freeable(furniture: DocumentObject, released: Collection[str]) -> bool:
    return furniture.Name in released or not blocked_furniture(furniture)
