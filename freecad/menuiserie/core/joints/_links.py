# SPDX-License-Identifier: LGPL-2.1-or-later
"""Liens de faces des assemblages au contact, par superposition et en onglet (ADR 0074,
spécification « Réparer les assemblages », § 4.4). Module privé.

Un contact relie la face de l'invitée à la face de contact de l'hôte (ADR 0014). Quand les
pièces se chevauchent (pièces dessinées hors tout, ADR 0016), le bout de l'invitée qui entre dans
l'hôte est relié à la face d'entrée de l'hôte : celle que l'invitée traverse, trouvée comme le
fait :func:`._bridge.trimmed`. Pièces en biais : aucun lien (les pièces sont alors soudées par
l'appelant).
"""

from __future__ import annotations

from freecad.menuiserie.core.contact import Contact, Overlap
from freecad.menuiserie.core.geometry import (
    CONTACT_TOLERANCE_MM,
    Axis,
    JointError,
    PlacedBlock,
    moved_axis,
    moved_box,
    relative_transform,
)
from freecad.menuiserie.core.joints._base import square_relation
from freecad.menuiserie.core.joints._bridge import entry_of
from freecad.menuiserie.core.joints._link_types import LocalLink

__all__ = ["ContactLinks", "contact_links", "coplanar_links", "flush_link", "guest_axis"]


def guest_axis(host: PlacedBlock, guest: PlacedBlock, axis: Axis) -> Axis:
    """Direction ``axis`` (repère de l'hôte) lue dans le repère de l'invitée."""
    return moved_axis(relative_transform(host, guest).inverse(), axis)


def flush_link(
    host: PlacedBlock, guest: PlacedBlock, axis: Axis, *, optional: bool = False
) -> LocalLink:
    """Face de l'hôte et face de l'invitée, de même sens ``axis`` (repère de l'hôte), à fleur."""
    return LocalLink(axis, guest_axis(host, guest, axis), optional=optional)


def coplanar_links(
    host: PlacedBlock, guest: PlacedBlock, tolerance: float = CONTACT_TOLERANCE_MM
) -> tuple[LocalLink, ...]:
    """Liens facultatifs « à fleur » (ADR 0058) : faces de même sens, coplanaires à ``tolerance``
    près, de deux pièces d'équerre qui se touchent ou se chevauchent (dessus en applique sur les
    joues, rive d'une feuillure filante). Aucun lien pour des pièces en biais ou écartées."""
    try:
        transform = relative_transform(host, guest)
    except JointError:
        return ()
    host_box, guest_box = host.local_box(), moved_box(guest.local_box(), transform)
    for index in range(3):
        reach = min(host_box.hi(index), guest_box.hi(index))
        if reach - max(host_box.lo(index), guest_box.lo(index)) < -tolerance:
            return ()
    links = []
    for index in range(3):
        if abs(host_box.lo(index) - guest_box.lo(index)) <= tolerance:
            links.append(flush_link(host, guest, Axis.of(index, -1), optional=True))
        if abs(host_box.hi(index) - guest_box.hi(index)) <= tolerance:
            links.append(flush_link(host, guest, Axis.of(index, 1), optional=True))
    return tuple(links)


def contact_links(host: PlacedBlock, guest: PlacedBlock) -> tuple[LocalLink, ...]:
    """Lien de l'invitée avec l'hôte : face de contact (pièces qui se touchent) ou face d'entrée
    de l'hôte (pièces qui se chevauchent). Aucun lien si les pièces sont écartées, en biais, ou
    si aucune face ne ramène l'invitée au contact."""
    try:
        relation = square_relation(host, guest)
    except JointError:
        return ()
    if isinstance(relation, Contact):
        return (LocalLink(relation.host_face, relation.guest_face),)
    if isinstance(relation, Overlap):
        return _entry_links(host, guest)
    return ()


def _entry_links(host: PlacedBlock, guest: PlacedBlock) -> tuple[LocalLink, ...]:
    """Bout de l'invitée qui entre dans l'hôte ~ face d'entrée de l'hôte ; l'écart est la
    profondeur de pénétration (négatif : le bout est dans l'hôte)."""
    entry = entry_of(host, guest)
    if entry is None:
        return ()
    face, depth = entry
    transform = relative_transform(host, guest)
    # face de l'hôte du côté d'où vient l'invitée : opposée au sens du bout qui entre
    return (LocalLink(moved_axis(transform, face).opposite(), face, -depth),)


class ContactLinks:
    """Liens de faces communs aux assemblages dont l'invitée touche ou entre dans l'hôte (ADR 0014,
    0016, 0074), à hériter par leur stratégie : face de l'invitée ~ face de contact de l'hôte, ou
    face d'entrée si elles se chevauchent. Le lien ne dépend pas des paramètres."""

    def face_links(
        self, host: PlacedBlock, guest: PlacedBlock, params: object
    ) -> tuple[LocalLink, ...]:
        """Liens de faces de l'assemblage (voir :func:`contact_links`)."""
        del params
        return contact_links(host, guest)
