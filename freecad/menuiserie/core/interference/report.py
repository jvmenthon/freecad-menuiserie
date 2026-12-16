# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modèle du rapport : lignes ordonnées, résumé par nature, « aucun problème »."""

from __future__ import annotations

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
    def is_clean(self) -> bool:
        """``True`` : « Aucun problème trouvé »."""
        return not self.lines

    def lines_of(self, nature: Nature) -> tuple[ReportLine, ...]:
        """Lignes d'une nature."""
        return tuple(line for line in self.lines if line.nature is nature)

    def count(self, nature: Nature) -> int:
        """Nombre de problèmes de cette nature : une paire répétée compte pour chaque copie ;
        un contact rattaché à une ligne « non tenue » n'est pas compté à part."""
        return sum(
            1 + (line.copies if isinstance(line, PairFinding) else 0)
            for line in self.lines_of(nature)
        )

    @property
    def summary(self) -> tuple[tuple[Nature, int], ...]:
        """(nature, nombre) des natures présentes, dans l'ordre d'affichage."""
        counts = ((nature, self.count(nature)) for nature in Nature)
        return tuple((nature, number) for nature, number in counts if number)


def build_report(data: InterferenceInput, settings: InterferenceSettings) -> InterferenceReport:
    """Rapport complet : graphe des liaisons, rattachement des contacts, regroupement des copies,
    puis ordre déterministe (nature, puis pièces)."""
    result = analyze_holding(data, settings)
    pairs = group_copies(result.remaining, data.origins)
    order = list(Nature)
    groups = sorted(result.groups, key=lambda g: (order.index(g.nature), g.parts))
    lines: list[ReportLine] = [*pairs, *groups]
    lines.sort(key=lambda line: order.index(line.nature))
    return InterferenceReport(tuple(lines))
