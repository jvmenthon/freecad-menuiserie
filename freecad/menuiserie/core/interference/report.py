# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modèle du rapport : lignes ordonnées, résumé par nature, « aucun problème »."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from freecad.menuiserie.core.interference.copies import group_copies
from freecad.menuiserie.core.interference.holding import analyze_holding
from freecad.menuiserie.core.interference.model import (
    GroupFinding,
    InterferenceInput,
    Nature,
    PairFinding,
)
from freecad.menuiserie.core.interference.settings import InterferenceSettings

__all__ = ["InterferenceReport", "ReportLine", "build_report"]

ReportLine = PairFinding | GroupFinding


@dataclass(frozen=True)
class InterferenceReport:
    """Rapport immuable : collisions, puis contacts sans assemblage, puis pièces non tenues, puis
    pièces dans le vide."""

    lines: tuple[ReportLine, ...] = ()

    @property
    def clean(self) -> bool:
        """``True`` : « Aucun problème trouvé »."""
        return not self.lines

    def lines_of(self, nature: Nature) -> tuple[ReportLine, ...]:
        """Lignes d'une nature."""
        return tuple(line for line in self.lines if line.nature is nature)

    def count(self, nature: Nature) -> int:
        """Nombre de problèmes de cette nature : une paire ou un groupe répété compte pour chaque
        copie ; un contact rattaché à une ligne « non tenue » n'est pas compté à part."""
        return sum(1 + line.copies for line in self.lines_of(nature))

    @property
    def summary(self) -> tuple[tuple[Nature, int], ...]:
        """(nature, nombre) des natures présentes, dans l'ordre d'affichage."""
        counts = ((nature, self.count(nature)) for nature in Nature)
        return tuple((nature, number) for nature, number in counts if number)


def _in_scope(group: GroupFinding, scope: Collection[str] | None) -> bool:
    """Un groupe est gardé s'il a une pièce dans la portée ou un contact rattaché (déjà filtré)."""
    return scope is None or bool(group.contacts) or any(part in scope for part in group.parts)


def build_report(
    data: InterferenceInput,
    settings: InterferenceSettings,
    scope: Collection[str] | None = None,
) -> InterferenceReport:
    """Rapport complet : graphe des liaisons, rattachement des contacts, restriction à ``scope``
    (pièces vérifiées, ``None`` : toutes ; les paires de ``data.findings`` sont déjà filtrées),
    regroupement des copies de répétition (paires et groupes), puis ordre déterministe (nature,
    puis pièces).

    Les paires précèdent les groupes dans l'ordre des natures : une seule concaténation de deux
    listes déjà triées suffit."""
    result = analyze_holding(data, settings)
    pairs = group_copies(result.remaining, data.origins)
    groups = group_copies([g for g in result.groups if _in_scope(g, scope)], data.origins)
    return InterferenceReport((*pairs, *groups))
