# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ensemble d'un élément sélectionné (J6d, ADR 0081, audit du 2026-12-06, p4).

Séparé de :mod:`.picked` : celui-ci est un module de bas niveau (lu par ``snap_geometry``, donc
par le repère de la pièce en bois), alors que la recherche de l'ensemble lit la pièce usinée et
la pièce en bois.
"""

from __future__ import annotations

from freecad.menuiserie.features.freecad_types import LINK_TYPES, DocumentObject
from freecad.menuiserie.features.furniture import furniture_of, is_furniture
from freecad.menuiserie.features.machined_part import is_machined_part
from freecad.menuiserie.features.picked import PickedElement, path_objects
from freecad.menuiserie.features.shaped_part import is_timber

__all__ = ["furniture_candidate"]


def furniture_candidate(element: PickedElement) -> DocumentObject | None:
    """Ensemble dont l'élément sélectionné est un membre : celui de la pièce de bois ou en bois
    (ou de la brute de la pièce usinée) la plus profonde du chemin, ou l'ensemble lui-même ;
    ``None`` sinon. L'ensemble n'est pas cherché derrière un lien."""
    for obj in reversed(path_objects(element)):
        if obj.TypeId in LINK_TYPES:
            return None
        if is_furniture(obj):
            return obj
        blank = obj.Base if is_machined_part(obj) else obj
        if is_timber(blank):
            return furniture_of(blank)
    return None
