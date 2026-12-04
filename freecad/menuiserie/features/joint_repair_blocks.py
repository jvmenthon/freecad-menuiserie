# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rigidités et blocages des pièces d'un groupe réparé (ADR 0074, spécification « Réparer les
assemblages », § 4.6) : ce qui peut être déplacé ou allongé, et pourquoi pas.

Une expression ne bloque que si elle est à l'utilisateur : les liaisons de l'atelier d'un membre
d'ensemble libéré (elles sont mises de côté avant l'écriture) et celles d'une copie à pas fixe (elle
suit sa source, la famille s'en charge) sont ignorées. Lecture seule.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from freecad.menuiserie.core.geometry import Axis
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.furniture import furniture_of
from freecad.menuiserie.features.furniture_bindings import workshop_expressions
from freecad.menuiserie.features.joint_repair_model import Cause, Permutation
from freecad.menuiserie.features.joint_repair_scope import is_family_copy
from freecad.menuiserie.features.repeat import is_copy, repeated_properties
from freecad.menuiserie.features.thickness_common import PLACEMENT, SIZE_PROPS
from freecad.menuiserie.features.wood_part import is_wood_part
from freecad.menuiserie.kit.resolve import AXIS_COUNT, Block, Rigidity

__all__ = [
    "block_cause",
    "has_user_expression",
    "rigidities_and_blocks",
    "user_expressions",
]

_THICKNESS = 2  # axe local de l'épaisseur : le brut ne s'étire pas dans ce sens


def user_expressions(part: DocumentObject) -> dict[str, str]:
    """Expressions de ``part`` qui ne sont ni une liaison de l'atelier (membre d'ensemble) ni
    celle qui lie une copie à sa source, par chemin de propriété."""
    ignored = set(repeated_properties(part))
    if furniture_of(part) is not None:
        ignored.update(workshop_expressions(part))
    return {path: text for path, text in expressions_of(part).items() if path not in ignored}


def has_user_expression(part: DocumentObject, prop: str) -> bool:
    """Vrai si la propriété ``prop`` de ``part`` suit une expression de l'utilisateur."""
    return prop in user_expressions(part)


def block_cause(part: DocumentObject, free: Collection[str] = ()) -> Cause | None:
    """Pourquoi ``part`` ne peut pas être déplacée par l'atelier, ``None`` si elle le peut : copie
    qui ne suit pas une famille (copie de membre d'un ensemble copie), membre d'un ensemble que la
    réparation ne libère pas (``free`` : ``Name`` des ensembles libérés), ``Placement`` piloté par
    une expression de l'utilisateur."""
    if is_copy(part) and not is_family_copy(part):
        return Cause.COPY
    owner = furniture_of(part)
    if owner is not None and owner.Name not in free:
        return Cause.MEMBER
    if any(path.split(".")[0] == PLACEMENT for path in user_expressions(part)):
        return Cause.EXPRESSION
    return None


def rigidities_and_blocks(
    parts: list[DocumentObject],
    permutations: Mapping[str, Permutation | None],
    skipped: Collection[str],
    free: Collection[str],
) -> tuple[tuple[Rigidity, ...], tuple[Block, ...]]:
    """Rigidités et blocages des pièces de ``parts`` sauf ``skipped`` (pièces modifiées et leurs
    copies : leurs écarts sont imposés par leur dessin), voir spécification § 4.6."""
    rigidities: list[Rigidity] = []
    blocks: list[Block] = []
    for part in parts:
        turn = permutations[part.Name]
        if part.Name in skipped and turn is not None:
            continue
        blocks.extend(_blocks(part, turn, free))
        if turn is not None:
            rigidities.extend(_rigidities(part, turn))
    return tuple(rigidities), tuple(blocks)


def _rigidities(part: DocumentObject, turn: Permutation) -> list[Rigidity]:
    """Pièce en bois : rigide sur ses trois axes. Pièce de bois : rigide en épaisseur et sur toute
    cote pilotée par une expression ; sa longueur et sa largeur libres sont facultativement
    rigides (règle « garder l'intérieur »). Membre à cotes fixes (``Locked``) : rigide."""
    found = []
    for local in range(AXIS_COUNT):
        fixed = (
            not is_wood_part(part)
            or local == _THICKNESS
            or has_user_expression(part, SIZE_PROPS[local])
            or bool(getattr(part, "Locked", False))
        )
        found.append(Rigidity(part.Name, turn.global_axis(local), optional=not fixed))
    return found


def _blocks(part: DocumentObject, turn: Permutation | None, free: Collection[str]) -> list[Block]:
    """Blocages : copie sans famille et membre d'ensemble non libéré, toutes faces ; ``Placement``
    par expression, faces basses de la pièce."""
    cause = block_cause(part, free)
    if cause is None:
        return []
    if cause is not Cause.EXPRESSION or turn is None:
        return [Block(part.Name)]
    return [
        Block(part.Name, turn.face(part.Name, Axis.of(local, -1))) for local in range(AXIS_COUNT)
    ]
