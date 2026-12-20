# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparer les assemblages après la modification d'une pièce en bois (ADR 0074, spécification
« Réparer les assemblages », § 4 et 7).

:func:`plan_repair` lit le document et propose les actions et les conflits, **sans rien écrire**.
:func:`apply_repair` les écrit dans une transaction « Réparer les assemblages » (ou celle de
l'appelant) : solutions choisies, compensation des pièces modifiées, déplacements et allongements,
recalcul **dans la transaction**, contrôle de chaque assemblage du groupe, puis référence des
pièces modifiées mise à l'état courant. :func:`accept_drawing` est « Laisser en l'état ».

Les ensembles qui ont un membre dans le groupe (et leurs parents) sont libérés puis reliés, boîtes
recalées (ADR 0065) ; les copies d'une répétition à pas fixe suivent leur source et leurs
assemblages recopiés sont remis à jour (lot RA-d). Aucun import de ``FreeCADGui``.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

import FreeCAD as App

from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM
from freecad.menuiserie.core.part_model import MAX_DIMENSION_MM, MIN_DIMENSION_MM
from freecad.menuiserie.features.drawn_bounds_store import read_bounds
from freecad.menuiserie.features.drawn_reference import (
    DRAWN_BOUNDS,
    accept_reference,
    has_stale_axes,
    is_modified,
    is_settled,
    realign_reference,
    reference_owner,
    reference_owners,
    reference_state,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_conflicts import actions_of, classified, writable
from freecad.menuiserie.features.joint_repair_graph import Group, build_groups, pending_parts
from freecad.menuiserie.features.joint_repair_model import (
    Cause,
    GroupPlan,
    RepairConflict,
    RepairOutcome,
    RepairPlan,
    SolutionKind,
    conflict_of,
)
from freecad.menuiserie.features.joint_repair_repeat import overlaps
from freecad.menuiserie.features.joint_repair_skip import (
    ActionKey,
    checked_keys,
    without_actions,
)
from freecad.menuiserie.features.joint_repair_text import (
    ACCEPT_TRANSACTION,
    INITIALIZE_TRANSACTION,
    REPAIR_TRANSACTION,
    SEVERAL_DOCUMENTS,
    choice_text,
    joint_text,
    stale_text,
)
from freecad.menuiserie.features.joint_repair_write import (
    apply_solutions,
    released_furnitures,
    transaction,
    write_plan,
)
from freecad.menuiserie.features.joints.feasible import plan_error
from freecad.menuiserie.features.repeat import is_copy
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.kit.resolve import LoopPolicy, solve

__all__ = [
    "accept_drawing",
    "apply_repair",
    "apply_without_panel",
    "plan_repair",
    "repair_parts",
    "settle_references",
    "shaped_parts_of",
]


def shaped_parts_of(doc: App.Document) -> list[DocumentObject]:
    """Pièces en bois de ``doc``, par ``Name``."""
    found = [obj for obj in doc.Objects if is_shaped_part(obj)]
    return sorted(found, key=lambda part: part.Name)


def settle_references(doc: App.Document) -> int:
    """Contrôle d'initialisation, sans proposition : la référence des pièces en bois réglées de
    ``doc`` (ni à recalculer, ni en cours de recalcul) est recalée si ``SourceAxes`` a changé, ou
    initialisée au dessin courant si elle est absente ou invalide (fichier ancien). Sans cela, un
    dessin modifié avant la première référence ne serait jamais vu comme modifié. Une transaction
    « Initialiser le dessin de référence », ouverte seulement s'il y a quelque chose à écrire ;
    renvoie le nombre de pièces écrites."""
    parts = [part for part in shaped_parts_of(doc) if is_settled(part) and not is_copy(part)]
    todo = [part for part in parts if _needs_reference(part)]
    if not todo:
        return 0
    written = 0
    with transaction(doc, INITIALIZE_TRANSACTION, own=True):
        for part in todo:
            if realign_reference(part) or accept_reference(part):
                written += 1
    return written


def _needs_reference(part: DocumentObject) -> bool:
    """Vrai si la référence de ``part`` est à recaler, ou absente alors que son dessin est connu."""
    if has_stale_axes(part):
        return True
    return reference_state(part) is None and read_bounds(part, DRAWN_BOUNDS) is not None


def plan_repair(
    parts: Iterable[DocumentObject],
    policy: LoopPolicy | None = None,
    released: Collection[str] = (),
) -> RepairPlan:
    """Réparation des assemblages des pièces en bois modifiées parmi ``parts`` (ou dont une copie
    l'est), sans rien écrire : actions, conflits avec leur raison traduite et leurs solutions
    proposées, et besoin de choisir la règle de boucle (``policy`` : ``None`` tant qu'elle n'est
    pas choisie). Une pièce modifiée sans assemblage ne reçoit que sa compensation. Les pièces
    doivent être d'un seul document (``ValueError`` traduite sinon : la réparation tient en une
    transaction et un recalcul de ce document). ``released`` :
    ``Name`` des ensembles que l'utilisateur a choisi de libérer (copie, ou piloté par une
    formule : sinon leurs membres restent bloqués)."""
    items = list(parts)
    if len({part.Document.Name for part in items}) > 1:
        raise ValueError(translated(SEVERAL_DOCUMENTS))
    groups = tuple(_plan_group(group, policy) for group in build_groups(items, released))
    return RepairPlan(groups, policy, tuple(pending_parts(items)), frozenset(released))


def _plan_group(group: Group, policy: LoopPolicy | None) -> GroupPlan:
    solution = solve(
        group.problem,
        policy,
        tolerance=CONTACT_TOLERANCE_MM,
        min_size=MIN_DIMENSION_MM,
        max_size=MAX_DIMENSION_MM,
    )
    # Le résolveur rend aussi le Move et le Resize des pièces modifiées : c'est leur dessin, déjà
    # écrit (compensation à part) ; une pièce modifiée non d'équerre n'est pas compensée.
    squared = {m.part.Name for m in group.modified if group.permutations[m.part.Name] is not None}
    steps = tuple(step for step in solution.actions if step.piece not in squared)
    steps = writable(group, steps, solution.conflicts)
    conflicts = (*group.conflicts, *classified(group, solution.conflicts))
    return GroupPlan(
        frame=group.frame,
        modified=group.modified,
        parts=group.parts,
        joints=group.joints,
        steps=steps,
        compensations=group.compensations,
        actions=actions_of(steps, group.compensations, group),
        conflicts=conflicts,
        notes=group.notes,
        choice_required=solution.choice_required,
        permutations=group.permutations,
        furnitures=group.furnitures,
        repeats=tuple({family.repeat.Name: family.repeat for family in group.families}.values()),
        spacing=tuple(group.family.spacing),
    )


def apply_repair(
    plan: RepairPlan,
    choices: Mapping[str, SolutionKind] | None = None,
    *,
    transaction_open: bool = False,
    skipped: Collection[ActionKey] = (),
) -> RepairOutcome:
    """Écrit ``plan`` dans le document, en une seule transaction « Réparer les assemblages »
    (``transaction_open`` : c'est celle de l'appelant, qui la valide ou l'abandonne). ``choices``
    donne la solution choisie par conflit (clé : ``RepairConflict.subject``, défaut « laisser
    défait » ; « Modifier son dessin » n'écrit rien, l'interface ferme alors le panneau).
    ``skipped`` : clés des actions que l'utilisateur a décochées (:func:`.action_key`), non
    écrites ; ce qu'elles devaient réparer reste défait (conflit du contrôle). Le résultat donne
    toutes les actions proposées, écrites ou non.

    Ordre : solutions choisies (le plan est alors refait), liaisons des ensembles libérés mises de
    côté, compensation des pièces modifiées, déplacements et allongements sans réaction
    d'``onChanged``, recalcul dans la transaction, boîtes recalées et membres reliés, Std Parts
    recalés, assemblages des répétitions remis à jour, recalcul, contrôle de chaque assemblage de
    chaque groupe (impossible : conflit, solution « Supprimer l'assemblage ») et des pas gardés
    (copies qui se chevauchent), référence des pièces modifiées mise à l'état courant.
    ``ValueError`` traduite, avant toute écriture, si une règle de boucle est à choisir ; pendant
    l'écriture, si un ensemble ne peut pas être relié : la transaction est alors abandonnée (celle
    de l'appelant : il doit l'abandonner) et la raison est dans le message. ``TypeError``, avant
    toute écriture, si ``skipped`` n'est pas une collection de clés."""
    wanted = dict(choices or {})
    skipped = checked_keys(skipped)  # TypeError avant toute écriture
    _check(plan)
    current = _current(plan)
    doc = None if current is None else _document_of(current)
    if current is None or doc is None:
        return RepairOutcome((), (), (), False, False)
    plan = current
    with transaction(doc, REPAIR_TRANSACTION, own=not transaction_open):
        released = released_furnitures(doc, plan.conflicts, wanted)
        if apply_solutions(doc, plan.conflicts, wanted) or released:
            doc.recompute()  # copies et assemblages à leur place avant de refaire le plan
            plan = plan_repair(
                [*plan.modified, *plan.pending], plan.policy, plan.released | released
            )
            _check(plan)
        done = write_plan(doc, without_actions(plan, skipped))
        failed = [item for group in plan.groups for item in _control(group)]
        failed += overlaps(spacing for group in plan.groups for spacing in group.spacing)
        for part in sorted({*plan.modified, *plan.pending}, key=lambda item: item.Name):
            accept_reference(reference_owner(part))
    notes = (*plan.notes, *done.notes)
    return RepairOutcome(
        plan.actions, (*plan.conflicts, *failed), notes, False, True, tuple(done.created)
    )


class _DeclinedError(Exception):
    """Interne : le contrôle a trouvé un conflit, la transaction sans panneau est abandonnée."""


def apply_without_panel(plan: RepairPlan) -> RepairOutcome | None:
    """Écrit sans panneau un ``plan`` qui n'a rien à demander (:func:`.compensation_only`), en une
    transaction « Réparer les assemblages ». Le contrôle des assemblages n'est connu qu'après
    l'écriture : si un assemblage devient impossible (par exemple des tourillons qui ne tiennent
    plus sur un bout raccourci), la transaction est abandonnée, rien n'est écrit et ``None`` est
    rendu : l'appelant ouvre le panneau, qui montre le conflit et sa solution (spécification
    § 4.8, U9 et U16 ; ADR 0074). Une erreur abandonne aussi la transaction avant d'être
    propagée. Un plan sans pièce n'écrit rien."""
    doc = _document_of(plan)
    if doc is None:
        return RepairOutcome((), (), (), False, False)
    try:
        with transaction(doc, REPAIR_TRANSACTION, own=True):
            outcome = apply_repair(plan, transaction_open=True)
            if outcome.conflicts:
                raise _DeclinedError
    except _DeclinedError:
        doc.recompute()  # pièces usinées et assemblages remis à l'état d'avant l'écriture
        return None
    return outcome


def _current(plan: RepairPlan) -> RepairPlan | None:
    """``plan`` s'il est encore à jour ; refait sur les pièces encore modifiées si une partie est
    déjà écrite (plan rejoué) ; ``None`` s'il n'y a plus rien à faire. ``ValueError`` traduite si
    une pièce du plan a été supprimée."""
    try:
        still = [part for part in plan.modified if is_modified(part)]
        pending = pending_parts(plan.pending)
    except ReferenceError:  # objet supprimé depuis la proposition
        raise ValueError(stale_text()) from None
    if len(still) == len(plan.modified) and len(pending) == len(plan.pending):
        return plan
    if not still and not pending:
        return None
    replanned = plan_repair([*still, *pending], plan.policy, plan.released)
    _check(replanned)
    return replanned


def _check(plan: RepairPlan) -> None:
    """``ValueError`` traduite si ``plan`` demande une règle de boucle."""
    if plan.choice_required:
        raise ValueError(choice_text())


def _document_of(plan: RepairPlan) -> App.Document | None:
    """Document du plan, ``None`` s'il n'y a rien à réparer ni à initialiser."""
    first = [*plan.modified, *plan.pending]
    return first[0].Document if first else None


def _control(group: GroupPlan) -> list[RepairConflict]:
    """Assemblages du groupe encore impossibles sur le document recalculé : conflits, avec la
    solution « Supprimer l'assemblage » ; le reste est gardé."""
    failed: list[RepairConflict] = []
    for joint in group.joints:
        pair = _pieces_of(joint)
        reason = None if pair is None else plan_error(joint, *pair)
        if pair is not None and reason is not None:
            names = (pair[0].Name, pair[1].Name)
            text = joint_text(joint, reason)
            failed.append(conflict_of(Cause.JOINT, joint.Name, text, names, (joint.Name,)))
    return failed


def _pieces_of(joint: DocumentObject) -> tuple[DocumentObject, DocumentObject] | None:
    """Pièces de ``joint``, ``None`` s'il a été supprimé (solution choisie) ou s'il en manque."""
    try:
        alive = joint.Document.getObject(joint.Name) is not None
        host, guest = joint.HostPart, joint.GuestPart
    except (ReferenceError, RuntimeError):
        return None
    return (host, guest) if alive and host is not None and guest is not None else None


def accept_drawing(parts: Iterable[DocumentObject], *, transaction_open: bool = False) -> int:
    """« Laisser en l'état » : prend le dessin actuel des pièces en bois modifiées (ou à
    initialiser) de ``parts`` pour référence, sans rien déplacer, dans une transaction « Accepter
    le dessin ». Les assemblages défaits restent en erreur. Renvoie le nombre de pièces
    acceptées."""
    chosen = reference_owners(parts, include_pending=True)
    if not chosen:
        return 0
    with transaction(chosen[0].Document, ACCEPT_TRANSACTION, own=not transaction_open):
        for owner in chosen:
            accept_reference(owner)
    return len(chosen)


def repair_parts(
    parts: Iterable[DocumentObject] | None,
    policy: LoopPolicy | None = None,
    *,
    apply: bool = False,
    skipped: Collection[ActionKey] = (),
) -> RepairOutcome:
    """Planifie (et si ``apply``, écrit) la réparation de ``parts`` ; toutes les pièces en bois
    du document actif si ``parts`` est ``None``. Si une règle de boucle est à choisir (``policy``
    absente), rien n'est écrit et ``choice_required`` est vrai. ``skipped`` : actions non écrites
    (:func:`apply_repair`)."""
    if parts is None:
        doc = App.ActiveDocument
        parts = [] if doc is None else shaped_parts_of(doc)
    plan = plan_repair(parts, policy)
    if apply and not plan.choice_required:
        return apply_repair(plan, skipped=skipped)
    return RepairOutcome(plan.actions, plan.conflicts, plan.notes, plan.choice_required, False)
