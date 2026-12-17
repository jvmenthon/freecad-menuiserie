# SPDX-License-Identifier: LGPL-2.1-or-later
"""Moteur de la vérification : mesure des paires par paquets, puis rapport (ADR 0085).

Les formes sont des objets opaques que seul un :class:`ShapeOracle` sait mesurer (OCC dans
``features/interference_occ``, un faux dans les tests). Le calcul est un générateur que
:meth:`InterferenceCheck.step` fait avancer pendant un budget de temps : le tableau Qt appelle
``step`` depuis sa boucle d'événements (progression, bouton « Annuler »), sans fil d'exécution.
La lecture des pièces peut en faire partie : un lecteur (:data:`InputReader`) est un générateur
que le même calcul consomme avant la première mesure.
"""

from __future__ import annotations

import time
from collections.abc import Collection, Generator, Mapping
from dataclasses import dataclass, replace
from typing import Final

from freecad.menuiserie.core.geometry import Box
from freecad.menuiserie.core.interference.candidates import candidate_pairs
from freecad.menuiserie.core.interference.classify import Relation, classify_pair, relation_of
from freecad.menuiserie.core.interference.inputs import (
    CheckedPart,
    CheckInputs,
    DeclaredLink,
    InputReader,
    InterferenceCache,
    ShapeOracle,
)
from freecad.menuiserie.core.interference.measurer import Measurer
from freecad.menuiserie.core.interference.model import (
    InterferenceInput,
    NearestPart,
    PairFinding,
    PairKey,
    PairMeasures,
    pair_key,
)
from freecad.menuiserie.core.interference.report import InterferenceReport, build_report
from freecad.menuiserie.core.interference.settings import InterferenceSettings

__all__ = ["DEFAULT_BUDGET_S", "InterferenceCheck", "Progress"]

DEFAULT_BUDGET_S: Final = 0.05  # durée d'un paquet : l'interface reste réactive
_RADIUS_GROWTH: Final = 4.0  # le rayon de recherche de la pièce la plus proche croît par ce facteur
_MAX_SEARCH_ROUNDS: Final = 64


@dataclass(frozen=True)
class Progress:
    """Avancement : ``done`` mesures faites sur ``total`` connues à cet instant (le total
    s'allonge quand la recherche des pièces les plus proches commence)."""

    done: int
    total: int
    finished: bool

    @property
    def fraction(self) -> float:
        """Avancement entre 0 et 1 : 0 tant que le total est inconnu (lecture, avant le premier
        paquet), 1 seulement quand le rapport est prêt."""
        if self.finished:
            return 1.0
        return 0.0 if self.total == 0 else min(1.0, self.done / self.total)


def _ready(inputs: CheckInputs) -> InputReader:
    """Lecteur d'entrées déjà lues : aucune étape."""
    yield from ()
    return inputs


class InterferenceCheck:
    """Une vérification en cours, calculée par paquets.

    ::

        check = InterferenceCheck(inputs, oracle)  # ``inputs`` : CheckInputs ou InputReader
        while not check.step(0.05):   # un paquet de 50 ms au plus
            afficher(check.progress)  # barre de progression ; « Annuler » : check.cancel()
        rapport = check.report()

    Les entrées sont soit déjà lues (:class:`CheckInputs`), soit un lecteur par étapes
    (:data:`InputReader`) que le calcul consomme d'abord, paquet après paquet : la lecture du
    document est interruptible et montre sa progression comme les mesures. Le calcul ne touche
    plus le document une fois la lecture finie.
    """

    def __init__(
        self,
        inputs: CheckInputs | InputReader,
        oracle: ShapeOracle,
        settings: InterferenceSettings | None = None,
        cache: InterferenceCache | None = None,
    ) -> None:
        self.settings = settings if settings is not None else InterferenceSettings()
        self.cache = cache if cache is not None else InterferenceCache()
        self._reading = _ready(inputs) if isinstance(inputs, CheckInputs) else inputs
        self._inputs = CheckInputs(())
        self._parts: dict[str, CheckedPart] = {}
        self._measurer = Measurer(oracle, self.settings, self.cache)
        self._declared: dict[PairKey, DeclaredLink] = {}
        self._done = 0
        self._total = 0
        self._report: InterferenceReport | None = None
        self._work = self._compute_all()

    @property
    def parts(self) -> Mapping[str, CheckedPart]:
        """Pièces vérifiées, par identifiant (libellés, boîtes) ; vide tant que la lecture n'est
        pas finie."""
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
        """Calcule pendant ``budget_s`` secondes au plus (une étape au moins) ; vrai quand le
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

    def cancel(self) -> None:
        """Abandonne le calcul (lecture comprise) : plus aucune étape ne sera faite et le rapport
        ne viendra pas. Sans effet sur un calcul fini."""
        self._work.close()
        self._reading.close()

    def report(self) -> InterferenceReport:
        """Rapport ; ``RuntimeError`` si le calcul n'est pas terminé."""
        if self._report is None:
            raise RuntimeError("La vérification n'est pas terminée.")
        return self._report

    def _in_scope(self, *names: str) -> bool:
        scope = self._inputs.scope
        return scope is None or any(name in scope for name in names)

    def _compute_all(self) -> Generator[None, None, None]:
        """Le calcul : lecture, mesure des paires, pièces les plus proches, puis rapport."""
        self._inputs = yield from self._reading
        self._parts = {part.name: part for part in self._inputs.parts}
        self._declared = _declarations(self._inputs.links, self._parts)
        findings, touching = yield from self._measure_pairs()
        data = yield from self._build_input(findings, touching)
        self._report = build_report(data, self.settings, self._inputs.scope)
        self.cache.forget_missing(self._parts)

    def _measure_pairs(self) -> Generator[None, None, tuple[list[PairFinding], list[PairKey]]]:
        """Mesure chaque paire candidate (une étape par paire) : lignes classées de la portée, et
        paires qui se touchent ou se chevauchent (déclarées ou non)."""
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
        return findings, touching

    def _build_input(
        self, findings: list[PairFinding], touching: list[PairKey]
    ) -> Generator[None, None, InterferenceInput]:
        """Données du rapport : liaisons qui tiennent ou défaites, et pièce la plus proche de
        chaque pièce isolée (une étape par distance)."""
        boxes = {name: part.box for name, part in self._parts.items()}
        held = sorted(key for key, declared in self._declared.items() if declared.holds)
        undone = sorted(key for key, declared in self._declared.items() if not declared.holds)
        linked = {name for key in (*touching, *held) for name in key}
        isolated = [name for name in self._parts if name not in linked and self._in_scope(name)]
        nearest: dict[str, NearestPart] = {}
        if len(self._parts) >= 2:
            nearest = yield from self._nearest(isolated)
        return InterferenceInput(
            boxes=boxes,
            findings=findings,
            touching=touching,
            links=held,
            depths=self._inputs.depths,
            nearest=nearest,
            origins={n: p.origin for n, p in self._parts.items() if p.origin and p.origin != n},
            undone=undone,
        )

    def _finding(self, key: PairKey, geometry: PairMeasures) -> PairFinding | None:
        if not self._in_scope(*key):
            return None
        declared = self._declared.get(key)
        measures = geometry
        if declared is not None:
            measures = replace(geometry, joined=True, undone=not declared.holds)
        return classify_pair(key[0], key[1], measures, self.settings)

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
