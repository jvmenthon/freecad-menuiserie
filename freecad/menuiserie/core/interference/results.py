# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résultat gardé par document : le tableau de la vérification montre celui du document actif
(ADR 0082 : un panneau, un rapport par document), un document fermé perd le sien."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

from freecad.menuiserie.core.interference.inputs import CheckedPart, InterferenceCache
from freecad.menuiserie.core.interference.report import InterferenceReport

__all__ = ["CheckResult", "ResultStore"]


@dataclass(frozen=True)
class CheckResult:
    """Rapport d'un document, avec ce qu'il faut pour le mettre en évidence et le refaire.

    ``parts`` : pièces vérifiées (libellés, formes globales) ; ``scope`` : noms des objets
    vérifiés (``None`` : tout le document), gardés pour « Revérifier » ; ``tolerance_mm`` :
    tolérance de contact du calcul.
    """

    report: InterferenceReport
    parts: Mapping[str, CheckedPart]
    scope: tuple[str, ...] | None
    tolerance_mm: float

    @property
    def labels(self) -> dict[str, str]:
        """Nom affiché de chaque pièce vérifiée, par identifiant."""
        return {name: part.label for name, part in self.parts.items()}


@dataclass
class ResultStore:
    """Un résultat, un cache de mesures et une marque « périmé » par document (nom)."""

    _results: dict[str, CheckResult] = field(default_factory=dict)
    _caches: dict[str, InterferenceCache] = field(default_factory=dict)
    _stale: set[str] = field(default_factory=set)

    def put(self, doc_name: str, result: CheckResult) -> None:
        """Garde le résultat de ``doc_name`` (il n'est plus périmé)."""
        self._results[doc_name] = result
        self._stale.discard(doc_name)

    def get(self, doc_name: str) -> CheckResult | None:
        """Résultat de ``doc_name``, ``None`` s'il n'a pas été vérifié."""
        return self._results.get(doc_name)

    def cache(self, doc_name: str) -> InterferenceCache:
        """Cache des mesures de ``doc_name`` (créé à la demande), réutilisé d'une vérification à
        l'autre."""
        return self._caches.setdefault(doc_name, InterferenceCache())

    def mark_stale(self, doc_name: str) -> bool:
        """Note que ``doc_name`` a changé depuis sa vérification ; faux s'il n'a pas de résultat."""
        if doc_name not in self._results:
            return False
        self._stale.add(doc_name)
        return True

    def is_stale(self, doc_name: str) -> bool:
        """Vrai si ``doc_name`` a un résultat qui date d'avant son dernier recalcul."""
        return doc_name in self._stale

    def drop(self, doc_name: str) -> None:
        """Oublie tout de ``doc_name`` (document fermé)."""
        self._results.pop(doc_name, None)
        self._caches.pop(doc_name, None)
        self._stale.discard(doc_name)

    def names(self) -> Collection[str]:
        """Documents qui ont un résultat."""
        return tuple(self._results)
