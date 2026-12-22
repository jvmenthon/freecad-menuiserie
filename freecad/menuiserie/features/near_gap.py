# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rapprocher deux pièces proches qui ne se touchent pas, avant de les assembler (ADR 0039).

:func:`closing_options` dit si deux pièces sont proches (écart de :data:`~.near_gap.NEAR_GAP_MM`
au plus, sur un seul axe) et ce qu'on peut faire : **déplacer** une pièce jusqu'au contact
(``MOVE``) ou **agrandir** une pièce jusqu'au contact (``GROW``). :func:`close_gap` l'exécute par
``features/part_drag`` (déplacement et poignée de taille de la souris) : un membre d'ensemble est
relié ensuite, une formule de l'utilisateur ou une cote qui ne se tire pas rend l'option
indisponible. La pièce qui bouge ou grandit est l'invitée, à défaut l'hôte. Aucun import de
``FreeCADGui`` ; la transaction est celle de l'appelant. :func:`closing_reshape` calcule le même
changement sans rien modifier (:class:`Reshape`, menu « Assembler… »).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.geometry import (
    ANGLE_TOLERANCE,
    PlacedBlock,
    RigidTransform,
    Vec3,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.magnet import THICKNESS_AXIS
from freecad.menuiserie.core.near_gap import NearGap, near_gap
from freecad.menuiserie.core.part_model import Dimensions
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.drag_joints import JointChoice
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.base import placed_blank
from freecad.menuiserie.features.machined_part import blank_of, machined_part_of
from freecad.menuiserie.features.part_drag import (
    begin_drag,
    drag_limits,
    end_drag,
    move_part,
    panel_steps,
    resize_part,
)
from freecad.menuiserie.features.thickness_common import SIZE_PROPS

__all__ = [
    "GROW",
    "MOVE",
    "Closing",
    "Reshape",
    "close_gap",
    "closing_options",
    "closing_reshape",
]

MOVE: Final = "move"
GROW: Final = "grow"

_UNAVAILABLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ces pièces ne peuvent pas être rapprochées de cette façon."
)


@dataclass(frozen=True)
class Closing:
    """Écart (mm) entre deux pièces proches et façons de le combler : ``MOVE`` et/ou ``GROW`` →
    nom de la pièce qui bouge ou grandit (vide si aucune ne le peut : cotes pilotées par des
    formules…). ``move_has_joints`` : la pièce qui se déplacerait porte déjà des assemblages, que
    le déplacement peut défaire (``agrandir`` garde sa face opposée en place)."""

    distance: float
    options: dict[str, str]
    move_has_joints: bool = False


@dataclass(frozen=True)
class Reshape:
    """Changement qu'un rapprochement fait à la brute ``piece``, dans le repère de celle-ci :
    origine décalée de ``shift``, cotes (L, l, e) augmentées de ``growth`` ; ``lowered`` : la face
    qui s'agrandit est celle du bas ; ``axis`` : cote qui grandit (0 à 2), ``None`` si la pièce
    se déplace."""

    piece: DocumentObject
    shift: Vec3
    growth: Vec3
    lowered: bool = False
    axis: int | None = None

    def applied(self, block: PlacedBlock) -> PlacedBlock:
        """``block`` (la brute ``piece``, dans un repère quelconque) après le changement."""
        size, added = block.dimensions, self.growth
        grown = Dimensions(size.length + added.x, size.width + added.y, size.thickness + added.z)
        offset = RigidTransform(RigidTransform.identity().rotation, self.shift)
        return replace(block, dimensions=grown, placement=block.placement.compose(offset))


def _gap_of(reference: DocumentObject, piece: DocumentObject) -> NearGap | None:
    """Écart de la brute ``piece`` à la brute ``reference`` (``None`` si pas proches)."""
    return near_gap(placed_blank(reference), placed_blank(piece, frame_of=reference))


def _move_delta(reference: DocumentObject, piece: DocumentObject, gap: NearGap) -> Vec3:
    """Déplacement (repère de ``piece``) qui amène ``piece`` au contact de ``reference``."""
    toward = [0.0, 0.0, 0.0]
    toward[gap.axis] = -gap.side * gap.distance
    world = reference.getGlobalPlacement().Rotation.multVec(App.Vector(*toward))
    local = piece.getGlobalPlacement().Rotation.inverted().multVec(world)
    return Vec3(local.x, local.y, local.z)


def _can_move(reference: DocumentObject, piece: DocumentObject, gap: NearGap) -> bool:
    delta = _move_delta(reference, piece, gap)
    fixed = drag_limits(piece).fixed_axes
    return not any(abs(delta.component(axis)) > ANGLE_TOLERANCE for axis in fixed)


def _can_grow(piece: DocumentObject, gap: NearGap) -> bool:
    if gap.b_axis not in drag_limits(piece).resizable_axes:
        return False
    # épaisseur d'un panneau : par crans standard, l'écart ne serait pas comblé exactement
    return gap.b_axis != THICKNESS_AXIS or not panel_steps(piece)


def _pieces(
    host: DocumentObject, guest: DocumentObject
) -> list[tuple[DocumentObject, DocumentObject]]:
    """(pièce qui agit, pièce de référence) : l'invitée d'abord, puis l'hôte."""
    blanks = blank_of(host), blank_of(guest)
    return [(blanks[1], blanks[0]), (blanks[0], blanks[1])]


def _actor(
    host: DocumentObject, guest: DocumentObject, how: str
) -> tuple[DocumentObject, DocumentObject, NearGap]:
    """(pièce, référence, écart) de la première pièce qui peut ``how`` ; ``ValueError``
    traduite si aucune."""
    for piece, reference in _pieces(host, guest):
        gap = _gap_of(reference, piece)
        if gap is None:
            break
        allowed = _can_move(reference, piece, gap) if how == MOVE else _can_grow(piece, gap)
        if allowed:
            return piece, reference, gap
    raise ValueError(translated(_UNAVAILABLE))


def closing_options(host: DocumentObject, guest: DocumentObject) -> Closing | None:
    """Écart et façons de le combler si ``host`` et ``guest`` (pièces brutes ou usinées) sont
    proches sans se toucher, ``None`` sinon (en contact, chevauchées, loin, en biais)."""
    first = _pieces(host, guest)[0]
    gap = _gap_of(first[1], first[0])
    if gap is None:
        return None
    options = {}
    has_joints = False
    for how in (MOVE, GROW):
        try:
            piece = _actor(host, guest, how)[0]
        except ValueError:
            continue
        options[how] = quoted_value(piece.Label)
        if how == MOVE:
            machined = machined_part_of(piece)
            has_joints = machined is not None and bool(machined.Joints)
    return Closing(gap.distance, options, has_joints)


def closing_reshape(host: DocumentObject, guest: DocumentObject, how: str) -> Reshape:
    """Changement que ferait :func:`close_gap`, sans rien modifier ; ``ValueError`` traduite si
    ``how`` n'est pas permis."""
    if how not in (MOVE, GROW):
        raise ValueError(translated(_UNAVAILABLE))
    piece, reference, gap = _actor(host, guest, how)
    if how == MOVE:
        return Reshape(piece, _move_delta(reference, piece, gap), Vec3(0.0, 0.0, 0.0))
    growth = Vec3.of([gap.distance if i == gap.b_axis else 0.0 for i in range(3)])
    shift = Vec3.of([-gap.distance if gap.b_low and i == gap.b_axis else 0.0 for i in range(3)])
    return Reshape(piece, shift, growth, gap.b_low, gap.b_axis)


def close_gap(
    host: DocumentObject, guest: DocumentObject, how: str, choose: JointChoice | None = None
) -> list[str]:
    """Comble l'écart entre ``host`` et ``guest`` : ``how`` vaut ``MOVE`` (une pièce se déplace
    jusqu'au contact) ou ``GROW`` (une pièce s'agrandit jusqu'au contact). Recalcule le document
    et renvoie les avertissements de ``end_drag`` ; ``ValueError`` traduite si l'option n'est pas
    permise ou si l'ensemble refuse le changement (la pièce revient). Si le changement défait des
    assemblages de la pièce, ``choose`` décide comme pour un glissement (ADR 0026) : supprimés, ou
    ``DragCancelledError`` (la pièce est revenue). Sans ``choose``, on prévient seulement."""
    reshape = closing_reshape(host, guest, how)
    memento = begin_drag(reshape.piece)
    axis = reshape.axis
    if axis is None:
        move_part(memento, reshape.shift)
        return end_drag(memento, choose)
    prop = SIZE_PROPS[axis]
    size = getattr(reshape.piece, prop).Value + reshape.growth.component(axis)
    resize_part(memento, prop, size, reshape.shift, lowered=reshape.lowered)
    return end_drag(memento, choose)
