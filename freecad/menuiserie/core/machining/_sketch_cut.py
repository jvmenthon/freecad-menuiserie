# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse (spécification § 4.2 et § 4.3, lot U-f, ADR 0083).

Module privé, pur. Le contour fermé d'une esquisse Sketcher posée sur une face de la pièce est
extrudé sur la profondeur (0 : débouchant) dans le repère de cette face. La lecture de l'esquisse
et la forme sont côté FreeCAD (``features/part_machining_sketch``) ; ce module donne ce qui n'en
dépend pas : la description (:class:`SketchCut`), la face que l'esquisse désigne par son plan
(:func:`face_of_plane`), l'étendue de l'extrusion (:func:`sketch_span`) et les cotes nommées d'une
esquisse (:class:`SketchDatum`, :func:`datum_kind`).

Deux modes de pose (``SketchPlacement``, ADR 0089) :

- ``drawn`` (« Comme dessinée ») : l'esquisse est posée par l'utilisateur, son plan doit être
  parallèle (à 1° près) à une face de la pièce ; la face est celle du côté duquel l'esquisse se
  trouve (``Z+`` si elle est au milieu de la pièce). La position de l'esquisse le long de la
  normale ne compte pas : le contour est projeté sur la face.
- ``part`` (« Sur cette pièce ») : le contour est lu dans le repère propre de l'esquisse ; son
  origine est posée au point (u, v) des cotes ancrées de la face choisie, ses axes X et Y sur les
  axes u et v de la face, tournés de ``rotation``. Le plan de l'esquisse ne compte plus. La
  transformation esquisse → repère local de la pièce est dans :mod:`.sketch_pose`
  (:class:`~.sketch_pose.SketchPose`, :func:`~.sketch_pose.fit_to_face` pour le passage sans saut
  de ``drawn`` à ``part``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Final

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._anchor import Anchored
from freecad.menuiserie.core.machining._drilling import OVERRUN_MM
from freecad.menuiserie.core.machining._errors import (
    DEPTH_NEGATIVE,
    MachiningError,
    require_finite,
)
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame

__all__ = [
    "MAX_SKETCH_GEOMETRIES",
    "PARALLEL_TOLERANCE_DEG",
    "SKETCH_FAMILY",
    "SKETCH_NOT_PARALLEL",
    "SKETCH_TOO_COMPLEX",
    "DatumKind",
    "SketchCut",
    "SketchDatum",
    "SketchPlacement",
    "SketchSpan",
    "check_sketch_geometries",
    "datum_kind",
    "face_of_plane",
    "is_parallel_to",
    "sketch_span",
]

SKETCH_FAMILY: Final = "sketch"  # valeur de ``Family``, persistée : jamais renommée
MAX_SKETCH_GEOMETRIES: Final = 500  # plafond des géométries d'une esquisse découpante
PARALLEL_TOLERANCE_DEG: Final = 1.0  # écart d'angle toléré entre le plan de l'esquisse et la face

SKETCH_NOT_PARALLEL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse n'est parallèle à aucune face de la pièce : posez-la sur une face (à 1° près).",
)
SKETCH_TOO_COMPLEX: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse compte {count} géométries : une découpe en accepte {maximum} au plus.",
)
_COS_TOLERANCE: Final = math.cos(math.radians(PARALLEL_TOLERANCE_DEG))
_AXES: Final = range(3)


class SketchPlacement(str, Enum):
    """Pose du contour d'une découpe par esquisse ; les valeurs sont persistées : jamais
    renommées."""

    DRAWN = "drawn"  # « Comme dessinée » : à sa place dans l'espace
    PART = "part"  # « Sur cette pièce » : origine posée au point (u, v) de la face


@dataclass(frozen=True)
class SketchCut:
    """Découpe par esquisse : ``depth`` mm depuis ``face`` (0 : débouchant) ; ``sketch`` : libellé
    de l'esquisse (affichage du plan de pièce et du débit seulement, rempli par ``features/``).

    ``placement`` : pose du contour. En mode ``part``, ``u`` et ``v`` donnent la position de
    l'origine de l'esquisse sur la face (cotes ancrées, centre par défaut) et ``rotation`` (degrés,
    sens direct dans la face) tourne le dessin autour de cette origine ; ils sont ignorés en mode
    ``drawn``."""

    face: Face = Face.Z_POS
    depth: float = 0.0
    sketch: str = ""
    placement: SketchPlacement = SketchPlacement.DRAWN
    u: Anchored = field(default_factory=Anchored)
    v: Anchored = field(default_factory=Anchored)
    rotation: float = 0.0

    def __post_init__(self) -> None:
        require_finite(self.depth, self.rotation)
        if self.depth < 0:
            raise MachiningError(DEPTH_NEGATIVE, {})


@dataclass(frozen=True)
class SketchSpan:
    """Extrusion d'une découpe par esquisse dans le repère local de la pièce : le contour est posé
    à la coordonnée ``plane`` (hors de la pièce, ``OVERRUN_MM`` au-delà de la face) de l'axe
    ``axis`` et extrudé de ``length`` mm dans le sens ``direction`` (+1 ou -1, entrant)."""

    axis: int
    plane: float
    length: float
    direction: int

    @property
    def vector(self) -> tuple[float, float, float]:
        """Vecteur d'extrusion (longueur comprise)."""
        components = [0.0, 0.0, 0.0]
        components[self.axis] = self.direction * self.length
        return components[0], components[1], components[2]


def sketch_span(size: PartSize, cut: SketchCut) -> SketchSpan:
    """Étendue de l'extrusion de ``cut`` sur la pièce de cotes ``size`` : depuis la face (plus
    ``OVERRUN_MM`` dehors) sur la profondeur, ou de part en part (plus ``OVERRUN_MM`` à la sortie)
    si elle est nulle ou au moins égale à l'épaisseur traversée."""
    frame = face_frame(cut.face)
    through = size.along(frame.normal)
    surface = through if frame.outward > 0 else 0.0
    cut_depth = cut.depth if 0 < cut.depth < through else through + OVERRUN_MM
    return SketchSpan(
        frame.normal,
        surface + frame.outward * OVERRUN_MM,
        OVERRUN_MM + cut_depth,
        -frame.outward,
    )


def check_sketch_geometries(count: int) -> None:
    """``MachiningError`` si une esquisse découpante compte plus de :data:`MAX_SKETCH_GEOMETRIES`
    géométries : à contrôler avant de construire la face et la booléenne (temps de calcul)."""
    if count > MAX_SKETCH_GEOMETRIES:
        params = {"count": str(count), "maximum": str(MAX_SKETCH_GEOMETRIES)}
        raise MachiningError(SKETCH_TOO_COMPLEX, params)


def is_parallel_to(normal: Vec3, face: Face) -> bool:
    """Vrai si un plan de normale ``normal`` (repère local de la pièce) est parallèle à ``face``
    à :data:`PARALLEL_TOLERANCE_DEG` près."""
    length = math.sqrt(sum(normal.component(axis) ** 2 for axis in _AXES))
    if length == 0.0:
        return False
    return abs(normal.component(face_frame(face).normal)) / length >= _COS_TOLERANCE


def face_of_plane(size: PartSize, normal: Vec3, origin: Vec3) -> Face:
    """Face de la pièce de cotes ``size`` que désigne le plan d'une esquisse (repère local) :
    celle dont la normale est la sienne à :data:`PARALLEL_TOLERANCE_DEG` près, du côté où se
    trouve ``origin`` (``+`` si elle est au milieu). ``MachiningError`` si aucune face ne
    convient."""
    for axis, letter in zip(_AXES, "XYZ", strict=True):
        probe = Face(f"{letter}+")
        if is_parallel_to(normal, probe):
            sign = "+" if origin.component(axis) >= size.along(axis) / 2 else "-"
            return Face(f"{letter}{sign}")
    raise MachiningError(SKETCH_NOT_PARALLEL, {})


class DatumKind(str, Enum):
    """Nature d'une cote nommée d'une esquisse : longueur (mm) ou angle (degrés)."""

    LENGTH = "length"
    ANGLE = "angle"


@dataclass(frozen=True)
class SketchDatum:
    """Cote nommée (contrainte pilotante avec nom) d'une esquisse : nom, nature et valeur en mm ou
    en degrés."""

    name: str
    kind: DatumKind
    value: float


_LENGTH_TYPES: Final = frozenset({"Distance", "DistanceX", "DistanceY", "Radius", "Diameter"})


def datum_kind(constraint_type: str) -> DatumKind | None:
    """Nature de la cote d'une contrainte Sketcher de type ``constraint_type`` ; ``None`` si ce
    n'est pas une cote (coïncidence, tangence, symétrie…)."""
    if constraint_type in _LENGTH_TYPES:
        return DatumKind.LENGTH
    if constraint_type == "Angle":
        return DatumKind.ANGLE
    return None
