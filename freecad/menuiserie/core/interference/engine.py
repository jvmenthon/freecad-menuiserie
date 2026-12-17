# SPDX-License-Identifier: LGPL-2.1-or-later
"""Moteur de la vérification : mesure des paires par paquets, puis rapport (ADR 0085).

Les formes sont des objets opaques que seul un :class:`ShapeOracle` sait mesurer (OCC dans
``features/interference_occ``, un faux dans les tests). Le calcul est un générateur que
:meth:`InterferenceCheck.step` fait avancer pendant un budget de temps : le tableau Qt appelle
``step`` depuis sa boucle d'événements (progression, bouton « Arrêter »), sans fil d'exécution.
"""

from __future__ import annotations

import time
from collections.abc import Collection, Generator, Hashable, Mapping
from dataclasses import dataclass, field, replace
from typing import Final, NamedTuple, Protocol

from freecad.menuiserie.core.geometry import Box, PlacedBlock
from freecad.menuiserie.core.interference.blocks import block_distance, block_measures
from freecad.menuiserie.core.interference.candidates import candidate_pairs
from freecad.menuiserie.core.interference.classify import Relation, classify_pair, relation_of
from freecad.menuiserie.core.interference.model import (
    GroupFinding,
    InterferenceInput,
    NearestPart,
    PairFinding,
    PairKey,
    PairMeasures,
    pair_key,
)
from freecad.menuiserie.core.interference.report import InterferenceReport, build_report
from freecad.menuiserie.core.interference.settings import InterferenceSettings
from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM

__all__ = [
    "DEFAULT_BUDGET_S",
    "CheckInputs",
    "CheckedPart",
    "CommonVolume",
    "DeclaredLink",
    "InterferenceCache",
    "InterferenceCheck",
    "Progress",
    "ShapeOracle",
]

DEFAULT_BUDGET_S: Final = 0.05  # durée d'un paquet : l'interface reste réactive
_RADIUS_GROWTH: Final = 4.0  # le rayon de recherche de la pièce la plus proche croît par ce facteur
_MAX_SEARCH_ROUNDS: Final = 64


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


@dataclass(frozen=True)
class Progress:
    """Avancement : ``done`` mesures faites sur ``total`` connues à cet instant (le total
    s'allonge quand la recherche des pièces les plus proches commence)."""

    done: int
    total: int
    finished: bool

    @property
    def fraction(self) -> float:
        """Avancement entre 0 et 1."""
        return 1.0 if self.finished or self.total == 0 else min(1.0, self.done / self.total)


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


class _Measurer:
    """Mesure d'une paire : chemin rapide des planches brutes, sinon l'oracle ; avec cache."""

    def __init__(
        self, oracle: ShapeOracle, settings: InterferenceSettings, cache: InterferenceCache
    ) -> None:
        self._oracle = oracle
        self._settings = settings
        self._cache = cache
        # Le chemin rapide utilise la tolérance de ``core.contact`` : réglage différent, OCC.
        self._fast = settings.contact_tolerance_mm == CONTACT_TOLERANCE_MM

    def _stamp(self, first: CheckedPart, second: CheckedPart) -> Hashable:
        settings = self._settings
        return (
            first.signature,
            second.signature,
            settings.contact_tolerance_mm,
            settings.min_collision_volume_mm3,
        )

    def measure(self, first: CheckedPart, second: CheckedPart) -> PairMeasures:
        """Mesures géométriques de la paire (``first`` avant ``second`` par identifiant)."""
        key, stamp = pair_key(first.name, second.name), self._stamp(first, second)
        hit = self._cache.measures.get(key)
        if hit is not None and hit[0] == stamp:
            return hit[1]
        measures = self._compute(first, second)
        self._cache.measures[key] = (stamp, measures)
        return measures

    def distance(self, first: CheckedPart, second: CheckedPart) -> float:
        """Distance minimale entre les deux pièces."""
        key, stamp = pair_key(first.name, second.name), self._stamp(first, second)
        hit = self._cache.distances.get(key)
        if hit is not None and hit[0] == stamp:
            return hit[1]
        value = self._fast_distance(first, second)
        if value is None:
            value = self._oracle.distance(first, second)
        self._cache.distances[key] = (stamp, value)
        return value

    def _fast_distance(self, first: CheckedPart, second: CheckedPart) -> float | None:
        if self._fast and first.block is not None and second.block is not None:
            return block_distance(first.block, second.block)
        return None

    def _compute(self, first: CheckedPart, second: CheckedPart) -> PairMeasures:
        if self._fast and first.block is not None and second.block is not None:
            fast = block_measures(first.block, second.block)
            if fast is not None:
                return fast
        return self._with_oracle(first, second)

    def _with_oracle(self, first: CheckedPart, second: CheckedPart) -> PairMeasures:
        tolerance = self._settings.contact_tolerance_mm
        distance = self._oracle.distance(first, second)
        if distance > tolerance:
            return PairMeasures(distance_mm=distance)
        common = self._oracle.common(first, second)
        shape = PairMeasures(common.volume, common.dimensions, distance)
        if relation_of(shape, self._settings) is Relation.COLLISION:
            return shape
        area = self._oracle.contact_area(first, second, tolerance)
        return replace(shape, contact_area_mm2=area)


class InterferenceCheck:
    """Une vérification en cours, calculée par paquets.

    ::

        check = start_check(doc)  # features/interference.py
        while not check.step(0.05):   # un paquet de 50 ms au plus
            afficher(check.progress)  # barre de progression ; « Arrêter » : ne plus appeler step
        rapport = check.report()

    Le document est lu à la création (formes copiées) : le calcul ne le touche plus.
    """

    def __init__(
        self,
        inputs: CheckInputs,
        oracle: ShapeOracle,
        settings: InterferenceSettings | None = None,
        cache: InterferenceCache | None = None,
    ) -> None:
        self.settings = settings if settings is not None else InterferenceSettings()
        self.cache = cache if cache is not None else InterferenceCache()
        self._inputs = inputs
        self._parts = {part.name: part for part in inputs.parts}
        self._measurer = _Measurer(oracle, self.settings, self.cache)
        self._declared = _declarations(inputs.links, self._parts)
        self._done = 0
        self._total = 0
        self._report: InterferenceReport | None = None
        self._work = self._compute_all()

    @property
    def parts(self) -> Mapping[str, CheckedPart]:
        """Pièces vérifiées, par identifiant (libellés, boîtes)."""
        return self._parts

    @property
    def finished(self) -> bool:
        """Vrai quand le rapport est prêt."""
        return self._report is not None

    @property
    def progress(self) -> Progress:
        """Avancement du calcul."""
        return Progress(self._done, self._total, self.finished)

    def step(self, budget_s: float = DEFAULT_BUDGET_S) -> bool:
        """Calcule pendant ``budget_s`` secondes au plus (une mesure au moins) ; vrai quand le
        rapport est prêt."""
        if self._report is not None:
            return True
        deadline = time.perf_counter() + budget_s
        for _ in self._work:
            if time.perf_counter() >= deadline:
                return False
        return self._report is not None

    def run(self) -> InterferenceReport:
        """Calcul synchrone, d'un seul tenant."""
        self.step(float("inf"))
        return self.report()

    def report(self) -> InterferenceReport:
        """Rapport ; ``RuntimeError`` si le calcul n'est pas terminé."""
        if self._report is None:
            raise RuntimeError("La vérification n'est pas terminée.")
        return self._report

    def _in_scope(self, *names: str) -> bool:
        scope = self._inputs.scope
        return scope is None or any(name in scope for name in names)

    def _compute_all(self) -> Generator[None, None, None]:
        """Le calcul : une étape (``yield``) par mesure d'une paire ou d'une distance."""
        boxes = {name: part.box for name, part in self._parts.items()}
        pairs = candidate_pairs(boxes, self.settings.contact_tolerance_mm)
        self._total = len(pairs)
        findings: list[PairFinding] = []
        touching: list[PairKey] = []
        for key in pairs:
            geometry = self._measurer.measure(self._parts[key[0]], self._parts[key[1]])
            if relation_of(geometry, self.settings) is not Relation.NONE:
                touching.append(key)
            found = self._finding(key, geometry)
            if found is not None:
                findings.append(found)
            self._done += 1
            yield
        links = sorted(key for key, declared in self._declared.items() if declared.holds)
        linked = {name for key in (*touching, *links) for name in key}
        isolated = [name for name in self._parts if name not in linked and self._in_scope(name)]
        nearest: dict[str, NearestPart] = {}
        if len(self._parts) >= 2:
            nearest = yield from self._nearest(isolated)
        data = InterferenceInput(
            boxes=boxes,
            findings=findings,
            touching=touching,
            links=links,
            depths=self._inputs.depths,
            nearest=nearest,
            origins={n: p.origin for n, p in self._parts.items() if p.origin and p.origin != n},
        )
        self._report = self._scoped(build_report(data, self.settings))
        self.cache.forget_missing(self._parts)

    def _finding(self, key: PairKey, geometry: PairMeasures) -> PairFinding | None:
        if not self._in_scope(*key):
            return None
        declared = self._declared.get(key)
        measures = geometry
        if declared is not None:
            measures = replace(geometry, joined=True, undone=not declared.holds)
        return classify_pair(key[0], key[1], measures, self.settings)

    def _scoped(self, report: InterferenceReport) -> InterferenceReport:
        """Rapport restreint à la portée : les lignes « pièce ou groupe » qui n'ont aucune pièce
        dans la sélection (ni contact rattaché) sont retirées."""
        if self._inputs.scope is None:
            return report
        kept = tuple(
            line
            for line in report.lines
            if not isinstance(line, GroupFinding) or line.contacts or self._in_scope(*line.parts)
        )
        return InterferenceReport(kept)

    def _nearest(self, wanted: list[str]) -> Generator[None, None, dict[str, NearestPart]]:
        """Pièce la plus proche de chacune de ``wanted``, par rayons de recherche croissants : un
        voisin à moins de ``rayon`` est forcément candidat, donc le plus proche trouvé à moins de
        ``2 x rayon`` est le vrai plus proche."""
        found: dict[str, NearestPart] = {}
        unresolved = set(wanted)
        boxes = {name: part.box for name, part in self._parts.items()}
        radius = max(self.settings.near_gap_mm, 1.0)
        for _ in range(_MAX_SEARCH_ROUNDS):
            if not unresolved:
                break
            neighbours = _neighbours(boxes, unresolved, radius)
            self._total += sum(len(others) for others in neighbours.values())
            for name in sorted(unresolved):
                best = None
                for other in sorted(neighbours.get(name, ())):
                    distance = self._measurer.distance(self._parts[name], self._parts[other])
                    if best is None or distance < best.distance_mm:
                        best = NearestPart(other, distance)
                    self._done += 1
                    yield
                if best is not None and best.distance_mm <= 2 * radius:
                    found[name] = best
                    unresolved.discard(name)
            radius *= _RADIUS_GROWTH
        return found


def _neighbours(
    boxes: Mapping[str, Box], names: Collection[str], radius: float
) -> dict[str, set[str]]:
    """Pièces dont la boîte, élargie de ``radius``, recouvre celle de chacune de ``names``."""
    found: dict[str, set[str]] = {}
    for first, second in candidate_pairs(boxes, radius, names):
        if first in names:
            found.setdefault(first, set()).add(second)
        if second in names:
            found.setdefault(second, set()).add(first)
    return found


def _declarations(
    links: Collection[DeclaredLink], parts: Mapping[str, CheckedPart]
) -> dict[PairKey, DeclaredLink]:
    """Une déclaration par paire de pièces vérifiées : elle tient si l'un des assemblages tient."""
    found: dict[PairKey, DeclaredLink] = {}
    for link in links:
        if link.first == link.second or link.first not in parts or link.second not in parts:
            continue
        key = pair_key(link.first, link.second)
        before = found.get(key)
        found[key] = DeclaredLink(
            key[0], key[1], link.holds or (before is not None and before.holds)
        )
    return found
