# SPDX-License-Identifier: LGPL-2.1-or-later
"""Écriture de la réparation des assemblages (ADR 0074, spécification « Réparer les assemblages »,
§ 4.8) : compensation des pièces modifiées, déplacements et allongements dans le repère du
conteneur de chaque pièce, solutions choisies, transaction. Aucune réaction d'``onChanged`` ; le
recalcul se fait dans la transaction ouverte.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext

import FreeCAD as App

from freecad.menuiserie.core.thickness_side import Extension
from freecad.menuiserie.features.drag_joints import remove_joints
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_model import (
    Compensation,
    GroupPlan,
    Permutation,
    RepairConflict,
    SolutionKind,
)
from freecad.menuiserie.features.joints.frames import direction_in_frame_of
from freecad.menuiserie.features.thickness_common import (
    PLACEMENT,
    SIZE_PROPS,
    extend_part,
    shift_part,
)
from freecad.menuiserie.kit.resolve import Move, Resize

__all__ = ["apply_solutions", "transaction", "write_group"]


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
        doc.abortTransaction()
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
    """Écrit les solutions choisies (retirer une expression, supprimer des assemblages) ; vrai si
    le document a changé, donc si la résolution est à refaire."""
    changed = False
    for conflict in conflicts:
        solution = choices.get(conflict.subject, SolutionKind.LEAVE)
        if solution is SolutionKind.REMOVE_EXPRESSION:
            changed = _remove_expressions(doc, conflict) or changed
        elif solution is SolutionKind.DELETE_JOINT:
            changed = _delete_joints(doc, conflict) or changed
    return changed


def _remove_expressions(doc: App.Document, conflict: RepairConflict) -> bool:
    """Retire les expressions de position et de cotes des pièces du conflit (la valeur reste)."""
    found = False
    for name in conflict.parts:
        part = doc.getObject(name)
        for path in expressions_of(part):
            if path.split(".")[0] in (PLACEMENT, *SIZE_PROPS):
                part.setExpression(path, None)
                found = True
    return found


def _delete_joints(doc: App.Document, conflict: RepairConflict) -> bool:
    """Supprime les assemblages du conflit, avec leurs pièces usinées devenues sans assemblage."""
    joints = [obj for name in conflict.joints if (obj := doc.getObject(name)) is not None]
    remove_joints(joints)
    return bool(joints)
