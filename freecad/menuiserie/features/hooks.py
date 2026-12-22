# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre de crochets des proxys de base (ADR 0081, audit du 2026-12-06, F2).

Les proxys de base (pièce de bois, pièce en bois, ensemble, répétition, Distance, assemblage)
doivent réagir à la restauration, au changement et à la suppression de leur objet par des règles
qui vivent dans des modules de plus haut niveau (liaisons d'un ensemble, copies d'une répétition).
Un import de ces modules, même différé, ferait un cycle de dépendances : le proxy appelle donc
un crochet, et ce sont les modules de haut niveau qui s'y inscrivent (``furniture_hooks``,
``repeat_hooks``, ``machined_hooks``, importés par ``features/__init__.py`` : un document se
recalcule dans ``freecadcmd`` sans interface). Ce module est de bas niveau : il n'importe aucun
autre module de ``features/`` hors ``freecad_types`` et ``i18n`` (journal de la vue rapport).

Un crochet sans inscrit ne fait rien. ``priority`` ordonne les inscrits (le plus petit d'abord,
à égalité l'ordre d'inscription).

Les registres sont des instances de module (``PARTS``, ``FURNITURE``…) : c'est l'exception
documentée à la règle « pas d'état global » de CONTRIBUTING (ADR 0081). Ils sont écrits une seule
fois, à l'import de ``features/``, puis seulement lus ; les tests qui inscrivent un crochet le
font dans :func:`isolated_registries` (sauvegarde et restauration) ou vident un registre par
:func:`reset_registries`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Final, Generic, ParamSpec

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_error, translated

__all__ = [
    "DISTANCES",
    "FURNITURE",
    "JOINTS",
    "MACHININGS",
    "PARTS",
    "REPEATS",
    "SHAPED_PARTS",
    "Hook",
    "ProxyHooks",
    "isolated_registries",
    "reset_registries",
]

P = ParamSpec("P")

_RESTORE_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Réouverture du document : {name} a échoué ({kind} : {error})."
)


class Hook(Generic[P]):
    """Liste ordonnée de fonctions appelées ensemble (patron Observer).

    ``isolated`` vrai (crochets de restauration) : un inscrit qui lève n'empêche pas les suivants,
    et l'erreur est consignée dans la vue rapport ; faux (défaut) : la première exception remonte
    et arrête les suivants."""

    def __init__(self, *, isolated: bool = False) -> None:
        self.isolated = isolated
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

    def clear(self) -> None:
        """Retire tous les inscrits (tests)."""
        self._handlers.clear()

    def run(self, *args: P.args, **kwargs: P.kwargs) -> None:
        """Appelle chaque inscrit. Crochet ordinaire : une exception arrête les suivants et
        remonte. Crochet isolé : chaque exception est consignée (``Exception`` seulement), les
        suivants sont appelés."""
        for handler in self.handlers():
            if not self.isolated:
                handler(*args, **kwargs)
                continue
            try:
                handler(*args, **kwargs)
            except Exception as error:  # pylint: disable=broad-exception-caught  # restauration
                name = getattr(handler, "__qualname__", repr(handler))
                report_error(
                    translated(
                        _RESTORE_FAILED,
                        {"name": name, "kind": type(error).__name__, "error": str(error)},
                    )
                )


def _isolated_hook() -> Hook[[DocumentObject]]:
    """Crochet de réouverture : un inscrit qui échoue n'empêche pas les suivants."""
    return Hook(isolated=True)


@dataclass(frozen=True)
class ProxyHooks:
    """Crochets d'un type d'objet : réouverture du document, changement d'une propriété par
    l'utilisateur, recalcul et suppression de l'objet (``released`` : suppression d'un ensemble
    par l'interface). Chaque fonction reçoit l'objet FreeCAD
    (et le nom de la propriété pour ``changed``)."""

    restored: Hook[[DocumentObject]] = field(default_factory=_isolated_hook)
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
MACHININGS: Final = ProxyHooks()  # usinage d'une pièce (``PartMachining``)


_REGISTRIES: Final = (PARTS, SHAPED_PARTS, FURNITURE, REPEATS, DISTANCES, JOINTS, MACHININGS)
_HOOK_NAMES: Final = ("restored", "changed", "executed", "removed", "released")


def reset_registries() -> None:
    """Vide tous les registres (tests : les inscriptions de ``features/__init__.py`` sont perdues
    jusqu'à une restauration par :func:`isolated_registries`)."""
    for registry in _REGISTRIES:
        for name in _HOOK_NAMES:
            getattr(registry, name).clear()


@contextmanager
def isolated_registries() -> Iterator[None]:
    """Sauvegarde les inscrits de chaque registre et les rend à la sortie, quoi qu'un test y ait
    inscrit ou retiré dans le bloc."""
    saved = [
        (hook, list(hook._handlers))  # pylint: disable=protected-access
        for registry in _REGISTRIES
        for hook in (getattr(registry, name) for name in _HOOK_NAMES)
    ]
    try:
        yield
    finally:
        for hook, handlers in saved:
            hook._handlers[:] = handlers  # pylint: disable=protected-access
