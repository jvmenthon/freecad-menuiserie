# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formes d'autres objets (pièce traversante, esquisse) posées dans le repère local d'une pièce, et
cotes de cette pièce (empreinte, lot U-i ; découpe par esquisse, lot U-f ; ADR 0083).

Un objet est lu par sa ``Shape`` dans son propre repère (``Placement`` remis à zéro) puis posée par
les ``Placement`` **globaux** des deux objets : la forme suit un Std Part déplacé ou tourné. La
forme de l'objet lu n'est jamais modifiée (copie).
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App

from freecad.menuiserie.core.machining import PartSize
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated_errors
from freecad.menuiserie.features.wood_part_record import dimensions_of

__all__ = ["local_shape", "part_size", "placement_in_host", "shape_in_host_frame"]


def local_shape(obj: DocumentObject, *, solid: bool = True) -> Any | None:
    """Copie de la forme de ``obj`` dans son propre repère (``Placement`` remis à zéro) ; ``None``
    si elle est absente ou vide (sans solide si ``solid``)."""
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull() or (solid and not shape.Solids):
        return None
    local = shape.copy()
    local.Placement = App.Placement()
    return local


def placement_in_host(source: DocumentObject, host: DocumentObject) -> Any:
    """``Placement`` de ``source`` dans le repère local de ``host`` (placements globaux)."""
    return host.getGlobalPlacement().inverse().multiply(source.getGlobalPlacement())


def shape_in_host_frame(
    source: DocumentObject, host: DocumentObject, *, solid: bool = True
) -> Any | None:
    """Forme de ``source`` posée dans le repère local de ``host`` ; ``None`` si ``source`` n'a pas
    de forme (:func:`local_shape`)."""
    shape = local_shape(source, solid=solid)
    if shape is None:
        return None
    shape.transformShape(placement_in_host(source, host).toMatrix())
    return shape


def part_size(part: DocumentObject) -> PartSize:
    """Cotes (``PartSize``) de la pièce de bois ``part`` ; ``ValueError`` traduite si elles sont
    invalides."""
    with translated_errors():
        size = dimensions_of(part)
        return PartSize(size.length, size.width, size.thickness)
