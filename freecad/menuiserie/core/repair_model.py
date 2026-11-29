# SPDX-License-Identifier: LGPL-2.1-or-later
"""Valeurs de la réparation des assemblages sans FreeCAD : nature des actions, causes de conflit,
solutions proposées par cause et permutation signée des axes d'une pièce vers le repère de
résolution (ADR 0074, spécification « Réparer les assemblages », § 4.3 et 4.7).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final

from freecad.menuiserie.core.geometry import Axis
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.kit.resolve import Face, Side

__all__ = [
    "SOLUTIONS",
    "SOLUTION_LABELS",
    "ActionKind",
    "Cause",
    "Permutation",
    "SolutionKind",
]


class ActionKind(str, Enum):
    """Nature d'une action proposée."""

    COMPENSATE = "compensate"  # pièce modifiée : ses faces inchangées restent en place
    MOVE = "move"
    RESIZE = "resize"


class Cause(str, Enum):
    """Raison pour laquelle une pièce ou un assemblage n'est pas réparé."""

    EXPRESSION = "expression"
    COPY = "copy"
    MEMBER = "member"
    OTHER_SHAPED = "other_shaped"
    BOUNDS = "bounds"
    NOT_SQUARE = "not_square"
    JOINT = "joint"  # assemblage encore impossible après la réparation
    FOLLOW = "follow"  # répétition sous « Suivre le redimensionnement » sur l'axe résolu
    OVERLAP = "overlap"  # copies d'une répétition qui se chevaucheraient (pas fixe gardé)


class SolutionKind(str, Enum):
    """Solution proposée pour un conflit ; ``LEAVE`` (laisser défait) est le choix par défaut."""

    LEAVE = "leave"
    REMOVE_EXPRESSION = "remove_expression"
    DISSOCIATE = "dissociate"
    RELEASE_FURNITURE = "release_furniture"
    EDIT_DRAWING = "edit_drawing"
    DELETE_JOINT = "delete_joint"
    UNCHECK_FOLLOW = "uncheck_follow"


SOLUTION_LABELS: Final = MappingProxyType(
    {
        SolutionKind.LEAVE: QT_TRANSLATE_NOOP("Menuiserie", "Laisser défait"),
        SolutionKind.REMOVE_EXPRESSION: QT_TRANSLATE_NOOP("Menuiserie", "Retirer l'expression"),
        SolutionKind.DISSOCIATE: QT_TRANSLATE_NOOP("Menuiserie", "Dissocier la répétition"),
        SolutionKind.RELEASE_FURNITURE: QT_TRANSLATE_NOOP(
            "Menuiserie", "Libérer aussi cet ensemble"
        ),
        SolutionKind.EDIT_DRAWING: QT_TRANSLATE_NOOP("Menuiserie", "Modifier son dessin"),
        SolutionKind.DELETE_JOINT: QT_TRANSLATE_NOOP("Menuiserie", "Supprimer l'assemblage"),
        SolutionKind.UNCHECK_FOLLOW: QT_TRANSLATE_NOOP(
            "Menuiserie", "Décocher « Suivre le redimensionnement »"
        ),
    }
)

# Solutions proposées par raison (spécification § 4.7) ; « laisser défait » toujours en premier.
SOLUTIONS: Final = MappingProxyType(
    {
        Cause.EXPRESSION: (SolutionKind.LEAVE, SolutionKind.REMOVE_EXPRESSION),
        Cause.COPY: (SolutionKind.LEAVE, SolutionKind.DISSOCIATE),
        Cause.MEMBER: (SolutionKind.LEAVE, SolutionKind.RELEASE_FURNITURE),
        Cause.OTHER_SHAPED: (SolutionKind.LEAVE, SolutionKind.EDIT_DRAWING),
        Cause.BOUNDS: (SolutionKind.LEAVE, SolutionKind.DELETE_JOINT),
        Cause.NOT_SQUARE: (SolutionKind.LEAVE,),
        Cause.JOINT: (SolutionKind.LEAVE, SolutionKind.DELETE_JOINT),
        Cause.FOLLOW: (SolutionKind.LEAVE, SolutionKind.UNCHECK_FOLLOW),
        Cause.OVERLAP: (SolutionKind.LEAVE,),
    }
)


@dataclass(frozen=True)
class Permutation:
    """Axes locaux d'une pièce d'équerre rapportés au repère de résolution : ``axes[k]`` est la
    direction (``+Y``, ``-Z``…) de l'axe local ``k`` dans ce repère (permutation signée)."""

    axes: tuple[Axis, Axis, Axis]

    def global_axis(self, local: int) -> int:
        """Axe du repère de résolution (0, 1, 2) de l'axe local ``local``."""
        return self.axes[local].index

    def face(self, piece: str, local: Axis) -> Face:
        """Face du résolveur d'une face locale désignée par son sens (``+X``, ``-Z``…) : la face
        haute si sa normale va dans le sens de l'axe du repère de résolution, basse sinon."""
        direction = self.axes[local.index]
        high = direction.sign * local.sign > 0
        return Face(piece, direction.index, Side.HIGH if high else Side.LOW)

    def local_of(self, axis: int) -> tuple[int, int]:
        """Axe local et signe (+1 si il va dans le sens de l'axe ``axis`` du repère)."""
        for local, direction in enumerate(self.axes):
            if direction.index == axis:
                return local, direction.sign
        raise ValueError(axis)

    def sized(self, size: tuple[float, float, float]) -> tuple[float, float, float]:
        """Cotes locales ``size`` rangées par axe du repère de résolution."""
        found = [0.0, 0.0, 0.0]
        for local, direction in enumerate(self.axes):
            found[direction.index] = size[local]
        return (found[0], found[1], found[2])
