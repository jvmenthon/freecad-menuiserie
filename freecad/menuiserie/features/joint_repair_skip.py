# SPDX-License-Identifier: LGPL-2.1-or-later
"""Actions de réparation laissées de côté par l'utilisateur (jv, 2026-12-02, maquette B : une case
par action). Lecture seule : un plan sans ces actions, que :func:`.joint_repair.apply_repair`
écrit à la place du plan complet.

Une action est désignée par sa clé (nature, pièce, axe du repère de résolution) : un déplacement
perd sa composante sur cet axe, un allongement ou une compensation n'est pas écrit sur cet axe.
Rien n'est résolu à nouveau : ce que l'action laissée de côté devait réparer reste défait, et le
contrôle qui suit l'écriture le liste parmi les conflits.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import replace

from freecad.menuiserie.core.repair_model import ActionKind
from freecad.menuiserie.features.joint_repair_model import (
    Compensation,
    GroupPlan,
    RepairAction,
    RepairPlan,
)
from freecad.menuiserie.kit.resolve import Move, Resize

__all__ = ["ActionKey", "action_key", "checked_keys", "toggled_skips", "without_actions"]

ActionKey = tuple[str, str, int]  # (nature, ``Name`` de la pièce, axe du repère de résolution)


def action_key(action: RepairAction) -> ActionKey:
    """Clé de ``action`` : la même d'un aperçu à l'autre tant que la pièce et l'axe le sont."""
    return (action.kind.value, action.part, action.axis)


def _is_key(key: object) -> bool:
    return (
        isinstance(key, tuple)
        and len(key) == 3
        and isinstance(key[0], str)
        and isinstance(key[1], str)
        and isinstance(key[2], int)
        and not isinstance(key[2], bool)
    )


def checked_keys(skipped: Collection[ActionKey]) -> frozenset[ActionKey]:
    """``skipped`` en ensemble, ``TypeError`` si ce n'est pas une collection de clés
    :func:`action_key` (un texte seul, une clé mal formée…) : à vérifier avant toute écriture."""
    if isinstance(skipped, (str, bytes)) or not all(_is_key(key) for key in skipped):
        raise TypeError("skipped : collection de clés (nature, pièce, axe) attendue")
    return frozenset(skipped)


def toggled_skips(
    previous: Collection[ActionKey], rows: Iterable[tuple[ActionKey, bool]]
) -> set[ActionKey]:
    """Clés laissées de côté après un clic dans la liste des actions : ``rows`` donne la clé et
    l'état coché de chaque ligne. Une clé dont une ligne a changé d'état (par rapport à
    ``previous``) prend ce nouvel état, même si une autre ligne de même clé ne l'a pas suivi."""
    states: dict[ActionKey, set[bool]] = {}
    for key, checked in rows:
        states.setdefault(key, set()).add(checked)
    skipped = set(previous)
    for key, seen in states.items():
        was_checked = key not in previous
        if was_checked and False in seen:  # une ligne a été décochée
            skipped.add(key)
        elif not was_checked and True in seen:  # une ligne a été cochée
            skipped.discard(key)
    return skipped


def without_actions(plan: RepairPlan, skipped: Collection[ActionKey]) -> RepairPlan:
    """``plan`` sans les actions de ``skipped`` (``plan`` lui-même si rien n'est laissé)."""
    keys = checked_keys(skipped)
    if not keys:
        return plan
    return replace(plan, groups=tuple(_group_without(group, keys) for group in plan.groups))


def _group_without(group: GroupPlan, keys: frozenset[ActionKey]) -> GroupPlan:
    steps = tuple(kept for step in group.steps if (kept := _step_without(step, keys)) is not None)
    compensations = tuple(
        left for item in group.compensations if (left := _compensation_without(item, keys))
    )
    actions = tuple(action for action in group.actions if action_key(action) not in keys)
    return replace(group, steps=steps, compensations=compensations, actions=actions)


def _step_without(step: Move | Resize, keys: frozenset[ActionKey]) -> Move | Resize | None:
    if isinstance(step, Resize):
        return None if (ActionKind.RESIZE.value, step.piece, step.axis) in keys else step
    vector = [
        0.0 if (ActionKind.MOVE.value, step.piece, axis) in keys else value
        for axis, value in enumerate(step.vector)
    ]
    return Move(step.piece, (vector[0], vector[1], vector[2])) if any(vector) else None


def _compensation_without(item: Compensation, keys: frozenset[ActionKey]) -> Compensation | None:
    """Compensation sans ses composantes laissées (vecteur dans le repère de la pièce, clé dans
    celui de résolution : ``turn`` fait le passage)."""
    name = item.part.Name
    vector = [
        0.0 if (ActionKind.COMPENSATE.value, name, item.turn.global_axis(local)) in keys else v
        for local, v in enumerate(item.vector)
    ]
    if not any(vector):
        return None
    return replace(item, vector=(vector[0], vector[1], vector[2]))
