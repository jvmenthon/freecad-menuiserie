# SPDX-License-Identifier: LGPL-2.1-or-later
"""Références d'un usinage à une autre pièce ou à un ensemble : lecture des boîtes et des
``Placement``, pose et retrait, contrôles (spécification § 5 bis, ADR 0083, lot U-b2).

Le calcul est pur (``core/machining/_reference``) ; ce module lit le document. Une référence est
un ``App::PropertyLinkSubGlobal`` vers la pièce **brute** (jamais sa pièce usinée) ou vers
l'ensemble, avec un code de face local (``"X+"``) ou aucun (la pièce entière). Un ensemble n'est
lu que par ses cotes et le ``Placement`` de son Std Part, jamais par la forme de ses membres :
sinon pièce usinée → ensemble → usinage → pièce usinée ferait une boucle.

Une référence perdue (pièce ou ensemble supprimé, face inconnue, cotes invalides, boucle) garde sa
dernière valeur (``ReferenceCache``) et avertit dans la vue rapport, sans bloquer le recalcul.
Un emplacement est « actif » s'il a un lien ou une valeur gardée : un lien vide sans valeur gardée
est un emplacement jamais posé (ou retiré).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from freecad.menuiserie.core.geometry import Box, Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Face,
    PartSize,
    PlacedBox,
    Slot,
    Spans,
    format_spans,
    parse_spans,
    referenced_values,
    spans_on_face,
)
from freecad.menuiserie.core.machining.relative import read_relative_expression
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.furniture_drag_state import furniture_box, furniture_placement
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.features.machined_lookup import blank_or_self, machined_part_of
from freecad.menuiserie.features.shaped_part import is_timber
from freecad.menuiserie.features.solids import rigid_transform
from freecad.menuiserie.features.wood_part_record import dimensions_of

__all__ = [
    "MachiningReference",
    "Resolution",
    "active_slots",
    "apply_references",
    "check_reference_target",
    "clear_reference",
    "forms_loop",
    "has_references",
    "parse_cache",
    "reference_of",
    "remember_references",
    "report_lost_references",
    "resolve_references",
    "set_reference",
    "slot_name",
]

_CACHE: Final = "ReferenceCache"
_SLOT_NAMES: Final = {
    Slot.U: QT_TRANSLATE_NOOP("Menuiserie", "première cote de position"),
    Slot.V: QT_TRANSLATE_NOOP("Menuiserie", "seconde cote de position"),
    Slot.LENGTH: QT_TRANSLATE_NOOP("Menuiserie", "longueur de la forme"),
    Slot.WIDTH: QT_TRANSLATE_NOOP("Menuiserie", "largeur de la forme"),
}
_NOT_REFERABLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est ni une pièce de bois ni un ensemble de l'atelier."
)
_SELF: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Un usinage ne peut pas se référer à la pièce qu'il usine."
)
_CYCLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » dépend de la pièce usinée « {part} » : s'y référer ferait une boucle.",
)
_OTHER_DOCUMENT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » est dans un autre document : une référence reste dans le sien."
)
_DELETED: Final = QT_TRANSLATE_NOOP("Menuiserie", "la pièce ou l'ensemble n'existe plus")
_UNKNOWN_FACE: Final = QT_TRANSLATE_NOOP("Menuiserie", "face inconnue « {face} »")
_BAD_SIZE: Final = QT_TRANSLATE_NOOP("Menuiserie", "ses cotes sont invalides")
_LOOP: Final = QT_TRANSLATE_NOOP("Menuiserie", "elle ferait une boucle")
_FOREIGN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "la pièce ou l'ensemble est dans un autre document"
)
_NO_PART: Final = QT_TRANSLATE_NOOP("Menuiserie", "la pièce usinée n'existe plus")
_LOST: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La référence de l'usinage « {label} » ({slot}) est perdue : {reason} ; "
    "il garde sa dernière valeur.",
)


@dataclass(frozen=True)
class MachiningReference:
    """Référence posée sur un emplacement : pièce brute ou ensemble, face locale (``None`` : la
    pièce entière) et, pour une taille, le jeu en mm."""

    target: DocumentObject
    face: Face | None
    gap: float


@dataclass(frozen=True)
class Resolution:
    """Références d'un usinage à l'instant : ``spans`` (valeurs à employer : lues, ou gardées si
    perdues), ``live`` (celles lues à l'instant) et ``lost`` (emplacement → raison traduite)."""

    spans: dict[Slot, Spans]
    live: dict[Slot, Spans]
    lost: dict[Slot, str]


class _LostError(Exception):
    """Une référence ne se lit plus ; le message est la raison, traduite."""


def slot_name(slot: Slot) -> str:
    """Nom traduit de l'emplacement : « première cote de position », « longueur de la forme »…"""
    return translated(_SLOT_NAMES[slot])


def _link(obj: DocumentObject, slot: Slot) -> tuple[DocumentObject, list[str]] | None:
    """Pièce et sous-éléments du lien de ``slot``, ``None`` s'il est vide ou si la propriété manque
    (usinage de version 1 pas encore migré)."""
    value = getattr(obj, slot.link_property, None)
    if not value or value[0] is None:
        return None
    return value[0], list(value[1])


def _cache(obj: DocumentObject) -> dict[Slot, Spans]:
    return parse_spans(str(getattr(obj, _CACHE, "")))


def parse_cache(obj: DocumentObject) -> dict[Slot, Spans]:
    """Dernières valeurs lues de chaque référence de ``obj`` (``ReferenceCache``)."""
    return _cache(obj)


def active_slots(obj: DocumentObject) -> list[Slot]:
    """Emplacements de ``obj`` qui portent une référence (lien posé ou valeur gardée), même
    perdue."""
    kept = _cache(obj)
    return [slot for slot in Slot if slot in kept or _link(obj, slot) is not None]


def has_references(obj: DocumentObject) -> bool:
    """Vrai si l'un des emplacements de ``obj`` porte une référence."""
    return bool(active_slots(obj))


def reference_of(obj: DocumentObject, slot: Slot) -> MachiningReference | None:
    """Référence de ``slot`` si elle a une pièce (``None`` : emplacement libre, ou référence
    perdue : la pièce n'existe plus). La face inconnue est lue comme la pièce entière."""
    found = _link(obj, slot)
    if found is None:
        return None
    subs = found[1]
    code = subs[0] if subs else ""
    face = Face(code) if code in {member.value for member in Face} else None
    gap = float(getattr(obj, slot.gap_property).Value) if slot.for_size else 0.0
    return MachiningReference(found[0], face, gap)


# --- Lecture du document -----------------------------------------------------------------------


def _target_box(target: DocumentObject) -> PlacedBox:
    """Boîte et placement global de ``target`` (pièce : ses cotes ; ensemble : ses cotes et son
    ``Origin``, au ``Placement`` de son Std Part) ; ``_LostError`` si elle est illisible."""
    try:
        if is_furniture(target):
            return PlacedBox(furniture_box(target), rigid_transform(furniture_placement(target)))
        if is_timber(target):
            size = dimensions_of(target)
            box = Box(Vec3(0.0, 0.0, 0.0), Vec3(size.length, size.width, size.thickness))
            return PlacedBox(box, rigid_transform(target.getGlobalPlacement()))
    except ValueError:  # cotes invalides (``Box``, ``InvalidDimensionsError``)
        raise _LostError(translated(_BAD_SIZE)) from None
    raise _LostError(translated(_DELETED))


def forms_loop(
    target: DocumentObject, blank: DocumentObject | None, machining: DocumentObject | None = None
) -> bool:
    """Vrai si ``target`` dépend de la pièce usinée de ``blank`` ou de l'usinage ``machining``
    (expression, lien) : s'y référer, ou le faire traverser, ferait une boucle."""
    machined = None if blank is None else machined_part_of(blank)
    names = {item.Name for item in (machining, machined) if item is not None}
    return any(item.Name in names for item in target.OutListRecursive)


def _forms_loop(target: DocumentObject, machining: DocumentObject) -> bool:
    """Vrai si ``target`` dépend de l'usinage ou de sa pièce usinée : s'y référer ferait une
    boucle."""
    return forms_loop(target, machining.Part, machining)


def _spans(
    machining: DocumentObject,
    target: DocumentObject,
    code: str,
    slot: Slot,
) -> Spans:
    """Intervalle de ``target`` (face ``code`` ou entier) sur la face usinée de ``machining`` ;
    ``_LostError`` avec la raison si la référence ne se lit pas."""
    blank = machining.Part
    if blank is None:
        raise _LostError(translated(_NO_PART))
    target = blank_or_self(target)
    if target.Document != machining.Document:  # symétrique de check_reference_target
        raise _LostError(translated(_FOREIGN))
    if target == blank or _forms_loop(target, machining):
        raise _LostError(translated(_LOOP))
    face = None
    if code:
        if code not in {member.value for member in Face}:
            raise _LostError(translated(_UNKNOWN_FACE, {"face": quoted_value(code)}))
        face = Face(code)
    try:
        host_face = Face(machining.Face)
    except ValueError:
        raise _LostError(translated(_BAD_SIZE)) from None
    return spans_on_face(
        _target_box(target),
        face,
        rigid_transform(blank.getGlobalPlacement()),
        host_face,
        whole_if_flat=slot.for_size,
    )


def resolve_references(obj: DocumentObject) -> Resolution:
    """Références de l'usinage ``obj`` lues dans le document, ou gardées si perdues."""
    kept = _cache(obj)
    live: dict[Slot, Spans] = {}
    lost: dict[Slot, str] = {}
    spans: dict[Slot, Spans] = {}
    for slot in active_slots(obj):
        found = _link(obj, slot)
        try:
            if found is None:
                raise _LostError(translated(_DELETED))
            live[slot] = spans[slot] = _spans(obj, found[0], found[1][0] if found[1] else "", slot)
        except _LostError as error:
            lost[slot] = str(error)
            if slot in kept:
                spans[slot] = kept[slot]
    return Resolution(spans, live, lost)


def apply_references(obj: DocumentObject, values: dict[str, Any], size: PartSize) -> dict[str, Any]:
    """``values`` (propriétés à plat de ``obj``) où chaque emplacement référencé vaut sa
    référence (lue, ou gardée si perdue) ; ``values`` inchangées sans référence."""
    if not has_references(obj):
        return values
    return referenced_values(values, resolve_references(obj).spans, size)


def remember_references(obj: DocumentObject, resolution: Resolution) -> None:
    """Valeurs lues à l'instant gardées dans ``ReferenceCache`` (celles des références perdues
    sont conservées), seulement si elles changent."""
    active = set(active_slots(obj))
    wanted = {
        slot: found for slot, found in {**_cache(obj), **resolution.live}.items() if slot in active
    }
    text = format_spans(wanted)
    if getattr(obj, _CACHE, text) != text:
        setattr(obj, _CACHE, text)


def report_lost_references(obj: DocumentObject, resolution: Resolution) -> None:
    """Un avertissement dans la vue rapport par référence perdue."""
    for slot, reason in resolution.lost.items():
        params = {"label": quoted_value(obj.Label), "slot": slot_name(slot), "reason": reason}
        report_warning(translated(_LOST, params))


# --- Pose et retrait ---------------------------------------------------------------------------


def check_reference_target(machining: DocumentObject, target: DocumentObject) -> DocumentObject:
    """Pièce brute ou ensemble à lier pour ``target`` (une pièce usinée est remplacée par sa
    brute). ``TypeError`` traduite si ce n'est ni une pièce de bois ni un ensemble ; ``ValueError``
    traduite si c'est la pièce usinée elle-même, une pièce d'un autre document ou une pièce qui
    dépend de la pièce usinée ou de l'usinage (boucle)."""
    blank = blank_or_self(target)
    label = quoted_value(getattr(blank, "Label", blank))
    if not (is_timber(blank) or is_furniture(blank)):
        raise TypeError(translated(_NOT_REFERABLE, {"label": label}))
    if blank.Document != machining.Document:
        raise ValueError(translated(_OTHER_DOCUMENT, {"label": label}))
    own = machining.Part
    if blank == own:
        raise ValueError(translated(_SELF))
    if _forms_loop(blank, machining):
        part = quoted_value(own.Label) if own is not None else ""
        raise ValueError(translated(_CYCLE, {"label": label, "part": part}))
    return blank


def set_reference(
    machining: DocumentObject,
    slot: Slot,
    target: DocumentObject,
    face: Face | None = None,
    gap: float = 0.0,
) -> None:
    """Pose (ou remplace) la référence de ``slot`` : ``target`` (pièce brute, pièce usinée ou
    ensemble), sa face locale ou la pièce entière, et le jeu d'une taille. Mêmes refus que
    :func:`check_reference_target` ; ``ValueError`` traduite si la référence ne se lit pas (cotes
    invalides). Une référence remplace la valeur saisie ; l'expression éventuelle de la cote est
    retirée (l'une remplace l'autre). Sans transaction ni recalcul."""
    blank = check_reference_target(machining, target)
    try:
        spans = _spans(machining, blank, "" if face is None else face.value, slot)
    except _LostError as error:
        raise ValueError(str(error)) from None
    setattr(machining, slot.link_property, (blank, [] if face is None else [face.value]))
    if slot.for_size:
        setattr(machining, slot.gap_property, gap)
    _free_expressions(machining, slot)
    active = {item: found for item, found in _cache(machining).items() if item is not slot}
    setattr(machining, _CACHE, format_spans({**active, slot: spans}))


def _free_expressions(machining: DocumentObject, slot: Slot) -> None:
    """Expression retirée de la cote que la référence remplace : la longueur ou la largeur saisie
    d'une taille ; pour une position, le décalage reste (il se mesure sur la référence) mais une
    part relative de la pièce (``<brute>.Length * 1 / 3``) est retirée, une formule de
    l'utilisateur est gardée."""
    expressions = expressions_of(machining)
    if slot.for_size and slot.size_property in expressions:
        machining.setExpression(slot.size_property, None)
    offset = f"{slot.value}Offset"
    text = expressions.get(offset)
    if not slot.for_size and text and read_relative_expression(text, str(machining.Part.Name)):
        machining.setExpression(offset, None)


def clear_reference(machining: DocumentObject, slot: Slot) -> None:
    """Retire la référence de ``slot`` : la cote reprend sa valeur saisie. Sans effet si
    l'emplacement est libre. Sans transaction ni recalcul."""
    if slot not in active_slots(machining):
        return
    setattr(machining, slot.link_property, None)
    kept = {item: found for item, found in _cache(machining).items() if item is not slot}
    setattr(machining, _CACHE, format_spans(kept))
