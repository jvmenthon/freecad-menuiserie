# SPDX-License-Identifier: LGPL-2.1-or-later
"""Description d'une découpe : familles, paramètres de l'encoche, de la rainure et du coin
(spécification § 4.2).

Module privé. Comme :class:`~._drilling.Drilling`, une :class:`Cutout` est une valeur immuable
validée à la construction ; chaque famille lit les champs qui la concernent (la forme pour une
lumière ou une découpe de bord, ``notch`` pour une encoche…), les autres sont ignorés. Les
valeurs des énumérations sont persistées : jamais renommées.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from freecad.menuiserie.core.machining._anchor import Anchored
from freecad.menuiserie.core.machining._errors import DEPTH_NEGATIVE, MachiningError, require_finite
from freecad.menuiserie.core.machining._faces import Face
from freecad.menuiserie.core.machining._series import Series, SeriesDirection
from freecad.menuiserie.core.machining._shapes import ShapeKind, ShapeParams

__all__ = [
    "Corner",
    "CornerKind",
    "CornerParams",
    "Cutout",
    "CutoutFamily",
    "GrooveParams",
    "NotchParams",
    "NotchSide",
]


class CutoutFamily(str, Enum):
    """Famille de découpe ; les valeurs sont persistées : en ajouter à la fin seulement."""

    OPENING = "opening"  # lumière : une forme, en poche ou traversante
    NOTCH = "notch"  # encoche au bord ou au coin
    EDGE_CUT = "edge_cut"  # découpe de bord : une forme qui mord sur un bord
    GROOVE = "groove"  # rainure arrêtée
    CORNER = "corner"  # pan coupé ou arrondi des coins


def _end(value: str, axis: str) -> bool | None:
    """``True`` si ``value`` désigne la fin de l'axe (``u+``), ``False`` son début (``u-``),
    ``None`` s'il ne parle pas de cet axe."""
    if f"{axis}+" in value:
        return True
    return False if f"{axis}-" in value else None


class Corner(str, Enum):
    """Coin de la face : début (``-``) ou fin (``+``) de u, puis de v."""

    START_START = "u-v-"
    END_START = "u+v-"
    START_END = "u-v+"
    END_END = "u+v+"

    @property
    def at_u_end(self) -> bool:
        """Vrai si le coin est à la fin de u."""
        return bool(_end(self.value, "u"))

    @property
    def at_v_end(self) -> bool:
        """Vrai si le coin est à la fin de v."""
        return bool(_end(self.value, "v"))


class NotchSide(str, Enum):
    """Où s'ouvre une encoche : un coin (ouverte sur deux bords) ou le milieu d'un bord (ouverte
    sur un bord, ``u-`` : le bord au début de u…)."""

    START_START = "u-v-"
    END_START = "u+v-"
    START_END = "u-v+"
    END_END = "u+v+"
    U_START = "u-"
    U_END = "u+"
    V_START = "v-"
    V_END = "v+"

    @property
    def u_end(self) -> bool | None:
        """Fin (``True``) ou début (``False``) de u ; ``None`` si l'encoche est sur un bord de v."""
        return _end(self.value, "u")

    @property
    def v_end(self) -> bool | None:
        """Fin (``True``) ou début (``False``) de v ; ``None`` si l'encoche est sur un bord de u."""
        return _end(self.value, "v")

    @property
    def free_axis(self) -> int | None:
        """Axe (0 : u, 1 : v) le long duquel l'encoche se place sur son bord, ``None`` pour un
        coin."""
        if self.u_end is None:
            return 0
        return 1 if self.v_end is None else None


class CornerKind(str, Enum):
    """Façon de traiter un coin ; les valeurs sont persistées : jamais renommées."""

    CHAMFER = "chamfer"  # pan coupé, deux distances
    ROUND = "round"  # arrondi, un rayon


@dataclass(frozen=True)
class NotchParams:
    """Encoche : ``length`` sur u et ``width`` sur v, ``inner_radius`` des angles intérieurs (la
    fraise ; 0 : à la scie). ``side`` : coin ou bord ; sur un bord, la position le long du bord
    est la cote ancrée de la découpe sur cet axe."""

    length: float = 50.0
    width: float = 50.0
    inner_radius: float = 0.0
    side: NotchSide = NotchSide.START_START

    def __post_init__(self) -> None:
        require_finite(self.length, self.width, self.inner_radius)


@dataclass(frozen=True)
class GrooveParams:
    """Rainure arrêtée le long de ``along`` : ``width``, distances de ses bouts aux bords de la
    pièce (0 : filante, le bout est ouvert) et bouts ronds (demi-cercle) ou droits ; sans effet
    sur un bout ouvert. Sa profondeur est celle de la découpe."""

    width: float = 8.0
    start_distance: float = 0.0
    end_distance: float = 0.0
    round_ends: bool = False
    along: SeriesDirection = SeriesDirection.U

    def __post_init__(self) -> None:
        require_finite(self.width, self.start_distance, self.end_distance)


@dataclass(frozen=True)
class CornerParams:
    """Coins : ``kind``, ``radius`` d'un arrondi, distances ``distance_u`` et ``distance_v`` d'un
    pan coupé (le long de u et de v depuis le coin), et les ``corners`` traités."""

    kind: CornerKind = CornerKind.ROUND
    radius: float = 20.0
    distance_u: float = 20.0
    distance_v: float = 20.0
    corners: tuple[Corner, ...] = tuple(Corner)

    def __post_init__(self) -> None:
        require_finite(self.radius, self.distance_u, self.distance_v)


@dataclass(frozen=True)
class Cutout:
    """Une découpe (série comprise) : famille, face, cotes ancrées du premier élément sur u et v,
    ``depth`` (0 : débouchante ; sans effet sur un coin, toujours traversant), forme et cotes
    de la forme (lumière, découpe de bord), paramètres de l'encoche, de la rainure et du coin, et
    série. Valeurs par défaut : lumière rectangulaire de 100 x 50 débouchante, centrée sur la
    face ``Z+``."""

    family: CutoutFamily = CutoutFamily.OPENING
    face: Face = Face.Z_POS
    u: Anchored = field(default_factory=Anchored)
    v: Anchored = field(default_factory=Anchored)
    depth: float = 0.0
    shape: ShapeKind = ShapeKind.RECTANGLE
    params: ShapeParams = field(default_factory=ShapeParams)
    notch: NotchParams = field(default_factory=NotchParams)
    groove: GrooveParams = field(default_factory=GrooveParams)
    corner: CornerParams = field(default_factory=CornerParams)
    series: Series = field(default_factory=Series)

    def __post_init__(self) -> None:
        require_finite(self.depth)
        if self.depth < 0:
            raise MachiningError(DEPTH_NEGATIVE, {})
