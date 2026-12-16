# SPDX-License-Identifier: LGPL-2.1-or-later
"""Calculs géométriques de la vérification avec OpenCASCADE (ADR 0085).

:class:`OccOracle` mesure deux formes ``Part.Shape`` en coordonnées globales
(``CheckedPart.shape``) :

- **volume commun** : ``Shape.common`` ; ses dimensions sont celles de sa boîte dans le repère de
  la première pièce (``Shape.Placement``), pas dans le repère du document : deux planches qui se
  croisent dans un meuble tourné donnent leurs vraies dimensions ;
- **distance** : ``Shape.distToShape`` ;
- **surface de contact** : somme, sur les paires de faces planes en vis-à-vis (normales opposées,
  plans distants de ``tolérance`` au plus), de l'aire de leur intersection. La seconde face est
  d'abord ramenée dans le plan de la première (translation de l'écart, au plus la tolérance, et
  même sens : un jeu de 1e-7 mm ou un recouvrement de 0,005 mm ne change pas la surface), puis
  ``common`` de deux faces coplanaires donne leur partie commune, trous et contours compris. Les
  faces courbes ne comptent pas (contact par une face plane seulement) ; si OCC échoue sur une
  paire de faces, on retient l'intersection de leurs boîtes englobantes (majorant) plutôt que
  d'ignorer le contact. Arêtes et points : surface nulle.
"""

from __future__ import annotations

import math
from typing import Any, Final

import FreeCAD as App
import Part

from freecad.menuiserie.core.interference.engine import CheckedPart, CommonVolume

__all__ = ["OccOracle"]

_OPPOSITE: Final = 1.0e-12  # 1 + n.n' en deçà duquel deux normales sont opposées (~1,4e-6 rad)
_Vec = tuple[float, float, float]
_FaceInfo = tuple[Any, _Vec, float, tuple[float, ...]]  # face, normale sortante, c = n.p, boîte


def _shape(part: CheckedPart) -> Any:
    return part.shape


def _planar_faces(shape: Any) -> list[_FaceInfo]:
    """Faces planes de ``shape`` : (face, normale sortante, position du plan, boîte englobante)."""
    found: list[_FaceInfo] = []
    for face in shape.Faces:
        if not isinstance(face.Surface, Part.Plane):
            continue
        u_low, u_high, v_low, v_high = face.ParameterRange
        u, v = (u_low + u_high) / 2, (v_low + v_high) / 2
        normal, point = face.normalAt(u, v), face.valueAt(u, v)
        unit = (normal.x, normal.y, normal.z)
        offset = unit[0] * point.x + unit[1] * point.y + unit[2] * point.z
        box = face.BoundBox
        found.append(
            (face, unit, offset, (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax))
        )
    return found


def _boxes_meet(first: tuple[float, ...], second: tuple[float, ...], margin: float) -> bool:
    return all(
        first[i] <= second[i + 3] + margin and second[i] <= first[i + 3] + margin for i in range(3)
    )


def _box_overlap_area(first: tuple[float, ...], second: tuple[float, ...]) -> float:
    """Majorant de la surface commune de deux faces : produit des deux plus grands recouvrements
    de leurs boîtes (le troisième est l'épaisseur de la face)."""
    spans = sorted(
        max(0.0, min(first[i + 3], second[i + 3]) - max(first[i], second[i])) for i in range(3)
    )
    return spans[1] * spans[2]


def _common_area(first: _FaceInfo, second: _FaceInfo) -> float:
    """Aire commune de deux faces planes en vis-à-vis, la seconde ramenée dans le plan de la
    première."""
    face_a, normal, offset_a, box_a = first
    face_b, _normal_b, offset_b, box_b = second
    try:
        moved = face_b.copy()
        moved.reverse()  # même sens que la première face : l'intersection ne dépend pas du sens
        shift = offset_a + offset_b  # écart des plans le long de la normale de la première
        if abs(shift) > 0.0:
            moved.translate(App.Vector(normal[0] * shift, normal[1] * shift, normal[2] * shift))
        common = face_a.common(moved)
        return 0.0 if common.isNull() else float(common.Area)
    except Part.OCCError:
        return _box_overlap_area(box_a, box_b)


class OccOracle:
    """:class:`~freecad.menuiserie.core.interference.engine.ShapeOracle` d'OpenCASCADE."""

    def distance(self, first: CheckedPart, second: CheckedPart) -> float:
        """Distance minimale entre les deux formes (``distToShape``)."""
        return max(0.0, float(_shape(first).distToShape(_shape(second))[0]))

    def common(self, first: CheckedPart, second: CheckedPart) -> CommonVolume:
        """Volume commun et dimensions de sa boîte dans le repère de ``first``."""
        try:
            common = _shape(first).common(_shape(second))
        except Part.OCCError:
            App.Console.PrintLog("Menuiserie : volume commun non calculé (échec d'OpenCASCADE).\n")
            return CommonVolume(0.0, (0.0, 0.0, 0.0))
        volume = max(0.0, float(common.Volume)) if common.Solids else 0.0
        if volume == 0.0:
            return CommonVolume(0.0, (0.0, 0.0, 0.0))
        local = common.copy()
        local.transformShape(_shape(first).Placement.inverse().toMatrix())
        box = local.BoundBox
        return CommonVolume(volume, (box.XLength, box.YLength, box.ZLength))

    def contact_area(self, first: CheckedPart, second: CheckedPart, tolerance_mm: float) -> float:
        """Surface de contact : faces planes en vis-à-vis à ``tolerance_mm`` près (voir le
        module)."""
        faces_b = _planar_faces(_shape(second))
        total = 0.0
        for info_a in _planar_faces(_shape(first)):
            for info_b in faces_b:
                if self._facing(info_a, info_b, tolerance_mm):
                    total += _common_area(info_a, info_b)
        return total

    @staticmethod
    def _facing(first: _FaceInfo, second: _FaceInfo, tolerance_mm: float) -> bool:
        """Vrai si les faces ont des normales opposées, des plans à ``tolerance_mm`` au plus l'un
        de l'autre et des boîtes qui se touchent."""
        _face_a, normal_a, offset_a, box_a = first
        _face_b, normal_b, offset_b, box_b = second
        dot = sum(a * b for a, b in zip(normal_a, normal_b, strict=True))
        return (
            1.0 + dot <= _OPPOSITE
            and math.fabs(offset_a + offset_b) <= tolerance_mm
            and _boxes_meet(box_a, box_b, tolerance_mm)
        )
