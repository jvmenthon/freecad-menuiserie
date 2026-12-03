# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conflits et actions de la réparation des assemblages (ADR 0074, spécification « Réparer les
assemblages », § 4.7) : le code de raison du résolveur devient une cause, une phrase traduite et des
solutions proposées ; les actions du résolveur deviennent des phrases par axe.
"""

from __future__ import annotations

from collections.abc import Iterable

from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair_blocks import block_cause, has_user_expression
from freecad.menuiserie.features.joint_repair_graph import Group
from freecad.menuiserie.features.joint_repair_model import (
    ActionKind,
    Cause,
    Compensation,
    RepairAction,
    RepairConflict,
    conflict_of,
)
from freecad.menuiserie.features.joint_repair_text import (
    action_text,
    cause_text,
    fixed_text,
    stuck_text,
)
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.features.thickness_common import SIZE_PROPS
from freecad.menuiserie.kit.resolve import (
    ABOVE_MAX,
    BELOW_MIN,
    BLOCKED,
    NOT_POSITIVE,
    Conflict,
    Move,
    Resize,
)

__all__ = ["actions_of", "classified", "writable"]

_BOUNDS_REASONS = frozenset({ABOVE_MAX, BELOW_MIN, NOT_POSITIVE})


def classified(group: Group, conflicts: Iterable[Conflict]) -> list[RepairConflict]:
    """Conflits du résolveur de ``group``, avec leur cause, leur phrase et leurs solutions."""
    return [_classify(group, conflict) for conflict in conflicts]


def writable(
    group: Group, steps: Iterable[Move | Resize], conflicts: Iterable[Conflict]
) -> tuple[Move | Resize, ...]:
    """``steps`` sans ce qu'une pièce bloquée ne peut pas recevoir : le déplacement d'une pièce
    dont le ``Placement`` suit une expression, tout pour une copie sans famille ou un membre d'un
    ensemble non libéré (le conflit est listé ; les autres pièces suivent quand même). Les copies
    d'une famille ne sont pas écrites : elles suivent leur source par leurs expressions."""
    parts = {part.Name: part for part in group.parts}
    moves_only: set[str] = set()
    everything: set[str] = set(group.family.silent)
    followed: dict[str, set[int]] = {}  # axes bloqués par « Suivre le redimensionnement »
    for conflict in conflicts:
        if conflict.reason_code != BLOCKED:
            continue
        piece = _piece_of(conflict)
        if conflict.subject in group.family.followed:
            followed.setdefault(piece, set()).add(_axis_of(conflict))
            continue
        cause = block_cause(parts[piece], group.free)
        (moves_only if cause is Cause.EXPRESSION else everything).add(piece)
    kept: list[Move | Resize] = []
    for step in steps:
        if step.piece in everything or (isinstance(step, Move) and step.piece in moves_only):
            continue
        allowed = _without_axes(step, followed.get(step.piece, set()))
        if allowed is not None:
            kept.append(allowed)
    return tuple(kept)


def _without_axes(step: Move | Resize, axes: set[int]) -> Move | Resize | None:
    """``step`` sans ses composantes sur ``axes`` (axes bloqués d'une famille qui suit le
    redimensionnement, jusqu'au choix « Décocher » et à une nouvelle résolution) ; ``None`` s'il
    ne reste rien."""
    if not axes:
        return step
    if isinstance(step, Resize):
        return None if step.axis in axes else step
    vector = tuple(0.0 if axis in axes else value for axis, value in enumerate(step.vector))
    return Move(step.piece, (vector[0], vector[1], vector[2])) if any(vector) else None


def _piece_of(conflict: Conflict) -> str:
    """Pièce en cause d'un conflit du résolveur (toujours renseignée par lui)."""
    if conflict.piece is None:
        raise ValueError(f"Conflit sans pièce : {conflict.subject}")
    return conflict.piece


def _axis_of(conflict: Conflict) -> int:
    """Axe d'un conflit du résolveur (toujours renseigné par lui : un conflit sans axe n'est
    jamais pris pour un conflit sur X)."""
    if conflict.axis is None:
        raise ValueError(f"Conflit sans axe : {conflict.subject}")
    return conflict.axis


def _classify(group: Group, conflict: Conflict) -> RepairConflict:
    subject, reason = conflict.subject, conflict.reason_code
    parts = {part.Name: part for part in group.parts}
    if reason in _BOUNDS_REASONS:
        piece = _piece_of(conflict)
        text = cause_text(Cause.BOUNDS, parts[piece], _axis_of(conflict))
        return conflict_of(Cause.BOUNDS, subject, text, (piece,), _joints_of(group, {piece}))
    family = _family_conflict(group, parts, conflict)
    if family is not None:
        return family
    joint = group.link_joints.get(subject) if reason != BLOCKED else None
    involved = _involved(group, _piece_of(conflict), joint)
    for part in involved:
        cause = _cause_of(part, group)
        if cause is not None:
            names = (part.Name,)
            return conflict_of(cause, subject, cause_text(cause, part), names, _joints(joint))
    names = tuple(part.Name for part in involved)
    if joint is not None:
        text = stuck_text(_joint_named(group, joint))
        return conflict_of(Cause.JOINT, subject, text, names, (joint,))
    joints = _joints_of(group, set(names))
    return conflict_of(Cause.JOINT, subject, fixed_text(involved[0]), names, joints)


def _family_conflict(
    group: Group, parts: dict[str, DocumentObject], conflict: Conflict
) -> RepairConflict | None:
    """Conflit d'une famille de répétition : axe bloqué sous « Suivre le redimensionnement »
    (solution « Décocher »), ou lien entre une copie et sa source (solution « Dissocier »)."""
    subject = conflict.subject
    if conflict.reason_code == BLOCKED and subject in group.family.followed:
        cause, name = Cause.FOLLOW, _piece_of(conflict)
    elif subject in group.family.owners:
        cause, name = Cause.COPY, group.family.owners[subject]
    else:
        return None
    return conflict_of(
        cause, subject, cause_text(cause, parts[name]), (name,), _joints_of(group, {name})
    )


def _joints(name: str | None) -> tuple[str, ...]:
    return () if name is None else (name,)


def _joint_named(group: Group, name: str) -> DocumentObject:
    """Assemblage du groupe nommé ``name``."""
    return next(obj for obj in group.joints if obj.Name == name)


def _involved(group: Group, piece: str, joint: str | None) -> list[DocumentObject]:
    """Pièces en cause : les deux pièces de l'assemblage du lien, sinon ``piece``."""
    if joint is not None:
        found = _joint_named(group, joint)
        return sorted({found.HostPart, found.GuestPart}, key=lambda part: part.Name)
    return [part for part in group.parts if part.Name == piece]


def _joints_of(group: Group, pieces: set[str]) -> tuple[str, ...]:
    """Assemblages du groupe qui touchent l'une des pièces ``pieces``."""
    return tuple(
        joint.Name for joint in group.joints if {joint.HostPart.Name, joint.GuestPart.Name} & pieces
    )


def _cause_of(part: DocumentObject, group: Group) -> Cause | None:
    """Ce qui empêche ``part`` de suivre : copie sans famille, membre d'un ensemble non libéré,
    expression, ou autre pièce en bois (dont les cotes sont celles du dessin) ; ``None`` si rien
    de tel."""
    cause = block_cause(part, group.free)
    if cause is not None:
        return cause
    if is_shaped_part(part) and part.Name not in group.drawn:
        return Cause.OTHER_SHAPED
    if any(has_user_expression(part, prop) for prop in SIZE_PROPS):
        return Cause.EXPRESSION
    return None


def actions_of(
    group_steps: Iterable[Move | Resize], compensations: Iterable[Compensation], group: Group
) -> tuple[RepairAction, ...]:
    """Actions proposées, par pièce et par axe du repère de résolution : compensation des pièces
    modifiées, puis déplacements et allongements."""
    found: list[RepairAction] = []
    parts = {part.Name: part for part in group.parts}
    for compensation in compensations:
        name, turn = compensation.part.Name, compensation.turn
        for local, value in enumerate(compensation.vector):
            if abs(value) > CONTACT_TOLERANCE_MM:
                amount = turn.axes[local].sign * value
                axis = turn.global_axis(local)
                text = action_text(ActionKind.COMPENSATE, compensation.part, axis, amount)
                found.append(RepairAction(ActionKind.COMPENSATE, name, axis, amount, text))
    for step in group_steps:
        found.extend(_step_actions(step, parts[step.piece]))
    return tuple(found)


def _step_actions(step: Move | Resize, part: DocumentObject) -> list[RepairAction]:
    if isinstance(step, Resize):
        text = action_text(ActionKind.RESIZE, part, step.axis, step.delta)
        return [RepairAction(ActionKind.RESIZE, part.Name, step.axis, step.delta, text)]
    return [
        RepairAction(
            ActionKind.MOVE, part.Name, axis, value, action_text(ActionKind.MOVE, part, axis, value)
        )
        for axis, value in enumerate(step.vector)
        if abs(value) > CONTACT_TOLERANCE_MM
    ]
