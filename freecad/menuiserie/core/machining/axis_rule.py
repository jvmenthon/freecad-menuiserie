# SPDX-License-Identifier: LGPL-2.1-or-later
"""Jamais surcontraint : au moins une cote reste modifiable sur chaque axe de la face (règle de jv
du 2026-12-18, « une pièce ne peut pas être trop contrainte, donc au moins une cote doit rester
modifiable en cas de modification de la taille de la pièce », issue #317, ADR 0088).

Module public du paquet, pur. Sur chaque axe (u, puis v) la forme a trois cotes : celle du côté du
début (bord ou centre), celle du côté de la fin et sa taille (:class:`Slot`). Depuis le bord, **au
plus deux des trois sont fixées** ; la troisième est **calculée** (grise, sans cadenas) et c'est
elle qui suit quand la pièce change de taille. Quand le début **et** la fin sont fixés, la taille
est calculée par une expression native (``Part.Length - UOffset - 50 mm``, voir
:class:`~freecad.menuiserie.core.machining.relative.SizeExpression`) : la fin fixée est alors
gardée dans ``UOpposite`` / ``VOpposite`` (:data:`OPPOSITE_PROPERTIES`) de ``FixedDimensions`` et
``UOffset`` mesure le début (``ShapeAnchor`` au bord du début, référence « du début »).

Au plus **un** des deux côtés est fixé quand ils mesurent le même point : cotes depuis le centre
(début + fin = longueur de la face), perçage et forme ronde (pas de taille que l'on puisse
déduire) ; la taille y est indépendante. Le contour (points) est hors règle : chaque point a un u
et un v, rien n'y est calculé.

La règle ne dépend que des noms de ``FixedDimensions`` (et des cotes que le document fixe : une
expression, une référence), de la boîte de la forme et du mode de cotation.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._errors import COMPUTED_AXIS, COMPUTED_POSITION
from freecad.menuiserie.core.machining._shape_anchor import side_anchor
from freecad.menuiserie.core.machining._shape_box import AXIS_PREFIX, ShapeBox

__all__ = [
    "COMPUTABLE_SIZES",
    "OPPOSITE_PROPERTIES",
    "AxisRule",
    "Slot",
    "Status",
    "axis_rule",
    "computed_sizes",
    "fixed_slots",
    "opposite_name",
    "position_side",
]

Values = dict[str, Any]
OPPOSITE_PROPERTIES: Final = ("UOpposite", "VOpposite")  # fin fixée, avec le début (UOffset)
COMPUTABLE_SIZES: Final = ("ShapeLength", "ShapeWidth")  # tailles que la règle sait calculer
_COUNTED_SIZES: Final = (*COMPUTABLE_SIZES, "ShapeDiameter")


class Slot(Enum):
    """Les trois cotes d'un axe : côté du début, côté de la fin, taille de la forme."""

    START = "start"
    END = "end"
    SIZE = "size"

    @property
    def other(self) -> Slot:
        """Le côté d'en face (début ↔ fin) ; la taille n'en a pas."""
        return {Slot.START: Slot.END, Slot.END: Slot.START}.get(self, self)


class Status(Enum):
    """État d'une cote : fixée (cadenas fermé), libre (cadenas ouvert : on peut la fixer) ou
    calculée (grise, sans cadenas : on ne la fixe ni ne la saisit)."""

    FIXED = "fixed"
    FREE = "free"
    COMPUTED = "computed"


def opposite_name(axis: int) -> str:
    """Nom, dans ``FixedDimensions``, de la fin fixée avec le début sur ``axis`` (0 : u, 1 : v)."""
    return OPPOSITE_PROPERTIES[axis]


def position_side(values: Values, axis: int) -> Slot:
    """Côté que mesure ``UOffset`` / ``VOffset`` : la fin si la référence est « de la fin », le
    début sinon (« du début », et « du milieu » qui se lit depuis le début)."""
    reference = values.get(f"{AXIS_PREFIX[axis]}Reference")
    return Slot.END if reference == Anchor.END.value else Slot.START


def fixed_slots(
    names: Collection[str], axis: int, side: Slot, size_name: str | None
) -> frozenset[Slot]:
    """Cotes de ``axis`` fixées d'après ``names`` : la position fixe le côté ``side`` ;
    ``UOpposite`` (avec la position) fixe l'autre ; la taille ``size_name`` est fixée sauf si les
    deux côtés le sont (elle est alors calculée, même si une expression la pilote)."""
    found: set[Slot] = set()
    if f"{AXIS_PREFIX[axis]}Offset" in names:
        found.add(side)
        if opposite_name(axis) in names:
            found.add(side.other)
    if size_name is not None and size_name in names and len(found) < 2:
        found.add(Slot.SIZE)
    return frozenset(found)


def computed_sizes(values: Values, names: Collection[str]) -> dict[str, str]:
    """Tailles calculées par la règle d'après ``names`` : nom de la taille → nom de la fin fixée
    (``ShapeLength`` → ``UOpposite``), pour chaque axe dont le début et la fin sont fixés."""
    found: dict[str, str] = {}
    sizes = {"ShapeLength": 0, "ShapeWidth": 1}
    for size, axis in sizes.items():
        both = f"{AXIS_PREFIX[axis]}Offset" in names and opposite_name(axis) in names
        if both and size in values:
            found[size] = opposite_name(axis)
    return found


@dataclass(frozen=True)
class AxisRule:
    """Règle d'un axe : cotes fixées, si l'axe a une taille (``sized``) et si ses deux côtés
    mesurent le même point (``mutual`` : au plus un des deux est fixé)."""

    fixed: frozenset[Slot]
    sized: bool
    mutual: bool

    def status(self, slot: Slot) -> Status | None:
        """État de la cote ``slot`` ; ``None`` pour la taille d'un axe qui n'en a pas."""
        if slot in self.fixed:
            return Status.FIXED
        if slot is Slot.SIZE:
            if not self.sized:
                return None
            both = {Slot.START, Slot.END} <= self.fixed
            return Status.COMPUTED if both else Status.FREE
        if self.mutual:
            sides = {Slot.START, Slot.END} & self.fixed
            return Status.COMPUTED if sides else Status.FREE
        return Status.COMPUTED if len(self.fixed) >= 2 else Status.FREE

    def refusal(self, slot: Slot) -> str | None:
        """Gabarit (à traduire) du message qui refuse de fixer ou de saisir la cote ``slot``,
        ``None`` si elle le permet (fixée ou libre)."""
        if self.status(slot) is not Status.COMPUTED:
            return None
        return COMPUTED_POSITION if self.mutual and slot is not Slot.SIZE else COMPUTED_AXIS


def axis_rule(
    values: Values, box: ShapeBox, names: Collection[str], axis: int, from_center: bool
) -> AxisRule:
    """Règle de ``axis`` pour la forme ``box`` décrite par ``values`` : ``names`` sont les cotes
    fixées (``FixedDimensions`` et cotes que le document fixe), ``from_center`` le mode de cotation.
    Les deux côtés mesurent le même point depuis le centre, pour un perçage, un rond, une forme
    tournée, une série répartie ou une forme sans point de pose au bord (``side_anchor``)."""
    size = box.sizes[axis] if box.sizes else None
    sized = size in _COUNTED_SIZES
    computable = (
        size in COMPUTABLE_SIZES
        and not box.turned
        and not box.spread(axis)
        and side_anchor(values, axis, False, False) is not None
    )
    slots = fixed_slots(names, axis, position_side(values, axis), size if sized else None)
    return AxisRule(slots, sized, from_center or not computable)
