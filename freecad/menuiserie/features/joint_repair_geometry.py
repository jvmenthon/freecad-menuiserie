# SPDX-License-Identifier: LGPL-2.1-or-later
"""Géométrie de la réparation des assemblages : repère de résolution, boîtes de référence et liens
de faces d'un assemblage (ADR 0074, spécification « Réparer les assemblages », § 4.3 et 4.4).

Les contacts sont lus sur l'état **d'avant** la modification : pour une pièce modifiée, la boîte
actuelle est ramenée à la boîte de référence (cotes d'avant, au même ``Placement`` : c'est là que
ses partenaires la touchaient).
Les liens que chaque stratégie déclare dans les repères des brutes (``core/joints``) sont convertis
en faces du repère de résolution, par la permutation signée des axes de chaque pièce.
"""

from __future__ import annotations

from collections.abc import Mapping

from freecad.menuiserie.core.geometry import JointError, PlacedBlock, relative_axes
from freecad.menuiserie.core.joints import LocalLink, coplanar_links, strategy_for
from freecad.menuiserie.core.part_model import Dimensions
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated_errors
from freecad.menuiserie.features.joint_repair_model import Modified, Permutation
from freecad.menuiserie.features.joints.base import JointFeature, placed_blank
from freecad.menuiserie.kit.resolve import FaceLink

__all__ = ["joint_links", "permutation_of", "reference_block"]


def permutation_of(frame: DocumentObject, part: DocumentObject) -> Permutation | None:
    """Axes de ``part`` rapportés à ceux de ``frame`` (repère de résolution), ``None`` si les deux
    pièces ne sont pas d'équerre (la pièce est alors soudée à ses partenaires). ``ValueError``
    traduite si une pièce n'est pas une pièce en bois valide."""
    reference = placed_blank(frame)
    try:
        axes = relative_axes(reference, placed_blank(part, frame_of=frame))
    except JointError:
        return None
    return Permutation(axes)


def reference_block(
    part: DocumentObject, modified: Modified | None, *, frame_of: DocumentObject | None = None
) -> PlacedBlock:
    """Pièce brute de ``part`` vue par ``core`` dans l'état d'avant la modification : la pièce
    elle-même si elle n'est pas modifiée, sinon ses cotes d'avant au même ``Placement`` (le
    ``Placement`` n'a pas changé : ses partenaires sont restés où l'ancienne boîte les touchait).
    ``frame_of`` : voir :func:`.base.placed_blank`."""
    block = placed_blank(part, frame_of=frame_of)
    if modified is None:
        return block
    return PlacedBlock(Dimensions(*modified.old_size), block.placement, block.footprint)


def joint_links(
    joint: DocumentObject,
    permutations: Mapping[str, Permutation | None],
    modified: Mapping[str, Modified],
) -> list[FaceLink]:
    """Liens de faces de l'assemblage ``joint`` dans le repère de résolution : ceux de sa
    stratégie (contact, face d'entrée, onglet, jeu) et les liens facultatifs « à fleur ».
    ``ValueError`` traduite si l'assemblage n'a pas de paramètres ou de pièces valides."""
    host, guest = joint.HostPart, joint.GuestPart
    proxy: JointFeature = joint.Proxy
    host_block = reference_block(host, modified.get(host.Name))
    guest_block = reference_block(guest, modified.get(guest.Name), frame_of=host)
    with translated_errors():
        declared = strategy_for(proxy.KIND).face_links(host_block, guest_block, proxy.params(joint))
        flush = coplanar_links(host_block, guest_block)
    converted = (_converted(link, host, guest, permutations) for link in (*declared, *flush))
    return [link for link in converted if link is not None]


def _converted(
    link: LocalLink,
    host: DocumentObject,
    guest: DocumentObject,
    permutations: Mapping[str, Permutation | None],
) -> FaceLink | None:
    """Lien du résolveur d'un lien local, ``None`` si ses deux faces ne sont pas sur le même axe
    du repère de résolution (données incohérentes : le lien est ignoré)."""
    host_turn, guest_turn = permutations[host.Name], permutations[guest.Name]
    if host_turn is None or guest_turn is None:
        return None
    first = host_turn.face(host.Name, link.host_face)
    second = guest_turn.face(guest.Name, link.guest_face)
    if first.axis != second.axis:
        return None
    return FaceLink(first, second, link.gap, link.optional)
