# SPDX-License-Identifier: LGPL-2.1-or-later
"""Familles de perçage : une stratégie par famille, dans un registre figé (spécification § 4.1).

Module privé. Ajouter une famille = une classe et une ligne dans :data:`HOLE_FAMILIES`, comme les
profils d'arête (``core/edges/_families.py``). Une stratégie décrit le perçage **dans son axe** :
une suite de tronçons (cylindres et cônes) mesurés en profondeur depuis la face, sans position ni
face ; :mod:`._drilling` les place. Les valeurs de :class:`HoleFamily` sont persistées : en
ajouter à la fin seulement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Final, Protocol

from freecad.menuiserie.core.machining._errors import (
    COUNTERBORE_DEPTH,
    COUNTERBORE_DIAMETER,
    COUNTERSINK_ANGLE,
    COUNTERSINK_DEPTH,
    COUNTERSINK_DIAMETER,
    DEPTH_NEGATIVE,
    DEPTH_TOO_LARGE,
    DIAMETER_TOO_LARGE,
    DIAMETER_TOO_SMALL,
    TIP_TOO_LONG,
    WIDENING_NEGATIVE,
    MachiningError,
    mm_text,
    require_finite,
)

__all__ = [
    "COUNTERBORE_DEPTH_MM",
    "DEFAULT_COUNTERSINK_DEG",
    "DEFAULT_DIAMETER_MM",
    "DRILL_POINT_DEG",
    "HOLE_FAMILIES",
    "MAX_COUNTERSINK_DEG",
    "MAX_DIAMETER_MM",
    "MIN_COUNTERSINK_DEG",
    "MIN_COUNTERSINK_GAP_MM",
    "MIN_DIAMETER_MM",
    "HoleFamily",
    "HoleParams",
    "HoleStrategy",
    "Segment",
    "hole_family",
    "tip_height",
]

MIN_DIAMETER_MM: Final = 1.0  # spécification § 10
MAX_DIAMETER_MM: Final = 200.0  # diamètre du trou, du lamage et de la fraisure (spéc. § 10)
DEFAULT_DIAMETER_MM: Final = 8.0
DRILL_POINT_DEG: Final = 118.0  # angle de pointe d'un foret
COUNTERBORE_DEPTH_MM: Final = 3.0  # profondeur du lamage par défaut
DEFAULT_COUNTERSINK_DEG: Final = 90.0
MIN_COUNTERSINK_DEG: Final = 10.0
MAX_COUNTERSINK_DEG: Final = 170.0
MIN_COUNTERSINK_GAP_MM: Final = 0.1  # écart minimal fraisure - trou (sinon cône dégénéré)
_GAP_TOLERANCE_MM: Final = 1e-9
_WIDENING: Final = 2.0  # lamage et fraisure par défaut : 2 x le diamètre du trou


class HoleFamily(str, Enum):
    """Famille de perçage ; les valeurs sont persistées : jamais renommées."""

    HOLE = "hole"  # trou
    COUNTERBORE = "counterbore"  # trou lamé
    COUNTERSINK = "countersink"  # trou fraisé


def _require_diameter_allowed(diameter: float) -> None:
    """``MachiningError`` si ``diameter`` dépasse :data:`MAX_DIAMETER_MM`."""
    if diameter > MAX_DIAMETER_MM:
        raise MachiningError(
            DIAMETER_TOO_LARGE,
            {"diameter": mm_text(diameter, MAX_DIAMETER_MM), "maximum": mm_text(MAX_DIAMETER_MM)},
        )


@dataclass(frozen=True)
class HoleParams:
    """Paramètres d'un perçage ; chaque famille lit ceux qui la concernent.

    ``depth`` : profondeur du trou, 0 = **débouchant** (suit l'épaisseur traversée) ; ``pointed``
    : fond en pointe de foret (118°) au lieu d'un fond plat ; ``counterbore_diameter`` et
    ``counterbore_depth``, ``countersink_diameter`` : 0 = valeur par défaut (2 x le diamètre du
    trou, 3 mm de lamage). Les paramètres de lamage et de fraisure sont ignorés par la famille
    ``HOLE``. Convention persistée : 0 = valeur par défaut ou débouchant.
    """

    diameter: float = DEFAULT_DIAMETER_MM
    depth: float = 0.0
    pointed: bool = False
    counterbore_diameter: float = 0.0
    counterbore_depth: float = 0.0
    countersink_diameter: float = 0.0
    countersink_angle: float = DEFAULT_COUNTERSINK_DEG

    def __post_init__(self) -> None:
        require_finite(
            self.diameter,
            self.depth,
            self.counterbore_diameter,
            self.counterbore_depth,
            self.countersink_diameter,
            self.countersink_angle,
        )
        if self.diameter < MIN_DIAMETER_MM:
            raise MachiningError(DIAMETER_TOO_SMALL, {"minimum": mm_text(MIN_DIAMETER_MM)})
        if min(self.depth, self.counterbore_depth) < 0:
            raise MachiningError(DEPTH_NEGATIVE, {})
        if min(self.counterbore_diameter, self.countersink_diameter) < 0:
            raise MachiningError(WIDENING_NEGATIVE, {})
        for diameter in (self.diameter, self.counterbore_diameter, self.countersink_diameter):
            _require_diameter_allowed(diameter)

    @property
    def through(self) -> bool:
        """Vrai si le trou est débouchant."""
        return self.depth == 0.0


@dataclass(frozen=True)
class Segment:
    """Tronçon d'un perçage : de ``start`` mm sous la face sur ``length`` mm, le rayon passant de
    ``start_radius`` à ``end_radius`` (cylindre s'ils sont égaux, cône sinon)."""

    start: float
    length: float
    start_radius: float
    end_radius: float

    @property
    def end(self) -> float:
        """Profondeur de la fin du tronçon."""
        return self.start + self.length


class HoleStrategy(Protocol):
    """Calcul d'une famille : tronçons pour une épaisseur traversée donnée."""

    family: HoleFamily

    def footprint(self, params: HoleParams) -> float:
        """Plus grand diamètre du perçage dans le plan de la face."""
        ...

    def segments(self, params: HoleParams, through: float) -> tuple[Segment, ...]:
        """Tronçons, ``MachiningError`` si les paramètres ne tiennent pas dans ``through`` mm."""
        ...


def tip_height(diameter: float) -> float:
    """Hauteur de la pointe d'un foret (118°) de diamètre ``diameter``."""
    return diameter / 2 / math.tan(math.radians(DRILL_POINT_DEG / 2))


def _hole_segments(params: HoleParams, through: float) -> tuple[tuple[Segment, ...], float]:
    """Tronçons du trou seul (cylindre, puis pointe) et profondeur du fût."""
    radius = params.diameter / 2
    if params.through:
        return (Segment(0.0, through, radius, radius),), through
    depth = params.depth
    if depth > through:
        raise MachiningError(
            DEPTH_TOO_LARGE, {"depth": mm_text(depth, through), "through": mm_text(through)}
        )
    shaft = Segment(0.0, depth, radius, radius)
    if not params.pointed:
        return (shaft,), depth
    tip = tip_height(params.diameter)
    if depth + tip >= through:
        raise MachiningError(
            TIP_TOO_LONG,
            {"depth": mm_text(depth), "tip": mm_text(tip), "through": mm_text(through)},
        )
    return (shaft, Segment(depth, tip, radius, 0.0)), depth


class _Plain:
    family = HoleFamily.HOLE

    def footprint(self, params: HoleParams) -> float:
        return params.diameter

    def segments(self, params: HoleParams, through: float) -> tuple[Segment, ...]:
        return _hole_segments(params, through)[0]


class _Widened:
    """Base du lamage et de la fraisure : un élargissement du trou à l'entrée de la face."""

    family: HoleFamily
    _min_excess = 0.0  # écart minimal (mm) entre l'élargissement et le trou

    def _explicit(self, params: HoleParams) -> float:
        """Diamètre demandé (0 : valeur par défaut)."""
        raise NotImplementedError

    def _error(self, params: HoleParams) -> MachiningError:
        """Erreur d'un élargissement qui ne dépasse pas assez le trou."""
        raise NotImplementedError

    def _diameter(self, params: HoleParams) -> float:
        """Diamètre résolu, borné par :data:`MAX_DIAMETER_MM` (le défaut double le trou)."""
        diameter = self._explicit(params) or _WIDENING * params.diameter
        _require_diameter_allowed(diameter)
        return diameter

    def footprint(self, params: HoleParams) -> float:
        return max(params.diameter, self._diameter(params))

    def _checked_diameter(self, params: HoleParams) -> float:
        """Diamètre résolu, ``MachiningError`` s'il ne dépasse pas assez celui du trou."""
        diameter = self._diameter(params)
        excess = diameter - params.diameter
        if excess <= 0 or excess < self._min_excess - _GAP_TOLERANCE_MM:
            raise self._error(params)
        return diameter


class _Counterbore(_Widened):
    family = HoleFamily.COUNTERBORE

    def _explicit(self, params: HoleParams) -> float:
        return params.counterbore_diameter

    def _error(self, params: HoleParams) -> MachiningError:
        return MachiningError(COUNTERBORE_DIAMETER, {"diameter": mm_text(params.diameter)})

    def segments(self, params: HoleParams, through: float) -> tuple[Segment, ...]:
        hole, shaft = _hole_segments(params, through)
        diameter = self._checked_diameter(params)
        depth = params.counterbore_depth or COUNTERBORE_DEPTH_MM
        if depth >= shaft:
            raise MachiningError(COUNTERBORE_DEPTH, {"depth": mm_text(shaft)})
        return (*hole, Segment(0.0, depth, diameter / 2, diameter / 2))


class _Countersink(_Widened):
    family = HoleFamily.COUNTERSINK
    _min_excess = MIN_COUNTERSINK_GAP_MM

    def _explicit(self, params: HoleParams) -> float:
        return params.countersink_diameter

    def _error(self, params: HoleParams) -> MachiningError:
        return MachiningError(
            COUNTERSINK_DIAMETER,
            {"diameter": mm_text(params.diameter), "gap": mm_text(MIN_COUNTERSINK_GAP_MM)},
        )

    def segments(self, params: HoleParams, through: float) -> tuple[Segment, ...]:
        angle = params.countersink_angle
        if not MIN_COUNTERSINK_DEG <= angle <= MAX_COUNTERSINK_DEG:
            raise MachiningError(
                COUNTERSINK_ANGLE,
                {"minimum": mm_text(MIN_COUNTERSINK_DEG), "maximum": mm_text(MAX_COUNTERSINK_DEG)},
            )
        hole, shaft = _hole_segments(params, through)
        diameter = self._checked_diameter(params)
        depth = (diameter - params.diameter) / 2 / math.tan(math.radians(angle / 2))
        if depth >= shaft:
            raise MachiningError(
                COUNTERSINK_DEPTH, {"cone": mm_text(depth, shaft), "depth": mm_text(shaft)}
            )
        return (*hole, Segment(0.0, depth, diameter / 2, params.diameter / 2))


HOLE_FAMILIES: Final[MappingProxyType[HoleFamily, HoleStrategy]] = MappingProxyType(
    {strategy.family: strategy for strategy in (_Plain(), _Counterbore(), _Countersink())}
)


def hole_family(family: HoleFamily) -> HoleStrategy:
    """Stratégie de ``family``."""
    return HOLE_FAMILIES[family]
