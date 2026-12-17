# SPDX-License-Identifier: LGPL-2.1-or-later
"""Mesure d'une paire de pièces par la vérification : chemin rapide des planches brutes, sinon
l'oracle, avec le cache par paire (ADR 0085)."""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import replace

from freecad.menuiserie.core.interference.blocks import block_distance, block_measures
from freecad.menuiserie.core.interference.classify import Relation, relation_of
from freecad.menuiserie.core.interference.inputs import (
    CheckedPart,
    InterferenceCache,
    ShapeOracle,
)
from freecad.menuiserie.core.interference.model import PairMeasures, pair_key
from freecad.menuiserie.core.interference.settings import InterferenceSettings
from freecad.menuiserie.core.tolerances import CONTACT_TOLERANCE_MM

__all__ = ["Measurer"]


class Measurer:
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
