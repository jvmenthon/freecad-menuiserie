# SPDX-License-Identifier: LGPL-2.1-or-later
"""Faces d'une pièce et repère (u, v) de chacune (spécification § 5, points 1 et 2).

Une face se désigne par un code du **repère local** de la pièce, jamais par un numéro : X =
longueur, Y = largeur, Z = épaisseur, origine au coin minimal. Les axes u et v d'une face sont
fixés par une table : ils suivent toujours le sens positif des axes locaux (jamais inversés), de
sorte que « début » désigne le même bout de la pièce sur une face et sur sa contre-face.

=======  =====  =====  ==================
Face     u      v      normale sortante
=======  =====  =====  ==================
X+, X-   Y      Z      +X, -X
Y+, Y-   X      Z      +Y, -Y
Z+, Z-   X      Y      +Z, -Z
=======  =====  =====  ==================
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final

from freecad.menuiserie.core.geometry import Axis, Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._errors import INVALID_SIZE, MachiningError

__all__ = ["FACE_FRAMES", "Face", "FaceFrame", "PartSize", "axis_names", "face_frame"]


class Face(str, Enum):
    """Face du repère local de la pièce ; les valeurs sont persistées : jamais renommées."""

    X_POS = "X+"  # bout 1
    X_NEG = "X-"  # bout 2
    Y_POS = "Y+"  # chant 1
    Y_NEG = "Y-"  # chant 2
    Z_POS = "Z+"  # parement
    Z_NEG = "Z-"  # contre-parement


@dataclass(frozen=True)
class PartSize:
    """Cotes d'une pièce en mm : longueur (X), largeur (Y) et épaisseur (Z), finies et > 0."""

    length: float
    width: float
    thickness: float

    def __post_init__(self) -> None:
        values = (self.length, self.width, self.thickness)
        if not all(math.isfinite(value) and value > 0 for value in values):
            raise MachiningError(INVALID_SIZE, {})

    def along(self, index: int) -> float:
        """Cote le long de l'axe local ``index`` (0 : X, 1 : Y, 2 : Z)."""
        return (self.length, self.width, self.thickness)[index]


@dataclass(frozen=True)
class FaceFrame:
    """Repère d'une face : indices des axes locaux u et v dans son plan, axe de sa normale et
    sens (+1 ou -1) de la normale **sortante**."""

    face: Face
    u: int
    v: int
    normal: int
    outward: int

    @property
    def inward(self) -> Axis:
        """Direction entrant dans la matière (opposée à la normale sortante)."""
        return Axis.of(self.normal, -self.outward)

    def extent(self, size: PartSize) -> tuple[float, float]:
        """Étendue de la face sur u et sur v."""
        return size.along(self.u), size.along(self.v)

    def through(self, size: PartSize) -> float:
        """Profondeur traversante : l'épaisseur de matière entre la face et sa face opposée."""
        return size.along(self.normal)

    def point(self, size: PartSize, u: float, v: float, depth: float = 0.0) -> Vec3:
        """Point du repère local à (u, v) dans la face, à ``depth`` mm de la face vers
        l'intérieur (négatif : hors de la pièce)."""
        coordinates = [0.0, 0.0, 0.0]
        coordinates[self.u] = u
        coordinates[self.v] = v
        surface = size.along(self.normal) if self.outward > 0 else 0.0
        coordinates[self.normal] = surface - self.outward * depth
        return Vec3(*coordinates)


# Table fixe : face → (indice de u, indice de v), normale lue dans le code de la face.
_PLANE_AXES: Final = {
    Face.X_POS: (1, 2),
    Face.X_NEG: (1, 2),
    Face.Y_POS: (0, 2),
    Face.Y_NEG: (0, 2),
    Face.Z_POS: (0, 1),
    Face.Z_NEG: (0, 1),
}

FACE_FRAMES: Final = MappingProxyType(
    {
        face: FaceFrame(face, u, v, "XYZ".index(face.value[0]), 1 if face.value[1] == "+" else -1)
        for face, (u, v) in _PLANE_AXES.items()
    }
)


def face_frame(face: Face) -> FaceFrame:
    """Repère (u, v) et normale de ``face``."""
    return FACE_FRAMES[face]


# Noms des axes de la pièce (longueur, largeur, épaisseur), avec et sans majuscule : les libellés
# du panneau disent « Longueur », « En largeur »… plutôt que u et v (retour de jv du 2026-12-10).
_AXIS_NAMES: Final = (
    (QT_TRANSLATE_NOOP("Menuiserie", "Longueur"), QT_TRANSLATE_NOOP("Menuiserie", "longueur")),
    (QT_TRANSLATE_NOOP("Menuiserie", "Largeur"), QT_TRANSLATE_NOOP("Menuiserie", "largeur")),
    (QT_TRANSLATE_NOOP("Menuiserie", "Épaisseur"), QT_TRANSLATE_NOOP("Menuiserie", "épaisseur")),
)


def axis_names(face: str) -> dict[str, str]:
    """Noms (à traduire) des axes u et v de ``face`` pour les libellés du panneau : ``U`` et ``V``
    avec majuscule, ``u`` et ``v`` sans ; ``{u}`` d'un libellé devient « largeur » sur un bout."""
    frame = face_frame(Face(face))
    return {
        "U": _AXIS_NAMES[frame.u][0],
        "u": _AXIS_NAMES[frame.u][1],
        "V": _AXIS_NAMES[frame.v][0],
        "v": _AXIS_NAMES[frame.v][1],
    }
