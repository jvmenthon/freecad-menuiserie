# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lecture du document vers le problème du résolveur (ADR 0074, spécification « Réparer les
assemblages », § 4.3, 4.4 et 4.6) : rien n'est écrit.

Un **groupe** est la composante connexe des pièces liées par des assemblages à au moins une pièce
en bois modifiée. Le repère de résolution est celui de la première pièce modifiée (par ``Name``) ;
chaque pièce d'équerre avec lui y est rapportée par une permutation signée de ses axes, les autres
sont soudées à leurs partenaires. Les rigidités, les blocages (position par expression, membre
d'ensemble, copie de répétition) et les écarts imposés par le dessin des pièces modifiées s'y
ajoutent.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM, Axis
from freecad.menuiserie.features.drawn_bounds_store import read_bounds
from freecad.menuiserie.features.drawn_reference import (
    DRAWN_BOUNDS,
    reference_owner,
    reference_state,
)
from freecad.menuiserie.features.freecad_types import (
    DocumentObject,
    has_expression,
    placement_expression,
)
from freecad.menuiserie.features.furniture import furniture_of
from freecad.menuiserie.features.joint_repair_geometry import joint_links, permutation_of
from freecad.menuiserie.features.joint_repair_model import (
    Cause,
    Compensation,
    Modified,
    Permutation,
    RepairConflict,
    conflict_of,
)
from freecad.menuiserie.features.joint_repair_text import (
    cause_text,
    no_joint_note,
    not_square_text,
    stays_note,
)
from freecad.menuiserie.features.repeat import is_copy
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.features.thickness_common import (
    SIZE_PROPS,
    attached,
    joints_of,
    size_state,
)
from freecad.menuiserie.features.wood_part import is_wood_part
from freecad.menuiserie.kit.resolve import (
    Block,
    FaceLink,
    Imposed,
    Piece,
    Problem,
    Rigidity,
    Weld,
)

__all__ = ["Group", "block_cause", "build_groups", "pending_parts"]

_THICKNESS = 2  # axe local de l'épaisseur : le brut ne s'étire pas dans ce sens


@dataclass(frozen=True)
class Group:
    """Problème d'un groupe et ce qu'il faut pour l'écrire : repère, pièces modifiées, pièces,
    assemblages, permutations, ``Problem`` du résolveur, assemblage qui porte chaque lien (par son
    nom lisible), compensations, conflits et remarques trouvés à la lecture."""

    frame: DocumentObject
    modified: tuple[Modified, ...]
    parts: tuple[DocumentObject, ...]
    joints: tuple[DocumentObject, ...]
    permutations: dict[str, Permutation | None]
    problem: Problem
    link_joints: dict[str, str]
    compensations: tuple[Compensation, ...]
    conflicts: tuple[RepairConflict, ...]
    notes: tuple[str, ...]


def block_cause(part: DocumentObject) -> Cause | None:
    """Pourquoi ``part`` ne peut pas être déplacée par l'atelier, ``None`` si elle le peut :
    copie de répétition, membre d'ensemble, ``Placement`` piloté par une expression."""
    if is_copy(part):
        return Cause.COPY
    if furniture_of(part) is not None:
        return Cause.MEMBER
    if placement_expression(part) is not None:
        return Cause.EXPRESSION
    return None


def pending_parts(parts: Iterable[DocumentObject]) -> list[DocumentObject]:
    """Pièces en bois (hors copies) dont la référence est absente ou invalide : à initialiser à
    l'état courant, sans proposition."""
    found = {p.Name: p for p in parts if is_shaped_part(p) and not is_copy(p)}
    return [found[name] for name in sorted(found) if reference_state(found[name]) is None]


def _modified_owners(parts: Iterable[DocumentObject]) -> list[DocumentObject]:
    """Pièces qui portent une référence modifiée (la source d'une copie liée), par ``Name``."""
    owners = {}
    for part in parts:
        if not is_shaped_part(part):
            continue
        owner = reference_owner(part)
        state = reference_state(owner)
        if state is not None and state.modified(CONTACT_TOLERANCE_MM):
            owners[(owner.Document.Name, owner.Name)] = owner
    return [owners[key] for key in sorted(owners)]


def _read_modified(part: DocumentObject) -> Modified | None:
    """Écarts, cotes d'avant et mobilité de ``part``, ``None`` si elle n'est pas modifiée."""
    state = reference_state(part)
    drawn = read_bounds(part, DRAWN_BOUNDS)
    if state is None or drawn is None or not state.modified(CONTACT_TOLERANCE_MM):
        return None
    old = tuple(
        drawn.high[k] - drawn.low[k] - (axis.high - axis.low) for k, axis in enumerate(state.axes)
    )
    return Modified(part, state, (old[0], old[1], old[2]), block_cause(part) is None)


def build_groups(parts: Iterable[DocumentObject]) -> list[Group]:
    """Groupes à réparer autour des pièces en bois modifiées de ``parts`` (ou de la source de
    leurs copies), dans l'ordre des ``Name``."""
    groups: list[Group] = []
    seen: set[tuple[str, str]] = set()
    owners = _modified_owners(parts)
    for owner in owners:
        if (owner.Document.Name, owner.Name) in seen:
            continue
        members = sorted(attached(owner), key=lambda part: part.Name)
        names = {part.Name for part in members}
        inside = [item for item in owners if item.Document == owner.Document and item.Name in names]
        seen.update((item.Document.Name, item.Name) for item in inside)
        groups.append(_group_of(members, inside))
    return groups


def _group_of(members: list[DocumentObject], modified_parts: list[DocumentObject]) -> Group:
    """Groupe des pièces ``members`` (par ``Name``) autour des pièces modifiées ``modified_parts``
    (non vide, par ``Name``)."""
    frame = modified_parts[0]
    permutations: dict[str, Permutation | None] = {}
    notes: list[str] = []
    usable: list[DocumentObject] = []
    for part in members:
        try:
            permutations[part.Name] = permutation_of(frame, part)
        except ValueError:
            continue  # pas une pièce de bois valide : ni elle ni ses assemblages
        usable.append(part)
    infos = {m.part.Name: m for part in modified_parts if (m := _read_modified(part))}
    conflicts = _copy_conflicts(modified_parts)
    conflicts += _not_square(frame, infos, permutations)
    joints = _joints_of(usable, permutations)
    links, welds, link_joints = _links_of(joints, permutations, infos, notes)
    imposed, compensations = _imposed(infos, permutations, notes)
    rigid, blocks = _rigidities_and_blocks(usable, permutations, infos)
    pieces = tuple(_piece(part, permutations[part.Name], infos) for part in usable)
    problem = Problem(pieces, tuple(links), tuple(welds), rigid, blocks, imposed)
    notes += _lonely_notes(infos, joints)
    return Group(
        frame,
        tuple(infos.values()),
        tuple(usable),
        tuple(joints),
        permutations,
        problem,
        link_joints,
        compensations,
        tuple(conflicts),
        tuple(notes),
    )


def _copy_conflicts(modified_parts: list[DocumentObject]) -> list[RepairConflict]:
    """Copies de répétition des pièces modifiées : elles suivent leur source, leurs assemblages
    ne sont pas réparés dans ce lot (conflit avec la solution « Dissocier »)."""
    found: list[RepairConflict] = []
    for owner in modified_parts:
        for copy in owner.Document.Objects:
            if is_copy(copy) and reference_owner(copy) == owner:
                text = cause_text(Cause.COPY, copy)
                found.append(conflict_of(Cause.COPY, copy.Name, text, (copy.Name,)))
    return found


def _not_square(
    frame: DocumentObject, infos: dict[str, Modified], permutations: dict[str, Permutation | None]
) -> list[RepairConflict]:
    """Pièces modifiées qui ne sont pas d'équerre avec le repère de résolution : conflit."""
    return [
        conflict_of(Cause.NOT_SQUARE, name, not_square_text(info.part, frame), (name,))
        for name, info in infos.items()
        if permutations.get(name, ...) is None
    ]


def _joints_of(
    parts: list[DocumentObject], permutations: dict[str, Permutation | None]
) -> list[DocumentObject]:
    """Assemblages entre deux pièces du groupe, par ``Name``."""
    found: dict[str, DocumentObject] = {}
    for part in parts:
        for joint in joints_of(part):
            host, guest = joint.HostPart, joint.GuestPart
            if host is None or guest is None or host == guest:
                continue
            if host.Name in permutations and guest.Name in permutations:
                found[joint.Name] = joint
    return [found[name] for name in sorted(found)]


def _links_of(
    joints: list[DocumentObject],
    permutations: dict[str, Permutation | None],
    infos: dict[str, Modified],
    notes: list[str],
) -> tuple[list[FaceLink], list[Weld], dict[str, str]]:
    """Liens et soudures des assemblages, et l'assemblage qui porte chacun (par son nom lisible)."""
    links: list[FaceLink] = []
    welds: list[Weld] = []
    owners: dict[str, str] = {}
    for joint in joints:
        host, guest = joint.HostPart, joint.GuestPart
        if permutations[host.Name] is None or permutations[guest.Name] is None:
            weld = Weld(host.Name, guest.Name)  # pièce en biais : soudée à son partenaire
            welds.append(weld)
            owners.update({weld.label(axis): joint.Name for axis in range(3)})
            continue
        try:
            found = joint_links(joint, permutations, infos)
        except ValueError as error:
            notes.append(str(error))
            continue
        links.extend(found)
        owners.update({link.label: joint.Name for link in found if not link.optional})
    return links, welds, owners


def _imposed(
    infos: dict[str, Modified], permutations: dict[str, Permutation | None], notes: list[str]
) -> tuple[tuple[Imposed, ...], tuple[Compensation, ...]]:
    """Écarts imposés par le dessin des pièces modifiées et compensations de leur ``Placement`` :
    les faces inchangées du dessin restent en place (``Δ⁻`` en bas, ``Δ⁺`` en haut) ; une pièce qui
    ne peut pas bouger garde son coin bas fixe (``0`` en bas, ``Δ⁺ - Δ⁻`` en haut)."""
    imposed: list[Imposed] = []
    compensations: list[Compensation] = []
    for name, info in infos.items():
        turn = permutations[name]
        if turn is None:
            continue
        lows = []
        for local, deltas in enumerate(info.deltas.axes):
            low, high = (
                (deltas.low, deltas.high) if info.compensable else (0.0, deltas.high - deltas.low)
            )
            lows.append(deltas.low if info.compensable else 0.0)
            sign = float(turn.axes[local].sign)
            imposed.append(Imposed(turn.face(name, Axis.of(local, -1)), sign * low))
            imposed.append(Imposed(turn.face(name, Axis.of(local, 1)), sign * high))
        if not info.compensable:
            notes.append(stays_note(info.part))
        elif any(abs(low) > CONTACT_TOLERANCE_MM for low in lows):
            compensations.append(Compensation(info.part, (lows[0], lows[1], lows[2])))
    return tuple(imposed), tuple(compensations)


def _rigidities_and_blocks(
    parts: list[DocumentObject],
    permutations: dict[str, Permutation | None],
    infos: dict[str, Modified],
) -> tuple[tuple[Rigidity, ...], tuple[Block, ...]]:
    """Rigidités et blocages des pièces non modifiées (voir spécification § 4.6)."""
    rigidities: list[Rigidity] = []
    blocks: list[Block] = []
    for part in parts:
        turn = permutations[part.Name]
        if part.Name in infos and turn is not None:
            continue  # ses écarts sont imposés par son dessin
        blocks.extend(_blocks(part, turn))
        if turn is not None:
            rigidities.extend(_rigidities(part, turn))
    return tuple(rigidities), tuple(blocks)


def _rigidities(part: DocumentObject, turn: Permutation) -> list[Rigidity]:
    """Pièce en bois : rigide sur ses trois axes. Pièce de bois : rigide en épaisseur et sur toute
    cote pilotée par une expression ; sa longueur et sa largeur libres sont facultativement
    rigides (règle « garder l'intérieur »)."""
    found = []
    for local in range(3):
        fixed = (
            not is_wood_part(part)
            or local == _THICKNESS
            or has_expression(part, SIZE_PROPS[local])
            or bool(getattr(part, "Locked", False))
        )
        found.append(Rigidity(part.Name, turn.global_axis(local), optional=not fixed))
    return found


def _blocks(part: DocumentObject, turn: Permutation | None) -> list[Block]:
    """Blocages : membre d'ensemble et copie, toutes faces ; ``Placement`` par expression, faces
    basses de la pièce."""
    cause = block_cause(part)
    if cause is None:
        return []
    if cause is not Cause.EXPRESSION or turn is None:
        return [Block(part.Name)]
    return [Block(part.Name, turn.face(part.Name, Axis.of(local, -1))) for local in range(3)]


def _piece(part: DocumentObject, turn: Permutation | None, infos: dict[str, Modified]) -> Piece:
    """Pièce du résolveur : cotes d'avant pour une pièce modifiée, rangées par axe du repère."""
    info = infos.get(part.Name)
    size = info.old_size if info is not None else size_state(part)
    return Piece(part.Name, size if turn is None else turn.sized(size))


def _lonely_notes(infos: dict[str, Modified], joints: list[DocumentObject]) -> list[str]:
    """Remarque pour chaque pièce modifiée sans assemblage dans le groupe : compensation seule."""
    linked = {joint.HostPart.Name for joint in joints} | {joint.GuestPart.Name for joint in joints}
    return [no_joint_note(info.part) for name, info in infos.items() if name not in linked]
