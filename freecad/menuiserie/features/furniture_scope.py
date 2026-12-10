# SPDX-License-Identifier: LGPL-2.1-or-later
"""Membres d'un ensemble et ensemble commun à deux objets (``members_of`` est ré-exporté par
``furniture_bindings``)."""

from __future__ import annotations

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import ancestors, furniture_of

__all__ = ["common_furniture", "members_of"]


def members_of(furniture: DocumentObject) -> list[DocumentObject]:
    """Membres directs de ``furniture`` (``InList`` filtrée par le lien ``Furniture``), par nom."""
    found = {obj.Name: obj for obj in furniture.InList if furniture_of(obj) == furniture}
    return [found[name] for name in sorted(found)]


def common_furniture(first: DocumentObject, second: DocumentObject) -> DocumentObject | None:
    """Ensemble le plus proche qui contient ``first`` et ``second`` (directement ou par ses
    sous-ensembles), ``None`` si aucun."""
    above = ancestors(first)
    return next((f for f in ancestors(second) if f in above), None)
