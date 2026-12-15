# SPDX-License-Identifier: LGPL-2.1-or-later
"""Chemin de sélection d'un objet rangé dans des conteneurs géométriques (Std Part).

Sélectionner un objet par son seul nom laisse sa ligne de l'arbre natif repliée sous son
conteneur ; le sélectionner par le chemin depuis le conteneur extérieur (``"Part.Piece."``), comme
un clic dans la vue 3D, la rend visible. :func:`container_chain` lit ce chemin,
:func:`selection_target` en fait l'objet et le sous-nom à sélectionner ;
:func:`selected_name` fait l'inverse pour un observateur de sélection. Lecture seule, sans
import de FreeCAD (objets lus par leur interface) : réutilisable par tout atelier.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

__all__ = ["MAX_DEPTH", "container_chain", "selected_name", "selection_target"]

MAX_DEPTH: Final = 64  # garde contre un document incohérent (cycle de conteneurs)


def _container_of(obj: Any) -> Any | None:
    try:
        return obj.getParentGeoFeatureGroup()
    except (AttributeError, ReferenceError, RuntimeError):
        return None


def container_chain(obj: Any) -> list[str]:
    """Noms des conteneurs géométriques de ``obj``, du plus extérieur au plus proche, puis
    ``obj`` lui-même (``[obj.Name]`` s'il est à la racine)."""
    chain = [str(obj.Name)]
    parent = _container_of(obj)
    while parent is not None and str(parent.Name) not in chain and len(chain) < MAX_DEPTH:
        chain.append(str(parent.Name))
        parent = _container_of(parent)
    return chain[::-1]


def selected_name(doc: Any, name: str, sub: str) -> str:
    """Nom de l'objet désigné par une notification de sélection : celui au bout du sous-nom
    ``sub`` de ``name`` (``"Part"`` et ``"Piece.Face3"`` → ``"Piece"``), sinon ``name``."""
    if not sub:
        return name
    top = doc.getObject(name)
    try:
        target = top.getSubObject(sub, retType=1) if top is not None else None
    except (AttributeError, ReferenceError, RuntimeError, ValueError):
        target = None
    return str(target.Name) if target is not None else name


def selection_target(chain: Sequence[str]) -> tuple[str, str]:
    """Objet à sélectionner et sous-nom pour l'objet au bout de ``chain`` (noms des conteneurs
    géométriques, du plus extérieur à l'objet) : le conteneur extérieur et le chemin jusqu'à
    l'objet (``"Part.Piece."``), comme un clic dans la vue 3D. L'arbre natif retrouve ainsi la
    ligne de l'objet et déplie ses parents. Sans conteneur : l'objet lui-même, sans sous-nom."""
    if not chain:
        raise ValueError("chaîne vide")
    top, *rest = chain
    return top, "".join(f"{name}." for name in rest)
