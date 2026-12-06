# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre de crochets des proxys de base (ADR 0081, audit du 2026-12-06, F2).

Les proxys de base (pièce de bois, pièce en bois, ensemble, répétition, Distance, assemblage)
doivent réagir à la restauration, au changement et à la suppression de leur objet par des règles
qui vivent dans des modules de plus haut niveau (liaisons d'un ensemble, copies d'une répétition).
Un import de ces modules, même différé, ferait un cycle de dépendances : le proxy appelle donc
un crochet, et ce sont les modules de haut niveau qui s'y inscrivent (``furniture_hooks``,
``repeat_hooks``, ``machined_hooks``, importés par ``features/__init__.py`` : un document se
recalcule dans ``freecadcmd`` sans interface). Ce module est de bas niveau : il n'importe aucun
autre module de ``features/`` hors ``freecad_types``.

Un crochet sans inscrit ne fait rien. ``priority`` ordonne les inscrits (le plus petit d'abord,
à égalité l'ordre d'inscription).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final, Generic, ParamSpec

from freecad.menuiserie.features.freecad_types import DocumentObject

__all__ = [
    "DISTANCES",
    "FURNITURE",
    "JOINTS",
    "PARTS",
    "REPEATS",
    "SHAPED_PARTS",
    "Hook",
    "ProxyHooks",
]

P = ParamSpec("P")


class Hook(Generic[P]):
    """Liste ordonnée de fonctions appelées ensemble (patron Observer)."""

    def __init__(self) -> None:
        self._handlers: list[tuple[int, int, Callable[P, None]]] = []

    def register(self, handler: Callable[P, None], *, priority: int = 0) -> Callable[P, None]:
        """Inscrit ``handler`` (une seule fois : réinscrire la même fonction est sans effet) ;
        renvoie ``handler``, donc utilisable en décorateur."""
        if all(known is not handler for _, _, known in self._handlers):
            self._handlers.append((priority, len(self._handlers), handler))
            self._handlers.sort(key=lambda entry: entry[:2])
        return handler

    def handlers(self) -> tuple[Callable[P, None], ...]:
        """Inscrits, dans l'ordre d'appel."""
        return tuple(handler for _, _, handler in self._handlers)

    def run(self, *args: P.args, **kwargs: P.kwargs) -> None:
        """Appelle chaque inscrit ; une exception du premier arrête les suivants (elle remonte)."""
        for handler in self.handlers():
            handler(*args, **kwargs)


@dataclass(frozen=True)
class ProxyHooks:
    """Crochets d'un type d'objet : réouverture du document, changement d'une propriété par
    l'utilisateur, recalcul et suppression de l'objet (``released`` : suppression d'un ensemble
    par l'interface). Chaque fonction reçoit l'objet FreeCAD
    (et le nom de la propriété pour ``changed``)."""

    restored: Hook[[DocumentObject]] = field(default_factory=Hook)
    changed: Hook[[DocumentObject, str]] = field(default_factory=Hook)
    executed: Hook[[DocumentObject]] = field(default_factory=Hook)
    removed: Hook[[DocumentObject]] = field(default_factory=Hook)
    # Suppression d'un ensemble par l'interface, avant ``removeObject`` (``FURNITURE`` seul) :
    # ses copies de répétition sont dissociées tant que son Std Part et ses pièces existent.
    released: Hook[[DocumentObject]] = field(default_factory=Hook)


PARTS: Final = ProxyHooks()  # pièce de bois (``WoodPart``) et pièce en bois (``ShapedPart``)
SHAPED_PARTS: Final = ProxyHooks()  # pièce en bois seule (``ShapedPart``)
FURNITURE: Final = ProxyHooks()
REPEATS: Final = ProxyHooks()
DISTANCES: Final = ProxyHooks()
JOINTS: Final = ProxyHooks()  # assemblage (``JointFeature``)
