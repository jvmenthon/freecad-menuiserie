# SPDX-License-Identifier: LGPL-2.1-or-later
"""Distances gardées dans le problème du résolveur (ADR 0074, spécification « Réparer les
assemblages », § 4.4 ; ADR 0022). Lecture seule.

Une Distance gardée relie une face de chaque pièce de deux membres d'un même ensemble, sur un axe
de l'ensemble, avec l'écart mesuré : c'est un lien de faces comme celui d'un assemblage, les deux
faces bougent ensemble.
"""

from __future__ import annotations

from collections.abc import Mapping

from freecad.menuiserie.features.distance import distance_furniture, is_distance, kept_gap_of
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair_model import Permutation
from freecad.menuiserie.features.joint_repair_scope import axis_in_frame
from freecad.menuiserie.kit.resolve import Face, FaceLink, Side

__all__ = ["distance_links"]


def distance_links(
    frame: DocumentObject, permutations: Mapping[str, Permutation | None]
) -> list[FaceLink]:
    """Liens des Distances gardées entre deux pièces du groupe d'équerre avec ``frame`` (repère de
    résolution), par ``Name`` ; une Distance dont l'axe est en biais est ignorée."""
    found: list[FaceLink] = []
    distances = [obj for obj in frame.Document.Objects if is_distance(obj)]
    for item in sorted(distances, key=lambda obj: obj.Name):
        gap = kept_gap_of(item)
        furniture = distance_furniture(item)
        if gap is None or furniture is None:
            continue
        if permutations.get(gap.a) is None or permutations.get(gap.b) is None:
            continue
        mapped = axis_in_frame(frame, furniture.getParentGeoFeatureGroup(), gap.axis.index)
        if mapped is not None:
            axis, sign = mapped
            first = Face(gap.a, axis, _side(gap.a_end, sign))
            second = Face(gap.b, axis, _side(gap.b_end, sign))
            found.append(FaceLink(first, second, float(item.Value.Value)))
    return found


def _side(at_end: bool, sign: int) -> Side:
    """Côté, sur l'axe du repère de résolution, de la face de début ou de fin d'une pièce selon un
    axe de l'ensemble (``sign`` : sens de cet axe dans le repère de résolution)."""
    return Side.HIGH if at_end == (sign > 0) else Side.LOW
