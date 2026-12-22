# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des tests de ``core/interference`` : boîtes, mesures et données du rapport."""

from __future__ import annotations

from freecad.menuiserie.core.geometry import Box
from freecad.menuiserie.core.interference import (
    InterferenceInput,
    InterferenceSettings,
    Nature,
    NearestPart,
    PairFinding,
    PairKey,
    PairMeasures,
    classify_pair,
    pair_key,
)

SETTINGS = InterferenceSettings()


def box(x: tuple[float, float], y: tuple[float, float], z: tuple[float, float]) -> Box:
    """Boîte définie par ses intervalles sur X, Y et Z."""
    return Box.from_ranges([x, y, z])


def cube(x: float, y: float = 0.0, z: float = 0.0, size: float = 10.0) -> Box:
    """Cube d'arête ``size`` dont le coin minimal est (x, y, z)."""
    return box((x, x + size), (y, y + size), (z, z + size))


def contact_measures(*, joined: bool = False, area: float = 500.0) -> PairMeasures:
    """Mesures d'un contact par une face."""
    return PairMeasures(contact_area_mm2=area, joined=joined)


def collision_measures(
    *, joined: bool = False, undone: bool = False, volume: float = 1000.0
) -> PairMeasures:
    """Mesures d'une collision (volume commun de 10 x 10 x 10 par défaut)."""
    return PairMeasures(
        common_volume_mm3=volume,
        common_dimensions_mm=(10.0, 10.0, volume / 100.0),
        joined=joined,
        undone=undone,
    )


def finding(a: str, b: str, measures: PairMeasures) -> PairFinding:
    """Ligne classée avec les réglages par défaut (la paire doit être signalée)."""
    result = classify_pair(a, b, measures, SETTINGS)
    assert result is not None
    return result


def contact_finding(a: str, b: str) -> PairFinding:
    """Contact sans assemblage entre ``a`` et ``b``."""
    return finding(a, b, contact_measures())


def keys(*pairs: tuple[str, str]) -> list[PairKey]:
    """Paires canoniques."""
    return [pair_key(a, b) for a, b in pairs]


def data(boxes: dict[str, Box], **options: object) -> InterferenceInput:
    """Données du rapport ; ``options`` : champs de :class:`InterferenceInput`."""
    return InterferenceInput(boxes, **options)  # type: ignore[arg-type]


def lines_of(report: object, nature: Nature) -> list[object]:
    """Lignes d'une nature (``report`` : :class:`InterferenceReport`)."""
    return list(report.lines_of(nature))  # type: ignore[attr-defined]


def nearest(part: str, distance: float) -> NearestPart:
    """Pièce la plus proche."""
    return NearestPart(part, distance)
