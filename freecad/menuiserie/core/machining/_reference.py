# SPDX-License-Identifier: LGPL-2.1-or-later
"""Références d'un usinage à une autre pièce ou à un ensemble (spécification § 5 bis, lot U-b2).

Module privé, pur. La couche ``features`` lit la boîte et le ``Placement`` de la pièce référencée
(brute ou ensemble) et de la pièce usinée ; ce module en tire, dans le repère de la **face usinée**,
l'intervalle que la référence occupe sur u et sur v (:class:`Spans`), puis :

- une **position** : la cote ancrée (début, centre, fin + décalage) se mesure sur cet intervalle et
  non plus sur la face (:func:`anchored_on`) ;
- une **taille** : une cote de la forme vaut la taille de l'intervalle plus un jeu
  (:func:`referenced_values`).

Quatre emplacements peuvent porter une référence (:class:`Slot`) : la position sur u et sur v, la
longueur et la largeur de la forme. Le dernier intervalle lu de chacun est gardé sous forme de texte
(:func:`format_spans`, :func:`parse_spans`) : une référence perdue garde sa dernière valeur.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from itertools import product
from typing import Any, Final

from freecad.menuiserie.core.geometry import Box, RigidTransform, Vec3
from freecad.menuiserie.core.machining._anchor import Anchor, Anchored
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame

__all__ = [
    "AXIS_TOLERANCE",
    "MAX_BOUND_MM",
    "MAX_CACHE_CHARS",
    "REFERENCE_DEFAULTS",
    "SIZE_SLOTS",
    "PlacedBox",
    "Slot",
    "Span",
    "Spans",
    "anchored_on",
    "face_of_normal",
    "format_spans",
    "offset_text",
    "parse_spans",
    "referenced_values",
    "spans_on_face",
]

AXIS_TOLERANCE: Final = 0.99  # cosinus minimal d'une normale avec un axe local (≈ 8°)
MAX_CACHE_CHARS: Final = 64 * 1024  # taille maximale du texte de ``ReferenceCache`` (64 Ko)
MAX_BOUND_MM: Final = 1e6  # borne maximale, en valeur absolue, d'un intervalle gardé
_MINUS: Final = chr(0x2212)  # signe moins typographique
_FLAT_MM: Final = 1e-6  # étendue en deçà de laquelle une face référencée est vue de chant

# Jeux des tailles référencées (« + jeu »), propriétés de l'usinage ; 0 par défaut.
REFERENCE_DEFAULTS: Final = {"LengthGap": 0.0, "WidthGap": 0.0}


class Slot(str, Enum):
    """Cote qui peut se référer à une autre pièce ; les valeurs sont persistées : jamais
    renommées."""

    U = "U"  # position sur u
    V = "V"  # position sur v
    LENGTH = "Length"  # longueur de la forme : étendue de la référence sur u, plus un jeu
    WIDTH = "Width"  # largeur de la forme : étendue de la référence sur v, plus un jeu

    @property
    def link_property(self) -> str:
        """Propriété (lien et face) qui porte la référence."""
        return {"U": "PositionLinkU", "V": "PositionLinkV"}.get(self.value, f"{self.value}Link")

    @property
    def gap_property(self) -> str:
        """Propriété du jeu d'une taille ; vide pour une position."""
        return f"{self.value}Gap" if self.for_size else ""

    @property
    def axis(self) -> int:
        """Axe de la face usinée que la référence mesure : 0 (u) ou 1 (v)."""
        return 1 if self in (Slot.V, Slot.WIDTH) else 0

    @property
    def for_size(self) -> bool:
        """Vrai pour la longueur ou la largeur d'une forme, faux pour une position."""
        return self in (Slot.LENGTH, Slot.WIDTH)

    @property
    def size_property(self) -> str:
        """Propriété de la forme que règle une taille (``ShapeLength`` ou ``ShapeWidth``)."""
        return f"Shape{self.value}"


# Champ du panneau → emplacement de sa référence (longueur et largeur de la forme).
SIZE_SLOTS: Final = {slot.size_property: slot for slot in (Slot.LENGTH, Slot.WIDTH)}


@dataclass(frozen=True)
class Span:
    """Intervalle ``lo`` à ``hi`` (mm) sur un axe de la face usinée."""

    lo: float
    hi: float

    @property
    def size(self) -> float:
        """Étendue de l'intervalle."""
        return self.hi - self.lo

    @property
    def center(self) -> float:
        """Milieu de l'intervalle."""
        return (self.lo + self.hi) / 2


@dataclass(frozen=True)
class Spans:
    """Intervalle d'une référence sur u et sur v de la face usinée."""

    u: Span
    v: Span

    def along(self, axis: int) -> Span:
        """Intervalle sur u (0) ou sur v (1)."""
        return self.v if axis else self.u


@dataclass(frozen=True)
class PlacedBox:
    """Pièce ou ensemble vu par ``core`` : sa boîte dans son propre repère et la transformation
    qui la place dans le document (``Placement`` global de la pièce, ou de l'ensemble : jamais la
    forme de ses membres)."""

    box: Box
    placement: RigidTransform


def _corners(box: Box, face: Face | None) -> list[Vec3]:
    """Sommets de la boîte, ou de sa face ``face`` (code du repère local)."""
    ranges = box.ranges()
    if face is not None:
        axis = "XYZ".index(face.value[0])
        value = ranges[axis][1] if face.value[1] == "+" else ranges[axis][0]
        ranges[axis] = (value, value)
    return [Vec3(x, y, z) for x, y, z in product(*ranges)]


def _spans_of(points: Iterable[Vec3], face: Face) -> Spans:
    frame = face_frame(face)
    found = list(points)
    return Spans(
        *(
            Span(
                min(point.component(index) for point in found),
                max(point.component(index) for point in found),
            )
            for index in (frame.u, frame.v)
        )
    )


def spans_on_face(
    target: PlacedBox,
    target_face: Face | None,
    host: RigidTransform,
    host_face: Face,
    *,
    whole_if_flat: bool = False,
) -> Spans:
    """Intervalle que ``target`` (ou sa face ``target_face``) occupe sur u et sur v de la face
    ``host_face`` de la pièce usinée, dont ``host`` est le ``Placement`` ; les coordonnées sont
    celles du repère local de la pièce usinée (origine au coin minimal). Une face vue de chant n'a
    aucune étendue sur un des axes ; avec ``whole_if_flat`` (taille), l'axe prend alors
    l'étendue de la boîte entière."""
    to_host = host.inverse().compose(target.placement)
    spans = _spans_of(
        (to_host.apply(point) for point in _corners(target.box, target_face)), host_face
    )
    if not whole_if_flat or target_face is None:
        return spans
    whole = _spans_of((to_host.apply(point) for point in _corners(target.box, None)), host_face)
    return Spans(
        spans.u if spans.u.size > _FLAT_MM else whole.u,
        spans.v if spans.v.size > _FLAT_MM else whole.v,
    )


def face_of_normal(normal: Vec3) -> Face | None:
    """Face du repère local dont la normale sortante est ``normal`` (dans ce même repère), à
    environ 8° ; ``None`` pour une face oblique ou une normale nulle."""
    length = math.sqrt(sum(value * value for value in (normal.x, normal.y, normal.z)))
    if length == 0.0 or not math.isfinite(length):
        return None
    axis = max(range(3), key=lambda index: abs(normal.component(index)))
    if abs(normal.component(axis)) / length < AXIS_TOLERANCE:
        return None
    return Face("XYZ"[axis] + ("+" if normal.component(axis) > 0 else "-"))


def anchored_on(anchored: Anchored, span: Span, extent: float) -> Anchored:
    """Cote ``anchored`` mesurée sur ``span`` (la référence) au lieu de la face entière, rendue sous
    la forme d'une cote de la face de ``extent`` mm : début de la référence + décalage ; fin de la
    référence - décalage (vers l'intérieur de la référence) ; milieu de la référence + décalage.
    ``resolve`` donne donc la même position, la série garde son sens."""
    if anchored.reference is Anchor.START:
        return Anchored(Anchor.START, span.lo + anchored.offset)
    if anchored.reference is Anchor.END:
        return Anchored(Anchor.END, extent - span.hi + anchored.offset)
    return Anchored(Anchor.CENTER, span.center - extent / 2 + anchored.offset)


def referenced_values(
    values: Mapping[str, Any], spans: Mapping[Slot, Spans], size: PartSize
) -> dict[str, Any]:
    """``values`` (propriétés à plat d'un usinage) où les emplacements de ``spans`` valent
    l'intervalle de leur référence : position (``UReference`` / ``UOffset``, ``V…``) recalculée sur
    la face de ``size`` ; longueur ou largeur de la forme = étendue + jeu (``LengthGap``,
    ``WidthGap``). ``MachiningError`` si la position dépasse les bornes."""
    result = dict(values)
    extents = face_frame(Face(values["Face"])).extent(size)
    for slot, found in spans.items():
        span = found.along(slot.axis)
        if slot.for_size:
            result[slot.size_property] = span.size + float(values.get(slot.gap_property, 0.0))
            continue
        name = slot.value
        current = Anchored(Anchor(values[f"{name}Reference"]), float(values[f"{name}Offset"]))
        moved = anchored_on(current, span, extents[slot.axis])
        result[f"{name}Reference"] = moved.reference.value
        result[f"{name}Offset"] = moved.offset
    return result


def offset_text(offset: float) -> str:
    """Décalage pour une légende : vide s'il est nul, sinon « + 5 mm » ou « (moins) 5 mm »."""
    if offset == 0.0:
        return ""
    sign = "+" if offset > 0 else _MINUS
    return f" {sign} {abs(offset):g} mm"


def format_spans(spans: Mapping[Slot, Spans]) -> str:
    """Dernières valeurs lues, en texte (propriété ``ReferenceCache``) : JSON des quatre bornes
    (u début, u fin, v début, v fin) de chaque emplacement."""
    return json.dumps(
        {
            slot.value: [found.u.lo, found.u.hi, found.v.lo, found.v.hi]
            for slot, found in spans.items()
        },
        sort_keys=True,
    )


def parse_spans(text: str) -> dict[Slot, Spans]:
    """Intervalles lus dans ``text`` (:func:`format_spans`) ; un texte illisible ou une entrée
    inconnue ou incomplète est ignoré, jamais une erreur (document abîmé ou plus récent). Un texte
    de plus de :data:`MAX_CACHE_CHARS` caractères est refusé avant d'être lu (``{}``) : le cache
    ne dépasse jamais quelques centaines d'octets."""
    if len(text) > MAX_CACHE_CHARS:
        return {}
    try:
        raw = json.loads(text) if text else {}
    except ValueError:
        return {}
    found: dict[Slot, Spans] = {}
    for name, bounds in raw.items() if isinstance(raw, dict) else ():
        if name not in {slot.value for slot in Slot}:
            continue
        spans = _spans_from(bounds)
        if spans is not None:
            found[Slot(name)] = spans
    return found


def _is_bound(value: object) -> bool:
    """Vrai pour un nombre fini (pas un booléen) d'au plus :data:`MAX_BOUND_MM` en absolu."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and abs(value) <= MAX_BOUND_MM
    )


def _spans_from(bounds: object) -> Spans | None:
    if not isinstance(bounds, list) or len(bounds) != 4:
        return None
    if not all(_is_bound(value) for value in bounds):
        return None
    ulo, uhi, vlo, vhi = (float(value) for value in bounds)
    if ulo > uhi or vlo > vhi:
        return None
    return Spans(Span(ulo, uhi), Span(vlo, vhi))
