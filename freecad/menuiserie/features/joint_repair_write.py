# SPDX-License-Identifier: LGPL-2.1-or-later
"""Écriture de la réparation des assemblages (ADR 0074, spécification « Réparer les assemblages »,
§ 4.8) : liaisons des ensembles mises de côté, compensation des pièces modifiées, déplacements et
allongements dans le repère du conteneur de chaque pièce, boîtes recalées et membres reliés,
répétitions mises à jour, solutions choisies, transaction. Aucune réaction d'``onChanged`` ; le
recalcul se fait dans la transaction ouverte.
"""

from __future__ import annotations

import traceback
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass, field

import FreeCAD as App

from freecad.menuiserie.core.thickness_side import Extension
from freecad.menuiserie.features.drag_joints import remove_joints
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import ancestors, furniture_of
from freecad.menuiserie.features.furniture_container import is_std_part
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_blocks import user_expressions
from freecad.menuiserie.features.joint_repair_model import (
    Compensation,
    GroupPlan,
    Permutation,
    RepairConflict,
    RepairPlan,
    SolutionKind,
)
from freecad.menuiserie.features.joint_repair_repeat import (
    dissociate_copies,
    uncheck_follow_of,
    update_repeats,
)
from freecad.menuiserie.features.joints.frames import direction_in_frame_of, touch_framed_joints
from freecad.menuiserie.features.thickness_common import (
    PLACEMENT,
    SIZE_PROPS,
    extend_part,
    is_alive,
    shift_part,
)
from freecad.menuiserie.features.thickness_member import FurnitureFreedom
from freecad.menuiserie.kit.resolve import Move, Resize

__all__ = [
    "Written",
    "apply_solutions",
    "released_furnitures",
    "transaction",
    "write_group",
    "write_plan",
]


def transaction(doc: App.Document, title: str, *, own: bool) -> AbstractContextManager[None]:
    """Transaction ``title`` (gabarit à traduire) : ouverte ici, validée à la fin ou abandonnée si
    une erreur survient, quand ``own`` ; sinon c'est celle de l'appelant, rien n'est ouvert."""
    return _own_transaction(doc, title) if own else nullcontext()


@contextmanager
def _own_transaction(doc: App.Document, title: str) -> Iterator[None]:
    doc.openTransaction(translated(title))
    try:
        yield
    except BaseException:
        try:
            doc.abortTransaction()
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())  # l'erreur d'origine prime
        raise
    doc.commitTransaction()


def write_group(group: GroupPlan) -> None:
    """Écrit les compensations des pièces modifiées, puis les déplacements et allongements."""
    for compensation in group.compensations:
        _compensate(compensation)
    frame = group.frame
    parts = {part.Name: part for part in group.parts}
    moved = {step.piece: step for step in group.steps if isinstance(step, Move)}
    resizes = [step for step in group.steps if isinstance(step, Resize)]
    for name in sorted({*moved, *(step.piece for step in resizes)}):
        part = parts[name]
        if name in moved:
            _move(frame, part, moved[name])
    for step in resizes:
        _resize(parts[step.piece], group.permutations[step.piece], step)


def _compensate(compensation: Compensation) -> None:
    """``Placement`` de la pièce modifiée déplacé de ``Δ⁻`` (dans son repère)."""
    part = compensation.part
    vector = App.Vector(*compensation.vector)
    shift_part(part, part.Placement.Rotation.multVec(vector))


def _move(frame: DocumentObject, part: DocumentObject, step: Move) -> None:
    """Translation ``step`` (repère de résolution) ramenée dans le repère de la pièce."""
    in_frame = frame.Placement.Rotation.multVec(App.Vector(*step.vector))
    shift_part(part, direction_in_frame_of(in_frame, frame, part))


def _resize(part: DocumentObject, turn: Permutation | None, step: Resize) -> None:
    """Allonge (ou raccourcit) la cote locale qui va dans le sens de l'axe ``step.axis``, par le
    bout haut du repère de résolution : bout de fin de la pièce si son axe va dans le même sens,
    bout de début sinon (``Extension.origin_shift``)."""
    if turn is None or step.delta == 0.0:
        return
    local, sign = turn.local_of(step.axis)
    extend_part(part, Extension(local, sign > 0), step.delta)


def apply_solutions(
    doc: App.Document, conflicts: tuple[RepairConflict, ...], choices: Mapping[str, SolutionKind]
) -> bool:
    """Écrit les solutions choisies : retirer une expression, supprimer des assemblages, dissocier
    une répétition, décocher « Suivre le redimensionnement » ; vrai si le document a changé, donc
    si la résolution est à refaire. « Modifier son dessin » n'écrit rien (l'interface ferme le
    panneau) ; « Libérer aussi cet ensemble » : voir :func:`released_furnitures`."""
    changed = False
    for conflict in conflicts:
        solution = choices.get(conflict.subject, SolutionKind.LEAVE)
        parts = _alive(doc, conflict.parts)
        if solution is SolutionKind.REMOVE_EXPRESSION:
            changed = _remove_expressions(parts) or changed
        elif solution is SolutionKind.DELETE_JOINT:
            changed = _delete_joints(doc, conflict) or changed
        elif solution is SolutionKind.DISSOCIATE:
            changed = dissociate_copies(parts) or changed
        elif solution is SolutionKind.UNCHECK_FOLLOW:
            changed = uncheck_follow_of(parts) or changed
    return changed


def released_furnitures(
    doc: App.Document, conflicts: tuple[RepairConflict, ...], choices: Mapping[str, SolutionKind]
) -> frozenset[str]:
    """``Name`` des ensembles (et de leurs parents) que les solutions « Libérer aussi cet
    ensemble » choisies demandent de libérer : la résolution est à refaire avec eux."""
    found: set[str] = set()
    for conflict in conflicts:
        if choices.get(conflict.subject) is SolutionKind.RELEASE_FURNITURE:
            for part in _alive(doc, conflict.parts):
                owner = furniture_of(part)
                if owner is not None:
                    found.update(item.Name for item in (owner, *ancestors(owner)))
    return frozenset(found)


def _alive(doc: App.Document, names: tuple[str, ...]) -> list[DocumentObject]:
    """Objets du document nommés ``names`` qui existent encore."""
    return [obj for name in names if (obj := doc.getObject(name)) is not None]


def _remove_expressions(parts: list[DocumentObject]) -> bool:
    """Retire les expressions de position et de cotes que l'utilisateur a posées sur ``parts`` (la
    valeur reste) ; pas les liaisons d'un ensemble ni celles d'une copie."""
    found = False
    for part in parts:
        for path in user_expressions(part):
            if path.split(".")[0] in (PLACEMENT, *SIZE_PROPS):
                part.setExpression(path, None)
                found = True
    return found


def _delete_joints(doc: App.Document, conflict: RepairConflict) -> bool:
    """Supprime les assemblages du conflit, avec leurs pièces usinées devenues sans assemblage."""
    joints = [obj for name in conflict.joints if (obj := doc.getObject(name)) is not None]
    remove_joints(joints)
    return bool(joints)


@dataclass
class Written:
    """Ce que l'écriture d'un plan a produit : avertissements, assemblages recopiés créés."""

    notes: list[str] = field(default_factory=list)
    created: list[DocumentObject] = field(default_factory=list)


def write_plan(doc: App.Document, plan: RepairPlan) -> Written:
    """Écrit les groupes de ``plan`` (spécification § 4.8, étapes 1 à 6) : liaisons des ensembles
    mises de côté, compensations, déplacements et allongements, recalcul (les copies prennent leur
    place), boîtes recalées et membres reliés, ``touch_framed_joints`` des Std Parts recalés,
    assemblages des répétitions remis à jour, recalcul. ``ValueError`` traduite si un ensemble
    ne peut pas être relié : les liaisons sont rendues, l'appelant abandonne sa transaction."""
    done = Written()
    freedom = FurnitureFreedom(plan.furnitures)
    try:
        for group in plan.groups:
            write_group(group)
        doc.recompute()
        placements = _std_placements(doc)
        done.notes.extend(freedom.finish())
        _touch_moved(placements)
        created, messages = update_repeats(plan.repeats)
        done.created.extend(created)
        done.notes.extend(messages)
        doc.recompute()
    except BaseException:
        freedom.cancel()
        raise
    return done


def _std_placements(doc: App.Document) -> dict[str, tuple[DocumentObject, App.Placement]]:
    return {
        obj.Name: (obj, App.Placement(obj.Placement)) for obj in doc.Objects if is_std_part(obj)
    }


def _touch_moved(before: dict[str, tuple[DocumentObject, App.Placement]]) -> None:
    """Assemblages entre conteneurs touchés pour chaque Std Part dont le ``Placement`` a changé au
    recalage des boîtes (le résolveur ne déplace jamais un Std Part directement)."""
    for part, placement in before.values():
        if is_alive(part) and not part.Placement.isSame(placement, 1e-9):
            touch_framed_joints(part)
