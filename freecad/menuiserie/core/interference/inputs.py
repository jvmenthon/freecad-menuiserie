# SPDX-License-Identifier: LGPL-2.1-or-later
"""Données de la vérification : pièces, liaisons déclarées, entrées, oracle géométrique, cache.

Les formes sont des objets opaques que seul un :class:`ShapeOracle` sait mesurer (OCC dans
``features/interference_occ``, un faux dans les tests). Les entrées sont soit déjà lues
(:class:`CheckInputs`), soit données par un lecteur par étapes (:data:`InputReader`).
"""

from __future__ import annotations

from collections.abc import Collection, Generator, Hashable, Mapping
from dataclasses import dataclass, field
from typing import Final, NamedTuple, Protocol

from freecad.menuiserie.core.geometry import Box, PlacedBlock
from freecad.menuiserie.core.interference.model import PairKey, PairMeasures

__all__ = [
    "MAX_CHECKED_PARTS",
    "CheckInputs",
    "CheckedPart",
    "CommonVolume",
    "DeclaredLink",
    "InputReader",
    "InterferenceCache",
    "ShapeOracle",
]

MAX_CHECKED_PARTS: Final = 5000  # au-delà, une vérification du document entier est refusée


@dataclass(frozen=True)
class CheckedPart:
    """Une pièce vérifiée.

    ``name`` : identifiant stable (nom de l'objet affiché, ou du lien pour une copie par lien) ;
    ``label`` : libellé pour l'affichage ; ``box`` : boîte globale ; ``signature`` : valeur qui
    change quand la forme ou le placement global change (invalide le cache) ; ``origin`` : clé
    d'origine des copies de répétition ; ``shape`` : forme opaque en coordonnées globales ;
    ``block`` : la planche brute, si la pièce en est une sans usinage (chemin rapide).
    """

    name: str
    label: str
    box: Box
    signature: Hashable
    origin: str = ""
    shape: object = None
    block: PlacedBlock | None = None


@dataclass(frozen=True)
class DeclaredLink:
    """Assemblage ou liaison déclarée entre deux pièces ; ``holds`` faux : assemblage défait."""

    first: str
    second: str
    holds: bool = True


class CommonVolume(NamedTuple):
    """Volume commun de deux formes et dimensions de sa boîte (mm³ et mm)."""

    volume: float
    dimensions: tuple[float, float, float]


class ShapeOracle(Protocol):
    """Calculs géométriques sur les formes de deux pièces (remplaçable par un faux en test)."""

    def distance(self, first: CheckedPart, second: CheckedPart) -> float:
        """Distance minimale entre les deux formes (0 si elles se touchent ou se chevauchent)."""

    def common(self, first: CheckedPart, second: CheckedPart) -> CommonVolume:
        """Volume commun et dimensions de sa boîte (dans le repère de ``first``)."""

    def contact_area(self, first: CheckedPart, second: CheckedPart, tolerance_mm: float) -> float:
        """Surface (mm²) où des faces planes en vis-à-vis se touchent à ``tolerance_mm`` près."""


@dataclass(frozen=True)
class CheckInputs:
    """Ce que le document fournit : pièces, liaisons déclarées, profondeurs dans Structure et
    portée (``None`` : tout le document)."""

    parts: tuple[CheckedPart, ...]
    links: tuple[DeclaredLink, ...] = ()
    depths: Mapping[str, int] = field(default_factory=dict)
    scope: frozenset[str] | None = None


# Lecture des pièces par étapes : un ``yield`` par objet lu, rend les entrées à la fin.
InputReader = Generator[None, None, CheckInputs]


@dataclass
class InterferenceCache:
    """Mesures déjà faites par paire, gardées d'une vérification à l'autre.

    Une entrée vaut tant que les signatures des deux pièces (forme et placement global) et les
    seuils sont les mêmes ; sinon elle est recalculée. À réinitialiser avec :meth:`clear`."""

    measures: dict[PairKey, tuple[Hashable, PairMeasures]] = field(default_factory=dict)
    distances: dict[PairKey, tuple[Hashable, float]] = field(default_factory=dict)

    def clear(self) -> None:
        """Oublie toutes les mesures."""
        self.measures.clear()
        self.distances.clear()

    def forget_missing(self, names: Collection[str]) -> None:
        """Oublie les paires dont une pièce n'existe plus."""
        known = frozenset(names)
        for table in (self.measures, self.distances):
            for key in [k for k in table if k[0] not in known or k[1] not in known]:
                del table[key]
