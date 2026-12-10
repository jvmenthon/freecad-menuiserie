# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets valeur de l'accrochage (J6a) : orientation, notices et résultat.

Les repères et cibles (:class:`~freecad.menuiserie.core.targets.Frame`…) sont dans
:mod:`~freecad.menuiserie.core.targets`. Tout est exprimé en coordonnées globales du document (mm).
Les objets sont immuables et validés à la construction : ``ValueError`` citant le champ fautif.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final

from freecad.menuiserie.core._validation import MAX_DIMENSION_MM, MIN_DIMENSION_MM
from freecad.menuiserie.core.geometry import (
    Matrix3,
    RigidTransform,
    Vec3,
    squared_rotation,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.part_model import Dimensions
from freecad.menuiserie.core.targets import Turn
from freecad.menuiserie.core.vectors import cross, dot

_ZERO: Final = Vec3(0.0, 0.0, 0.0)
IDENTITY: Final[Matrix3] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def product(left: Matrix3, right: Matrix3) -> Matrix3:
    """Produit de deux rotations ``left · right``."""
    composed = RigidTransform(left, _ZERO).compose(RigidTransform(right, _ZERO))
    return composed.rotation


def _transposed(matrix: Matrix3) -> Matrix3:
    columns = tuple(zip(*matrix, strict=True))
    return (columns[0], columns[1], columns[2])


def turn_in_frame(turn: Turn, support: Matrix3 | None) -> Matrix3:
    """Quart de tour autour de l'axe ``turn`` du **document**, exprimé dans le repère d'appui
    de rotation ``support`` (repère d'appui → document). Pour un appui d'équerre, c'est une
    permutation signée exacte ; pour un appui incliné (ou ``support`` absent), le quart de tour
    se fait autour de l'axe du même nom du repère d'appui (limite documentée)."""
    if support is None:
        return turn.matrix
    squared = squared_rotation(support)
    if any(value not in (-1.0, 0.0, 1.0) for row in squared for value in row):
        return turn.matrix
    return product(_transposed(squared), product(turn.matrix, squared))


def _is_quarter_rotation(matrix: Matrix3) -> bool:
    """Vrai pour une matrice de permutation signée de déterminant +1 (24 rotations d'une boîte)."""
    if len(matrix) != 3 or any(len(row) != 3 for row in matrix):
        return False
    entries = [value for row in matrix for value in row]
    if any(value not in (-1.0, 0.0, 1.0) for value in entries):
        return False
    if any(sum(abs(value) for value in row) != 1.0 for row in matrix):
        return False
    if any(sum(abs(row[j]) for row in matrix) != 1.0 for j in range(3)):
        return False
    return dot(cross(Vec3.of(matrix[0]), Vec3.of(matrix[1])), Vec3.of(matrix[2])) == 1.0


@dataclass(frozen=True)
class Orientation:
    """Orientation de la pièce dans le repère d'appui : l'une des 24 rotations d'une boîte.

    ``matrix`` est la rotation repère local de la pièce → repère d'appui (permutation signée de
    déterminant +1). Chaque bouton X, Y ou Z compose un quart de tour autour de l'axe du document
    quand le repère d'appui est d'équerre avec lui (:func:`turn_in_frame`), autour de l'axe du
    même nom du repère d'appui sinon ; quatre clics sur un même bouton ramènent à l'orientation
    de départ.
    """

    matrix: Matrix3 = IDENTITY

    def __post_init__(self) -> None:
        if not _is_quarter_rotation(self.matrix):
            raise ValueError("Orientation.matrix : permutation signée de déterminant +1 attendue")

    def turned(self, turn: Turn, support: Matrix3 | None = None) -> Orientation:
        """Orientation après un appui sur le bouton ``turn`` : quart de tour autour de l'axe du
        document si le repère d'appui (rotation ``support``) est d'équerre avec lui, sinon
        autour de l'axe du même nom du repère d'appui (:func:`turn_in_frame`)."""
        return Orientation(product(turn_in_frame(turn, support), self.matrix))

    def rotation(self) -> Matrix3:
        """Rotation repère local de la pièce → repère d'appui."""
        return self.matrix


class SnapNoticeKind(Enum):
    """Cause d'un élément ignoré ou d'une règle appliquée."""

    THICKNESS_GAP = "ThicknessGap"
    GAP_OUT_OF_RANGE = "GapOutOfRange"
    NOT_SQUARE = "NotSquare"
    TOO_MANY = "TooMany"
    CONFLICT = "Conflict"


_TEMPLATES: Final[Mapping[SnapNoticeKind, str]] = MappingProxyType(
    {
        SnapNoticeKind.THICKNESS_GAP: QT_TRANSLATE_NOOP(
            "Menuiserie",
            "L'épaisseur de la pièce n'est jamais modifiée : « {target} » est ignoré.",
        ),
        SnapNoticeKind.GAP_OUT_OF_RANGE: QT_TRANSLATE_NOOP(
            "Menuiserie",
            "L'écart avec « {target} » doit être compris entre {min} et {max} mm : élément ignoré.",
        ),
        SnapNoticeKind.NOT_SQUARE: QT_TRANSLATE_NOOP(
            "Menuiserie",
            "« {target} » n'est ni parallèle ni perpendiculaire à la pièce : élément ignoré.",
        ),
        SnapNoticeKind.TOO_MANY: QT_TRANSLATE_NOOP(
            "Menuiserie", "Trois éléments au plus sont pris en compte : « {target} » est ignoré."
        ),
        SnapNoticeKind.CONFLICT: QT_TRANSLATE_NOOP(
            "Menuiserie", "« {target} » remplace un autre élément posé du même côté."
        ),
    }
)


@dataclass(frozen=True)
class SnapNotice:
    """Avis non bloquant : ``template`` est le gabarit traduisible, ``message`` le texte rempli."""

    kind: SnapNoticeKind
    target: str

    @property
    def template(self) -> str:
        """Gabarit français (``QT_TRANSLATE_NOOP``) ; paramètres : :attr:`params`."""
        return _TEMPLATES[self.kind]

    @property
    def params(self) -> Mapping[str, str]:
        """Paramètres du gabarit."""
        return MappingProxyType(
            {"target": self.target, "min": f"{MIN_DIMENSION_MM:g}", "max": f"{MAX_DIMENSION_MM:g}"}
        )

    @property
    def message(self) -> str:
        """Texte français rempli (non traduit)."""
        return self.template.format_map(self.params)


@dataclass(frozen=True)
class SnapResult:
    """Placement global de la pièce, cotes (une cote étirée au plus), cibles retenues, avis."""

    placement: RigidTransform
    dimensions: Dimensions
    used: tuple[str, ...]
    notices: tuple[SnapNotice, ...]


FreeTest = Callable[[RigidTransform, Dimensions], bool]
