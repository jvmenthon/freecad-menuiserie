# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages recopiés par une répétition (ADR 0090, spécification « Répétition » § 3 bis).

Quand ``CopyMachinings`` est vrai, chaque usinage (perçage, découpe, empreinte, contour) d'une pièce
copiée est recréé sur chaque copie. L'usinage enfant est un ``PartMachining`` ordinaire, rangé avec
la copie, qui porte ``RepeatMachining`` (lien vers l'usinage d'origine) et dont chaque paramètre est
une expression ``{origine}.{propriété}``, en lecture seule dans l'éditeur : modifier l'origine
modifie les enfants au recalcul.

Ce qu'une expression ne porte pas (liens) est réécrit par :func:`relink` :

- référence à une autre pièce et pièce traversante d'une empreinte : la copie de cette pièce dans
  la **même cellule** si la répétition la copie aussi, sinon la même pièce ;
- esquisse d'une découpe : la même esquisse, placée par rapport à la pièce d'origine
  (:func:`.repeat_machining_link.sketch_host`).

Les enfants se créent et se suppriment hors recalcul, dans la transaction de l'appelant : à chaque
édition de la répétition (:func:`update_machinings`), et dès qu'un usinage est ajouté à la pièce
d'origine (:func:`copy_to_repeats`), réglé (:func:`relink_children`) ou supprimé
(:func:`remove_children` ; :mod:`.repeat_machinings_removed` pour une suppression faite par
FreeCAD). Un usinage posé à la main sur une copie n'est jamais touché. Dissociation
(:func:`unlink_machining`) : valeurs gardées, paramètres de nouveau modifiables, esquisse recopiée
sur la pièce libérée.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.machining import Slot
from freecad.menuiserie.features import schema
from freecad.menuiserie.features.freecad_types import (
    READ_ONLY,
    DocumentObject,
    expressions_of,
    restoring_or_undoing,
)
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.machined_part import ensure_machined_part
from freecad.menuiserie.features.machined_plans import MAX_MACHININGS
from freecad.menuiserie.features.part_machining import (
    OBJECT_NAME,
    PartMachining,
    is_contour,
    is_part_machining,
)
from freecad.menuiserie.features.part_machining_create import machinings_of, remove_machining
from freecad.menuiserie.features.part_machining_footprint_schema import (
    THROUGH_COUNT,
    THROUGH_PARTS,
)
from freecad.menuiserie.features.part_machining_refs import (
    active_slots,
    clear_reference,
    forms_loop,
    keep_lost_value,
)
from freecad.menuiserie.features.part_machining_schema import PROPERTIES, PROPERTY_NAMES
from freecad.menuiserie.features.part_machining_sketch import set_sketch, sketch_of
from freecad.menuiserie.features.part_machining_sketch_edit import copy_sketch_to
from freecad.menuiserie.features.part_machining_sketch_schema import SKETCH
from freecad.menuiserie.features.repeat import cell_of, copies_of, is_copy
from freecad.menuiserie.features.repeat_machining_link import (
    PROPERTY,
    SPEC,
    origin_of,
    sketch_host,
)
from freecad.menuiserie.features.repeat_props import COPY_MACHININGS

__all__ = [
    "changed",
    "children_of",
    "copy_to_repeats",
    "linked_copies",
    "relink_children",
    "remove_children",
    "remove_with_children",
    "restored",
    "unlink_machining",
    "unlink_part_machinings",
    "update_machinings",
]


# Propriétés d'un usinage que :func:`relink` traduit pour chaque copie.
_LINKS: Final = (
    *(slot.link_property for slot in Slot),
    THROUGH_PARTS,
    THROUGH_COUNT,
    SKETCH,
)


def children_of(origin: DocumentObject) -> list[DocumentObject]:
    """Usinages recopiés de ``origin``, triés par nom."""
    found = {
        obj.Name: obj
        for obj in origin.InList
        if is_part_machining(obj) and origin_of(obj) == origin
    }
    return [found[name] for name in sorted(found)]


def linked_copies(part: DocumentObject) -> list[DocumentObject]:
    """Copies liées de la pièce brute ``part`` dont la répétition recopie les usinages."""
    found = {
        obj.Name: obj
        for obj in part.InList
        if is_copy(obj)
        and obj.RepeatSource == part
        and bool(getattr(obj.Repeat, COPY_MACHININGS, False))
    }
    return [found[name] for name in sorted(found)]


# --- Liens ------------------------------------------------------------------------------------


def _counterpart(target: DocumentObject, copy: DocumentObject) -> DocumentObject:
    """Ce que ``target``, suivi par l'usinage d'origine, devient pour la copie ``copy`` : la copie
    de ``target`` dans la même cellule de la même répétition, sinon ``target`` lui-même."""
    cell = cell_of(copy)
    for obj in target.InList:
        if (
            is_copy(obj)
            and obj.RepeatSource == target
            and obj.Repeat == copy.Repeat
            and cell_of(obj) == cell
        ):
            return obj
    return target


def _usable(
    target: DocumentObject, copy: DocumentObject, child: DocumentObject
) -> DocumentObject | None:
    """Homologue de ``target`` pour ``copy``, ``None`` s'il dépend de la copie usinée (boucle)."""
    found = _counterpart(target, copy)
    return None if found == copy or forms_loop(found, copy, child) else found


def relink(child: DocumentObject, origin: DocumentObject) -> None:
    """Réécrit les liens de ``child`` d'après ceux de ``origin`` (références, pièces traversantes,
    esquisse), seulement s'ils changent."""
    copy = child.Part
    if copy is None:  # copie supprimée : son usinage part après elle
        return
    kept = active_slots(origin)
    for slot in Slot:
        if slot not in kept:  # référence retirée de l'origine : la valeur gardée part aussi
            clear_reference(child, slot)
            continue
        name = slot.link_property
        link = getattr(origin, name, None)
        wanted = None
        if link and link[0] is not None:
            target = _usable(link[0], copy, child)
            wanted = None if target is None else (target, list(link[1]))
        current = getattr(child, name)
        if (current and (current[0], list(current[1]))) != wanted:
            setattr(child, name, wanted)
        if wanted is None:  # référence perdue : la copie est usinée là où l'original l'est resté
            keep_lost_value(child, slot, origin)
    through = [
        found
        for item in (getattr(origin, THROUGH_PARTS, None) or ())
        if item is not None and (found := _usable(item, copy, child)) is not None
    ]
    if list(getattr(child, THROUGH_PARTS)) != through:
        setattr(child, THROUGH_PARTS, through)
    count = int(getattr(origin, THROUGH_COUNT, 0))
    if getattr(child, THROUGH_COUNT) != count:
        setattr(child, THROUGH_COUNT, count)
    if sketch_of(child) != sketch_of(origin):
        set_sketch(child, sketch_of(origin))


def _lock(child: DocumentObject) -> None:
    schema.apply_editor_modes(child, (SPEC,))
    for name in (*PROPERTY_NAMES, *_LINKS):
        if name in child.PropertiesList:
            schema.set_editor_mode(child, name, READ_ONLY)


def _create_child(origin: DocumentObject, copy: DocumentObject) -> DocumentObject:
    """Usinage de ``copy`` (pièce brute) lié à ``origin``, ajouté à sa pièce usinée."""
    child = copy.Document.addObject("Part::FeaturePython", OBJECT_NAME)
    PartMachining(child)
    container = copy.getParentGeoFeatureGroup()
    if container is not None:
        container.addObject(child)
    child.Part = copy
    schema.add_missing_properties(child, (SPEC,))
    setattr(child, PROPERTY, origin)
    for name in PROPERTY_NAMES:
        child.setExpression(name, f"{origin.Name}.{name}")
    _lock(child)
    relink(child, origin)
    child.Label = origin.Label
    machined = ensure_machined_part(copy)
    machined.Machinings = [*machined.Machinings, child]
    return child


# --- Recopie ----------------------------------------------------------------------------------


def _accepts(copy: DocumentObject, origin: DocumentObject) -> bool:
    """Vrai si ``copy`` peut recevoir une copie de ``origin`` : nombre d'usinages d'une pièce non
    atteint, et un seul contour par pièce (celui posé à la main sur la copie l'emporte)."""
    own = machinings_of(copy)
    return len(own) < MAX_MACHININGS and not (
        is_contour(origin) and any(is_contour(item) for item in own)
    )


def _sync(source: DocumentObject, copy: DocumentObject) -> list[DocumentObject]:
    """Met les usinages enfants de ``copy`` au niveau de ceux de ``source`` : liens réécrits,
    enfants manquants créés (:func:`_accepts`). Renvoie les créés, ceux des copies de ``copy``
    compris."""
    known = {
        origin.Name: item for item in machinings_of(copy) if (origin := origin_of(item)) is not None
    }
    created: list[DocumentObject] = []
    for origin in machinings_of(source):
        child = known.get(origin.Name)
        if child is not None:
            relink(child, origin)
        elif _accepts(copy, origin):
            child = _create_child(origin, copy)
            created.extend((child, *copy_to_repeats(child)))
    return created


def update_machinings(repeat: DocumentObject, *, enabled: bool) -> list[DocumentObject]:
    """Met les usinages recopiés par ``repeat`` au réglage ``CopyMachinings`` = ``enabled`` : vrai,
    chaque copie reçoit ceux qui lui manquent (un enfant supprimé à la main revient) ; faux, tous
    les enfants sont supprimés. Un usinage posé à la main sur une copie reste. Renvoie les usinages
    créés. Ni transaction ni recalcul."""
    created: list[DocumentObject] = []
    for copy in copies_of(repeat):
        if copy.RepeatSource is None or is_furniture(copy):
            continue
        if enabled:
            created.extend(_sync(copy.RepeatSource, copy))
        else:
            for item in machinings_of(copy):
                if origin_of(item) is not None:
                    remove_with_children(item)
    return created


def copy_to_repeats(
    origin: DocumentObject, seen: frozenset[str] = frozenset()
) -> list[DocumentObject]:
    """Recopie l'usinage neuf ``origin`` sur les copies de sa pièce (répétitions qui recopient les
    usinages). Renvoie les usinages créés. ``seen`` : pièces déjà parcourues (un document abîmé peut
    faire une boucle de copies). Ni transaction ni recalcul."""
    created: list[DocumentObject] = []
    part = origin.Part
    if part is None:
        return created
    seen |= {part.Name}
    for copy in linked_copies(part):
        if copy.Name not in seen and _accepts(copy, origin):
            child = _create_child(origin, copy)
            created.extend((child, *copy_to_repeats(child, seen)))
    return created


def _descendants(origin: DocumentObject) -> list[tuple[DocumentObject, DocumentObject]]:
    """Enfants de ``origin`` à tous les niveaux, chacun une fois (un document abîmé peut faire une
    boucle), sous la forme (usinage, son origine), le parent avant ses enfants."""
    found: list[tuple[DocumentObject, DocumentObject]] = []
    seen, queue = {origin.Name}, [origin]
    while queue:
        parent = queue.pop(0)
        for child in children_of(parent):
            if child.Name not in seen:
                seen.add(child.Name)
                found.append((child, parent))
                queue.append(child)
    return found


def relink_children(origin: DocumentObject) -> None:
    """Liens des enfants de ``origin`` (à tous les niveaux) réécrits après un changement de
    référence, de pièce traversante ou d'esquisse. Ni transaction ni recalcul."""
    for child, parent in _descendants(origin):
        relink(child, parent)


def changed(machining: DocumentObject, prop: str) -> None:
    """Propriété ``prop`` de ``machining`` changée. Lien changé dans l'éditeur de propriétés ou par
    un script : ses enfants suivent. Lien vers l'original revenu par une annulation : paramètres de
    nouveau en lecture seule (FreeCAD n'annule pas les modes d'édition)."""
    if prop == PROPERTY:
        if origin_of(machining) is not None:
            _lock(machining)
    elif prop in _LINKS and not restoring_or_undoing(machining):
        relink_children(machining)


def remove_with_children(machining: DocumentObject) -> None:
    """Supprime ``machining`` et ses enfants (la pièce usinée part avec le dernier usinage)."""
    remove_children(machining)
    remove_machining(machining)


def remove_children(origin: DocumentObject) -> None:
    """Supprime les enfants de ``origin``, à tous les niveaux. Ni transaction ni recalcul."""
    for child, _parent in reversed(_descendants(origin)):
        remove_machining(child)


# --- Dissociation -----------------------------------------------------------------------------


def unlink_machining(child: DocumentObject) -> DocumentObject | None:
    """Dissocie l'usinage enfant ``child`` : expressions retirées (valeurs gardées), lien retiré,
    paramètres de nouveau modifiables. L'esquisse d'une découpe, placée par rapport à la pièce
    d'origine, est recopiée au même endroit de sa propre pièce : renvoie cette copie, ``None`` sans
    esquisse. Sans effet sur un autre usinage."""
    origin = origin_of(child)
    if origin is None:
        return None
    sketch = _own_sketch(child)
    for path, text in expressions_of(child).items():
        if path in PROPERTY_NAMES and text.startswith(f"{origin.Name}."):
            child.setExpression(path, None)
    setattr(child, PROPERTY, None)  # sinon FreeCAD garde le lien retour (faux cycle)
    child.removeProperty(PROPERTY)
    schema.apply_editor_modes(child, PROPERTIES)
    relink_children(child)  # ses propres copies lisent désormais son esquisse, sur sa pièce
    return sketch


def _own_sketch(child: DocumentObject) -> DocumentObject | None:
    sketch, host = sketch_of(child), sketch_host(child)
    if sketch is None or host is None or child.Part is None:
        return None
    copy = copy_sketch_to(sketch, host, child.Part)
    set_sketch(child, copy)
    return copy


def unlink_part_machinings(part: DocumentObject) -> None:
    """Dissocie les usinages enfants de la copie ``part`` (copie dissociée)."""
    for item in machinings_of(part):
        unlink_machining(item)


def restored(machining: DocumentObject) -> None:
    """Usinage rouvert : les paramètres d'un enfant redeviennent en lecture seule (les modes du
    schéma les ont rendus modifiables)."""
    if origin_of(machining) is not None:
        _lock(machining)
