# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte sur la **forme réelle** de la pièce traversante (spécification § 5 bis point 3, ADR
0083, lot U-i).

Une pièce traversante en biais, tournée, ronde (cylindre dessiné) ou profilée laisse son empreinte
exacte, jamais celle de sa boîte d'encombrement (comme la feuillure de l'ADR 0077). Pour chaque
pièce : sa forme brute (``Shape``) est posée dans le repère de la pièce à découper par les
``Placement`` globaux des deux pièces, agrandie du jeu par ``makeOffsetShape`` (angles vifs, puis
jonction « arc » si cela échoue), limitée à la couche de profondeur si l'empreinte est borgne ; la
pièce touche la pièce à découper si leur **intersection** (``common``) a un volume. Le résultat est
un :class:`~freecad.menuiserie.features.solids.NativeSolid` que la pièce usinée retire.

Une forme illisible (pièce sans forme) laisse le repli sur la boîte du module pur ; une forme qui ne
s'agrandit pas ou dont une booléenne échoue est signalée (``approximated``) et prise par sa boîte.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

import FreeCAD as App
import Part

from freecad.menuiserie.core.machining import FootprintLimits
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.solids import NativeSolid, offset_solid, solid_shape

__all__ = ["Outcome", "ShapeFootprint", "shape_footprint"]

_MIN_COMMON_MM3: Final = 0.1  # en deçà : contact ou frôlement, la pièce ne découpe rien


class Outcome(Enum):
    """Sort d'une pièce traversante : empreinte calculée, ne touche pas la pièce, forme illisible
    (repli sur la boîte, sans avertissement), forme non agrandie (repli sur la boîte, avertie)."""

    CUT = "cut"
    APART = "apart"
    NO_SHAPE = "no_shape"
    APPROXIMATED = "approximated"


@dataclass(frozen=True)
class ShapeFootprint:
    """Empreinte d'une pièce traversante : son sort, et son solide si ``outcome`` est ``CUT``."""

    outcome: Outcome
    solid: NativeSolid | None = None


def _local_shape(part: DocumentObject) -> Any | None:
    """Copie de la forme brute de ``part`` dans son propre repère (``Placement`` remis à zéro),
    ``None`` si elle n'en a pas (encore)."""
    shape = getattr(part, "Shape", None)
    if shape is None or shape.isNull() or not shape.Solids:
        return None
    local = shape.copy()
    local.Placement = App.Placement()
    return local


def _in_host_frame(through: DocumentObject, host: DocumentObject) -> Any | None:
    """Forme de ``through`` posée dans le repère local de ``host`` (``Placement`` globaux)."""
    shape = _local_shape(through)
    if shape is None:
        return None
    to_host = host.getGlobalPlacement().inverse().multiply(through.getGlobalPlacement())
    shape.transformShape(to_host.toMatrix())
    return shape


def _volume(shape: Any) -> float:
    """Volume de ``shape`` (0 si vide)."""
    return 0.0 if shape.isNull() else float(shape.Volume)


def _layer(host_shape: Any, limits: FootprintLimits) -> Any:
    """Matière de la pièce à découper dans la couche de l'empreinte (toute la pièce si elle n'est
    pas borgne)."""
    if not limits.layered:
        return host_shape
    return host_shape.common(solid_shape(limits.real))


def _tool(grown: Any, limits: FootprintLimits) -> Any:
    """Forme agrandie limitée à la couche de l'outil (``tool`` dépasse de la pièce : coupe
    franche)."""
    if not limits.layered:
        return grown
    return grown.common(solid_shape(limits.tool))


def shape_footprint(
    through: DocumentObject, host: DocumentObject, limits: FootprintLimits, gap: float
) -> ShapeFootprint:
    """Empreinte de la forme réelle de ``through`` (brute) de jeu ``gap`` dans la pièce ``host``
    (brute), bornée par ``limits``. Jamais d'exception OCC : un échec est ``APPROXIMATED``."""
    raw = _in_host_frame(through, host)
    matter = _local_shape(host)
    if raw is None or matter is None:
        return ShapeFootprint(Outcome.NO_SHAPE)
    try:
        if _volume(_layer(matter, limits).common(raw)) <= _MIN_COMMON_MM3:
            return ShapeFootprint(Outcome.APART)
        grown = offset_solid(raw, gap)
        if grown is None:
            return ShapeFootprint(Outcome.APPROXIMATED)
        tool = _tool(grown, limits)
        if _volume(tool) <= 0.0:
            return ShapeFootprint(Outcome.APPROXIMATED)
    except Part.OCCError:
        return ShapeFootprint(Outcome.APPROXIMATED)
    return ShapeFootprint(Outcome.CUT, NativeSolid(tool))
