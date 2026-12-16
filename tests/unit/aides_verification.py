# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des tests du moteur de vérification : pièces, faux ``ShapeOracle`` et données."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from freecad.menuiserie.core.geometry import Box, Matrix3, PlacedBlock, RigidTransform, Vec3
from freecad.menuiserie.core.interference import InterferenceReport, InterferenceSettings
from freecad.menuiserie.core.interference.engine import (
    CheckedPart,
    CheckInputs,
    CommonVolume,
    DeclaredLink,
    InterferenceCache,
    InterferenceCheck,
)
from freecad.menuiserie.core.part_model import Dimensions

SIZE = (100.0, 50.0, 20.0)  # planche L x l x e


def _turn(degrees: float) -> Matrix3:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))


def plank(
    name: str,
    x: float,
    y: float = 0.0,
    z: float = 0.0,
    **options: Any,
) -> CheckedPart:
    """Planche dont l'origine locale est en (x, y, z). Options : ``size`` (L, l, e), ``degrees``
    (rotation autour de Z), ``raw`` faux (pièce usinée : pas de chemin rapide, mesurée par
    l'oracle), ``origin`` et ``signature``."""
    size: tuple[float, float, float] = options.get("size", SIZE)
    degrees: float = options.get("degrees", 0.0)
    raw: bool = options.get("raw", True)
    origin: str = options.get("origin", "")
    signature = options.get("signature")
    transform = RigidTransform(_turn(degrees), Vec3(x, y, z))
    block = PlacedBlock(Dimensions(*size), transform)
    corners = [transform.apply(corner) for corner in block.local_box().corners()]
    box = Box.from_ranges(
        [
            (min(c.component(i) for c in corners), max(c.component(i) for c in corners))
            for i in range(3)
        ]
    )
    return CheckedPart(
        name=name,
        label=name.upper(),
        box=box,
        signature=signature if signature is not None else (name, x, y, z, degrees),
        origin=origin,
        shape=name,
        block=block if raw else None,
    )


@dataclass
class FakeOracle:
    """Calculs sur les boîtes englobantes (valables pour des pièces alignées sur les axes) ;
    compte les appels."""

    calls: dict[str, int] = field(default_factory=lambda: {"distance": 0, "common": 0, "area": 0})

    @staticmethod
    def _overlaps(first: CheckedPart, second: CheckedPart) -> list[float]:
        return [
            min(first.box.hi(i), second.box.hi(i)) - max(first.box.lo(i), second.box.lo(i))
            for i in range(3)
        ]

    def distance(self, first: CheckedPart, second: CheckedPart) -> float:
        self.calls["distance"] += 1
        gaps = [max(0.0, -o) for o in self._overlaps(first, second)]
        return math.sqrt(sum(g * g for g in gaps))

    def common(self, first: CheckedPart, second: CheckedPart) -> CommonVolume:
        self.calls["common"] += 1
        sizes = [max(0.0, o) for o in self._overlaps(first, second)]
        volume = math.prod(sizes)
        return CommonVolume(volume, (sizes[0], sizes[1], sizes[2]) if volume else (0.0, 0.0, 0.0))

    def contact_area(self, first: CheckedPart, second: CheckedPart, tolerance_mm: float) -> float:
        self.calls["area"] += 1
        overlaps = self._overlaps(first, second)
        flat = [i for i, o in enumerate(overlaps) if abs(o) <= tolerance_mm]
        if len(flat) != 1:
            return 0.0
        return math.prod(max(0.0, o) for i, o in enumerate(overlaps) if i != flat[0])


def check_of(
    parts: list[CheckedPart],
    *,
    links: tuple[DeclaredLink, ...] = (),
    scope: frozenset[str] | None = None,
    oracle: FakeOracle | None = None,
    cache: InterferenceCache | None = None,
    settings: InterferenceSettings | None = None,
) -> InterferenceCheck:
    """Vérification des ``parts`` avec un faux oracle."""
    inputs = CheckInputs(tuple(parts), links, scope=scope)
    return InterferenceCheck(inputs, oracle or FakeOracle(), settings, cache)


def report_of(parts: list[CheckedPart], **options: object) -> InterferenceReport:
    """Rapport synchrone des ``parts``."""
    return check_of(parts, **options).run()  # type: ignore[arg-type]
