# SPDX-License-Identifier: LGPL-2.1-or-later
"""Membres d'un ensemble et objets que ses liaisons peuvent citer (mineur M5, revue de la PR #303 ;
``members_of`` est ré-exporté par ``furniture_bindings``)."""

from __future__ import annotations

from freecad.menuiserie.features.distance import distances_of
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import ancestors, furniture_of

__all__ = ["cited_names", "common_furniture", "members_of"]


def cited_names(obj: DocumentObject) -> frozenset[str] | None:
    """``Name`` des pièces et Distances que les liaisons de l'ensemble de ``obj`` peuvent citer :
    ses membres (sous-ensembles compris) et les Distances de l'ensemble et de ses parents.
    ``None`` si ``obj`` n'est pas membre (orphelin : toute citation ``X.Thickness`` compte, comme
    avant). Une formule de l'utilisateur qui cite une autre pièce n'est ainsi pas prise pour une
    liaison de l'atelier (mineur M5)."""
    furniture = furniture_of(obj)
    if furniture is None:
        return None
    scope = [furniture, *ancestors(furniture)]
    names = {o.Name for o in furniture.Document.Objects if furniture in ancestors(o)}
    names.update(d.Name for item in scope for d in distances_of(item))
    return frozenset(names)


def members_of(furniture: DocumentObject) -> list[DocumentObject]:
    """Membres directs de ``furniture`` (``InList`` filtrée par le lien ``Furniture``), par nom."""
    found = {obj.Name: obj for obj in furniture.InList if furniture_of(obj) == furniture}
    return [found[name] for name in sorted(found)]


def common_furniture(first: DocumentObject, second: DocumentObject) -> DocumentObject | None:
    """Ensemble le plus proche qui contient ``first`` et ``second`` (directement ou par ses
    sous-ensembles), ``None`` si aucun."""
    above = ancestors(first)
    return next((f for f in ancestors(second) if f in above), None)
