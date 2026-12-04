# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lecture et écriture des encombrements stockés dans une pièce en bois (ADR 0074).

Niveau le plus bas du suivi de l'encombrement du dessin : ``DrawnBounds`` et ``SourceBounds`` sont
des listes de deux ``App::PropertyVector`` (coin minimal, coin maximal). Ce module n'importe rien
des autres modules de la pièce en bois, pour que ``execute()`` puisse l'utiliser. La logique de
référence est dans :mod:`.drawn_reference`.
"""

from __future__ import annotations

import FreeCAD as App

from freecad.menuiserie.core.drawn_bounds import Bounds, validated_bounds
from freecad.menuiserie.features.freecad_types import DocumentObject

__all__ = ["read_bounds", "write_bounds"]


def read_bounds(obj: DocumentObject, name: str) -> Bounds | None:
    """Encombrement stocké dans la propriété ``name`` de ``obj``, ``None`` si la propriété manque,
    est vide ou invalide (cf. :func:`.core.drawn_bounds.validated_bounds`)."""
    if name not in obj.PropertiesList:
        return None
    return validated_bounds([(vector.x, vector.y, vector.z) for vector in getattr(obj, name)])


def write_bounds(obj: DocumentObject, name: str, bounds: Bounds | None) -> bool:
    """Écrit ``bounds`` (``None`` : liste vide) dans la propriété ``name`` de ``obj``, seulement
    si la valeur change. Vrai si la propriété a été écrite ; faux si elle manque ou est à jour."""
    if name not in obj.PropertiesList:
        return False
    wanted = [] if bounds is None else list(bounds.points())
    current = [(vector.x, vector.y, vector.z) for vector in getattr(obj, name)]
    if current == wanted:
        return False
    setattr(obj, name, [App.Vector(*corner) for corner in wanted])
    return True
