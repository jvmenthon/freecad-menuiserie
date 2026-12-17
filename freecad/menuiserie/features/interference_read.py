# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lecture du document pour la vérification des collisions et des contacts (ADR 0085).

Lecture seule : aucune écriture, aucune transaction, aucun recalcul ; les formes sont lues telles
quelles et copiées (le calcul ne touche plus le document). La lecture se fait par étapes
(:func:`read_steps`, une étape par objet) : l'interface la fait avancer paquet après paquet avec
la mesure des paires, donc progression et annulation restent possibles pendant la lecture.
Au-delà de :data:`~freecad.menuiserie.core.interference.MAX_CHECKED_PARTS` pièces, la
vérification du document entier est refusée (:func:`check_size`).

**Pièces vérifiées** (forme affichée, coordonnées globales, Std Parts imbriqués compris) :
pièces de bois et pièces en bois sans pièce usinée, pièces usinées, et liens (``App::Link``) vers
l'une d'elles. Exclus : la brute remplacée par sa pièce usinée, la quincaillerie et les pièces
rapportées (formes des assemblages, qui ne sont jamais des pièces), les objets d'autres ateliers
et ceux sans forme solide. Un lien vers un conteneur ou un tableau de liens n'est pas lu.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Final

import Part

from freecad.menuiserie.core.geometry import Box, PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference import (
    MAX_CHECKED_PARTS,
    CheckedPart,
    CheckInputs,
    DeclaredLink,
    InputReader,
    part_depths,
)
from freecad.menuiserie.features.freecad_types import (
    LINK_TYPE,
    Document,
    DocumentObject,
)
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.furniture_bindings import members_of
from freecad.menuiserie.features.furniture_view import shown_object
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.base import is_joint
from freecad.menuiserie.features.joints.undone import undone_reason
from freecad.menuiserie.features.machined_part import (
    blank_or_self,
    is_machined_part,
    machined_part_of,
)
from freecad.menuiserie.features.repeat import copies_of, sources_of
from freecad.menuiserie.features.repeat_kind import is_copy, is_repeat
from freecad.menuiserie.features.shaped_part import is_timber
from freecad.menuiserie.features.solids import rigid_transform
from freecad.menuiserie.features.structure_source import structure_of
from freecad.menuiserie.features.wood_part import is_wood_part
from freecad.menuiserie.features.wood_part_record import dimensions_of

__all__ = ["LinkSource", "check_size", "read_inputs", "read_steps"]

# Source de liaisons déclarées en plus des assemblages (point d'extension : l'Empreinte, ADR 0083) :
# reçoit le document et les pièces vérifiées, rend les liaisons entre elles.
LinkSource = Callable[[Document, Mapping[str, CheckedPart]], Iterable[DeclaredLink]]

_MAX_LINK_DEPTH: Final = 32  # lien vers un lien vers un lien…, contre les boucles
_BLOCK_VOLUME_TOLERANCE: Final = 1.0e-6  # écart relatif au volume de la boîte : forme usinée
_SHAPE_ERRORS: Final = (RuntimeError, ValueError, Part.OCCError)
_TOO_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le document compte {count} pièces : la vérification du document entier est limitée à "
    "{maximum}. Sélectionnez les pièces ou l'ensemble à vérifier, puis relancez « Vérifier "
    "l'assemblage ».",
)


def check_size(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    max_parts: int = MAX_CHECKED_PARTS,
) -> None:
    """``ValueError`` traduite si le document entier compte plus de ``max_parts`` pièces à
    vérifier. Avec ``objects`` (une sélection) il n'y a pas de
    plafond : la lecture, incrémentale, reste annulable, et le message invite justement à
    choisir une sélection. Ne lit aucune forme : un simple décompte."""
    if objects:
        return
    count = sum(1 for obj in doc.Objects if _reader_of(obj) is not None)
    if count > max_parts:
        raise ValueError(translated(_TOO_MANY, {"count": str(count), "maximum": str(max_parts)}))


def read_steps(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    extra_links: Sequence[LinkSource] = (),
) -> InputReader:
    """Lecture de ``doc`` par étapes (une par objet du document, un ``yield`` chacune) ; rend à la
    fin les pièces, liaisons, profondeurs et portée. ``objects`` (non vide) : portée de la
    vérification (pièces, ensembles, répétitions, Std Parts, groupes, assemblages). Un objet
    supprimé entre deux étapes est ignoré."""
    parts: dict[str, CheckedPart] = {}
    for obj in list(doc.Objects):
        try:
            part = _read_object(obj)
        except ReferenceError:  # supprimé pendant que le calcul rendait la main à Qt
            part = None
        if part is not None:
            parts[part.name] = part
        yield
    links = list(_joint_links(doc))
    for source in extra_links:
        links.extend(source(doc, parts))
    yield
    scope = _scope(objects, parts) if objects else None
    return CheckInputs(tuple(parts.values()), tuple(links), _depths(doc), scope)


def read_inputs(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    extra_links: Sequence[LinkSource] = (),
) -> CheckInputs:
    """Pièces, liaisons, profondeurs et portée de ``doc``, lues d'un seul tenant (voir
    :func:`read_steps`)."""
    reader = read_steps(doc, objects, extra_links)
    while True:
        try:
            next(reader)
        except StopIteration as done:
            inputs: CheckInputs = done.value
            return inputs


def _reader_of(obj: DocumentObject) -> Callable[[DocumentObject], CheckedPart | None] | None:
    """Fonction qui lit la pièce ``obj`` (pièce de bois, pièce usinée ou lien), ``None`` si ce
    n'est pas une pièce vérifiée."""
    if is_machined_part(obj):
        return _timber_part
    if is_timber(obj):
        return None if machined_part_of(obj) is not None else _timber_part
    if obj.TypeId == LINK_TYPE:
        return _link_part
    return None


def _read_object(obj: DocumentObject) -> CheckedPart | None:
    read = _reader_of(obj)
    return None if read is None else read(obj)


def _solid_shape(source: Any) -> Any | None:
    """``source`` s'il a au moins un solide, sinon ``None``."""
    if source is None or source.isNull() or not source.Solids:
        return None
    return source


def _box_of(shape: Any) -> Box | None:
    bound = shape.BoundBox
    try:
        return Box.from_ranges(
            [(bound.XMin, bound.XMax), (bound.YMin, bound.YMax), (bound.ZMin, bound.ZMax)]
        )
    except ValueError:  # boîte non finie ou vide
        return None


def _matrix_of(placement: Any) -> tuple[float, ...]:
    return tuple(round(value, 9) for value in placement.toMatrix().A)


def _origin_of(obj: DocumentObject) -> str:
    """Clé d'origine : la pièce répétée dont ``obj`` est une copie, sinon ``obj`` lui-même."""
    blank = blank_or_self(obj)
    source = blank.RepeatSource if is_copy(blank) else None
    return str(shown_object(source).Name) if source is not None else str(obj.Name)


def _timber_part(obj: DocumentObject) -> CheckedPart | None:
    """Pièce de bois brute, pièce en bois ou pièce usinée ``obj``, à son placement global."""
    source = _solid_shape(getattr(obj, "Shape", None))
    if source is None:
        return None
    placement = obj.getGlobalPlacement()
    shape = source.copy(False)
    shape.Placement = placement
    box = _box_of(shape)
    if box is None:
        return None
    return CheckedPart(
        name=str(obj.Name),
        label=str(blank_or_self(obj).Label),
        box=box,
        signature=(source.hashCode(), _matrix_of(placement)),
        origin=_origin_of(obj),
        shape=shape,
        block=_raw_block(obj, source, placement),
    )


def _raw_block(obj: DocumentObject, source: Any, placement: Any) -> PlacedBlock | None:
    """Planche brute de ``obj`` (chemin rapide) si c'est une pièce de bois dont la forme est
    exactement sa boîte (ni chant profilé, ni usinage) ; ``None`` sinon."""
    if not is_wood_part(obj):
        return None
    try:
        size = dimensions_of(obj)
    except ValueError:  # cote invalide
        return None
    expected = size.length * size.width * size.thickness
    if abs(float(source.Volume) - expected) > _BLOCK_VOLUME_TOLERANCE * expected:
        return None
    return PlacedBlock(size, rigid_transform(placement))


def _link_target(link: DocumentObject) -> DocumentObject | None:
    """Pièce que vise ``link`` (liens suivis), ``None`` si ce n'est pas une pièce de l'atelier."""
    target = link.LinkedObject
    for _ in range(_MAX_LINK_DEPTH):
        if target is None or target.TypeId != LINK_TYPE:
            break
        target = target.LinkedObject
    if target is not None and (is_timber(target) or is_machined_part(target)):
        return target
    return None


def _link_part(link: DocumentObject) -> CheckedPart | None:
    """Lien vers une pièce : sa forme au placement du lien (``Part.getShape``), globale."""
    target = _link_target(link)
    if target is None:
        return None
    try:
        shape = _solid_shape(Part.getShape(link))
    except _SHAPE_ERRORS:
        return None
    if shape is None:
        return None
    shape = shape.copy(False)
    parent = link.getParentGeoFeatureGroup()
    if parent is not None:
        shape.Placement = parent.getGlobalPlacement().multiply(shape.Placement)
    box = _box_of(shape)
    if box is None:
        return None
    return CheckedPart(
        name=str(link.Name),
        label=str(link.Label),
        box=box,
        signature=(target.Shape.hashCode(), _matrix_of(shape.Placement)),
        origin=str(shown_object(target).Name),
        shape=shape,
    )


def _part_name(part: DocumentObject | None) -> str:
    return "" if part is None else str(shown_object(part).Name)


def _joint_links(doc: Document) -> Iterable[DeclaredLink]:
    """Un assemblage de l'atelier relie sa pièce hôte et sa pièce invitée, quel que soit le sens ;
    défait (ADR 0077), il déclare la paire mais ne tient plus. Les coulisses sont des assemblages
    de ce type ; les pieds, qui ne portent qu'une pièce, ne relient rien."""
    for obj in doc.Objects:
        if not is_joint(obj):
            continue
        first, second = _part_name(obj.HostPart), _part_name(obj.GuestPart)
        if first and second and first != second:
            yield DeclaredLink(first, second, holds=not undone_reason(obj))


def _depths(doc: Document) -> dict[str, int]:
    """Profondeur de chaque pièce dans Structure ; vide s'il n'y a aucun ensemble (tout est au
    niveau 0)."""
    if not any(is_furniture(obj) for obj in doc.Objects):
        return {}
    return part_depths(structure_of(doc))


def _children(obj: DocumentObject) -> list[DocumentObject]:
    """Objets que ``obj`` désigne en plus de lui-même : membres d'un ensemble, sources et copies
    d'une répétition, pièces d'un assemblage, enfants d'un Std Part ou d'un groupe."""
    if is_furniture(obj):
        return list(members_of(obj))
    if is_repeat(obj):
        return [*sources_of(obj), *copies_of(obj)]
    if is_joint(obj):
        return [part for part in (obj.HostPart, obj.GuestPart) if part is not None]
    return [*getattr(obj, "Group", ())]


def _scope(objects: Sequence[DocumentObject], parts: Mapping[str, CheckedPart]) -> frozenset[str]:
    """Identifiants des pièces vérifiées désignées par ``objects`` (récursivement)."""
    names: set[str] = set()
    seen: set[str] = set()
    stack = list(objects)
    while stack:
        obj = stack.pop()
        if obj.Name in seen:
            continue
        seen.add(obj.Name)
        shown = shown_object(obj)
        if shown.Name in parts:
            names.add(str(shown.Name))
        stack.extend(_children(obj))
    return frozenset(names)
