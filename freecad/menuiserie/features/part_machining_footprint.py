# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte de pièces traversantes : lecture du document, contrôles, avertissements
(spécification § 5 bis point 3, ADR 0083, lot U-i).

Ce module lit les cotes et les ``Placement`` globaux des pièces. Les pièces traversantes sont les
**brutes** (jamais la pièce usinée d'une pièce traversante : si deux pièces s'empreintent l'une
l'autre, ce serait une boucle). L'empreinte suit la **forme réelle** de la pièce traversante
(``part_machining_footprint_shape``) : pièce en biais, tournée, ronde ou profilée. Le calcul pur
sur les boîtes (``core/machining/_footprint``) ne sert que de repli : pièce sans forme lisible, ou
forme qui ne s'agrandit pas (avertissement).

Une pièce traversante perdue (supprimée, cotes illisibles, boucle apparue après coup) ou qui ne
touche plus la pièce n'est jamais une erreur : l'usinage avertit dans la vue rapport et la pièce
usinée est calculée sans cette découpe.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from freecad.menuiserie.core.geometry import Box, Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Face,
    Footprint,
    PartSize,
    PlacedBox,
    check_through_count,
    facing_face,
    footprint_limits,
    footprint_plan,
    through_centre,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.part_machining_footprint_schema import (
    THROUGH_COUNT,
    THROUGH_PARTS,
)
from freecad.menuiserie.features.part_machining_footprint_shape import Outcome, shape_footprint
from freecad.menuiserie.features.part_machining_refs import forms_loop
from freecad.menuiserie.features.solids import MachiningSolid, rigid_transform

__all__ = [
    "FOOTPRINT_LABEL",
    "FootprintReading",
    "check_through_parts",
    "read_footprint",
    "report_footprint",
    "set_through_parts",
    "suggested_face",
    "through_labels",
    "through_parts_of",
]

FOOTPRINT_LABEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Empreinte")  # libellé d'un objet neuf

_NOT_A_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est pas une pièce de bois : une empreinte se fait avec des pièces seulement.",
)
_SELF: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une pièce ne peut pas être sa propre pièce traversante."
)
_CYCLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » dépend de la pièce usinée « {part} » : elle ne peut pas la traverser sans "
    "faire une boucle.",
)
_OTHER_DOCUMENT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » est dans un autre document : une empreinte reste dans le sien."
)
_LOST_ONE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'empreinte « {label} » a perdu une pièce traversante (supprimée ou illisible) : elle ne "
    "la découpe plus.",
)
_LOST_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'empreinte « {label} » a perdu {count} pièces traversantes (supprimées ou illisibles) : "
    "elle ne les découpe plus.",
)
_LOOP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Dans l'empreinte « {label} », « {through} » dépend de la pièce découpée : elle est ignorée "
    "(boucle).",
)
_APPROXIMATED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Dans l'empreinte « {label} », la forme de « {through} » n'a pas pu être agrandie : sa boîte "
    "agrandie est découpée à la place.",
)
_APART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Dans l'empreinte « {label} », « {through} » et « {part} » ne se touchent plus : rien n'est "
    "découpé pour elle.",
)


@dataclass(frozen=True)
class FootprintReading:
    """Empreinte lue à l'instant : ``solids`` (un par pièce traversante qui touche la pièce),
    libellés des pièces lues, de celles qui ne touchent pas, de celles prises par leur boîte faute
    d'avoir pu agrandir leur forme et de celles ignorées pour boucle, nombre de pièces perdues."""

    solids: tuple[MachiningSolid, ...]
    read: tuple[str, ...]
    apart: tuple[str, ...]
    approximated: tuple[str, ...]
    looped: tuple[str, ...]
    lost: int


def _blank_of(target: DocumentObject) -> DocumentObject:
    """Pièce brute de ``target`` si c'est une pièce usinée, ``target`` sinon."""
    from freecad.menuiserie.features.machined_part import blank_or_self

    return blank_or_self(target)


def through_parts_of(machining: DocumentObject) -> list[DocumentObject]:
    """Pièces brutes traversantes de ``machining`` qui existent encore, dans l'ordre de la liste
    (vide si la propriété manque : usinage d'une version ancienne)."""
    links = getattr(machining, THROUGH_PARTS, None) or []
    return [_blank_of(item) for item in links if item is not None]


def through_labels(machining: DocumentObject) -> tuple[str, ...]:
    """Libellés des pièces traversantes de ``machining``."""
    return tuple(str(item.Label) for item in through_parts_of(machining))


def _placed_box(blank: DocumentObject) -> PlacedBox:
    """Boîte et ``Placement`` global de la pièce ``blank`` ; ``ValueError`` si ses cotes sont
    invalides."""
    from freecad.menuiserie.features.wood_part_record import dimensions_of

    size = dimensions_of(blank)
    box = Box(Vec3(0.0, 0.0, 0.0), Vec3(size.length, size.width, size.thickness))
    return PlacedBox(box, rigid_transform(blank.getGlobalPlacement()))


def _host_size(host: DocumentObject) -> PartSize:
    from freecad.menuiserie.features.wood_part_record import dimensions_of

    with translated_errors():
        size = dimensions_of(host)
        return PartSize(size.length, size.width, size.thickness)


def suggested_face(host: DocumentObject, through: DocumentObject) -> Face:
    """Face de la pièce ``host`` du côté de laquelle se trouve la pièce traversante ``through``
    (celle d'où se mesure la profondeur d'une empreinte borgne) ; ``Z+`` si elle est dedans.
    ``ValueError`` traduite si les cotes de l'une des pièces sont invalides."""
    host = _blank_of(host)
    size = _host_size(host)
    with translated_errors():
        centre = through_centre(
            _placed_box(_blank_of(through)), rigid_transform(host.getGlobalPlacement())
        )
    return facing_face(size, centre)


def _readable(
    obj: DocumentObject, host: DocumentObject
) -> tuple[list[tuple[DocumentObject, PlacedBox]], list[str], int]:
    """Pièces traversantes lisibles de ``obj`` avec leur boîte, libellés des pièces ignorées pour
    boucle, nombre de pièces perdues (supprimées, cotes illisibles, ou manquantes de la liste)."""
    found: list[tuple[DocumentObject, PlacedBox]] = []
    looped: list[str] = []
    parts = through_parts_of(obj)
    lost = max(0, int(getattr(obj, THROUGH_COUNT, 0)) - len(parts))
    for blank in parts:
        if blank == host or forms_loop(blank, host, obj):
            looped.append(str(blank.Label))
            continue
        try:
            found.append((blank, _placed_box(blank)))
        except ValueError:
            lost += 1
    return found, looped, lost


def read_footprint(obj: DocumentObject, size: PartSize, footprint: Footprint) -> FootprintReading:
    """Empreinte de l'usinage ``obj`` calculée sur la pièce de cotes ``size`` (celle de
    ``obj.Part``) : solides des pièces traversantes qui la touchent (forme réelle, ou boîte en
    repli), et ce qui est perdu."""
    host = obj.Part
    found, looped, lost = _readable(obj, host)
    limits = footprint_limits(size, footprint)
    host_world = rigid_transform(host.getGlobalPlacement())
    solids: list[MachiningSolid] = []
    apart: list[str] = []
    approximated: list[str] = []
    for blank, placed in found:
        result = shape_footprint(blank, host, limits, footprint.gap)
        if result.solid is not None:
            solids.append(result.solid)
            continue
        if result.outcome is Outcome.APART:
            apart.append(str(blank.Label))
            continue
        boxed = footprint_plan(size, footprint, [placed], host_world)  # repli : la boîte
        solids.extend(boxed.solids)
        apart.extend(str(blank.Label) for _rank in boxed.apart)
        if result.outcome is Outcome.APPROXIMATED and boxed.solids:
            approximated.append(str(blank.Label))
    labels = tuple(str(blank.Label) for blank, _placed in found)
    return FootprintReading(
        tuple(solids), labels, tuple(apart), tuple(approximated), tuple(looped), lost
    )


def report_footprint(obj: DocumentObject, reading: FootprintReading) -> None:
    """Un avertissement dans la vue rapport par pièce perdue, ignorée pour boucle, prise par sa
    boîte ou qui ne touche plus la pièce."""
    label = quoted_value(obj.Label)
    if reading.lost:
        report_warning(
            translated(_LOST_ONE, {"label": label})
            if reading.lost == 1
            else translated(_LOST_MANY, {"label": label, "count": str(reading.lost)})
        )
    for name in reading.looped:
        report_warning(translated(_LOOP, {"label": label, "through": quoted_value(name)}))
    for name in reading.approximated:
        report_warning(translated(_APPROXIMATED, {"label": label, "through": quoted_value(name)}))
    for name in reading.apart:
        params = {
            "label": label,
            "through": quoted_value(name),
            "part": quoted_value(obj.Part.Label),
        }
        report_warning(translated(_APART, params))


def check_through_parts(
    host: DocumentObject,
    parts: Iterable[DocumentObject],
    machining: DocumentObject | None = None,
) -> list[DocumentObject]:
    """Pièces brutes à lier comme pièces traversantes de l'empreinte de la pièce ``host`` (brute
    ou usinée) d'après ``parts`` (une pièce usinée est remplacée par sa brute, chaque pièce une
    fois, dans l'ordre). ``TypeError`` traduite si l'une n'est pas une pièce de bois (un ensemble
    n'est pas permis) ; ``ValueError`` traduite si c'est la pièce découpée elle-même, une pièce
    d'un autre document ou qui dépend de la pièce usinée (ou de ``machining``) : boucle ;
    ou si leur nombre n'est pas de 1 à 20. N'écrit rien."""
    from freecad.menuiserie.features.shaped_part import is_timber

    own = _blank_of(host)
    blanks: list[DocumentObject] = []
    for part in parts:
        blank = _blank_of(part)
        label = quoted_value(getattr(blank, "Label", blank))
        if not is_timber(blank):
            raise TypeError(translated(_NOT_A_PART, {"label": label}))
        if blank.Document != own.Document:
            raise ValueError(translated(_OTHER_DOCUMENT, {"label": label}))
        if blank == own:
            raise ValueError(translated(_SELF))
        if forms_loop(blank, own, machining):
            raise ValueError(translated(_CYCLE, {"label": label, "part": quoted_value(own.Label)}))
        if blank not in blanks:
            blanks.append(blank)
    with translated_errors():
        check_through_count(len(blanks))
    return blanks


def set_through_parts(machining: DocumentObject, blanks: list[DocumentObject]) -> None:
    """Pièces traversantes de ``machining`` (``blanks`` : :func:`check_through_parts`) et leur
    nombre. Sans transaction ni recalcul."""
    setattr(machining, THROUGH_PARTS, blanks)
    setattr(machining, THROUGH_COUNT, len(blanks))
