# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collage : deux pièces simplement collées face contre face, sans usinage (ADR 0085, décision 7).

Le plan d'usinage est vide : ni ajout, ni enlèvement, ni pièce rapportée. L'assemblage n'est
faisable que si les pièces se touchent par une face d'au moins :data:`MIN_CONTACT_AREA_MM2` (le
seuil du contact de la vérification des collisions) ; il fonctionne aussi entre pièces en biais
(:func:`~freecad.menuiserie.core.contact.relation`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Final

from freecad.menuiserie.core.contact import Contact, ObliqueContact, Overlap, relation
from freecad.menuiserie.core.geometry import JointError, PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints._base import SEPARATED, JointKind, JointPlan, mm_text
from freecad.menuiserie.core.joints._links import ContactLinks

__all__ = ["MIN_CONTACT_AREA_MM2", "GlueParams", "GlueStrategy", "GlueValues"]

# Surface de contact minimale (mm²) d'un collage ; sera réglable dans la configuration de
# l'atelier (ADR 0069), comme le seuil de contact de la vérification (ADR 0085).
MIN_CONTACT_AREA_MM2: Final = 100.0

GLUE_OVERLAPPING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Collage : les pièces se chevauchent ; elles doivent se toucher par une face, sans se "
    "pénétrer.",
)
CONTACT_TOO_SMALL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Collage : la surface de contact est de {area} mm² ; il en faut au moins {minimum} mm².",
)


@dataclass(frozen=True)
class GlueParams:
    """Paramètres du collage : aucun (la colle n'usine rien)."""


@dataclass(frozen=True)
class GlueValues:
    """Valeurs effectives : surface de la face de contact (mm²)."""

    area: float


class GlueStrategy(ContactLinks):
    """Collage : plan vide, faisable si les pièces se touchent par une face."""

    kind: ClassVar[JointKind] = JointKind.GLUE

    def resolve(self, host: PlacedBlock, guest: PlacedBlock, params: GlueParams) -> GlueValues:
        """Surface de contact ; :class:`JointError` si les pièces ne se touchent pas assez."""
        del params  # aucun paramètre
        found = relation(host, guest)
        if isinstance(found, Overlap):
            raise JointError(GLUE_OVERLAPPING, {})
        if not isinstance(found, (Contact, ObliqueContact)):
            raise JointError(SEPARATED, {})
        area = _contact_area(found, guest)
        if area < MIN_CONTACT_AREA_MM2:
            values = {"area": mm_text(area), "minimum": mm_text(MIN_CONTACT_AREA_MM2)}
            raise JointError(CONTACT_TOO_SMALL, values)
        return GlueValues(area)

    def plan(self, host: PlacedBlock, guest: PlacedBlock, params: GlueParams) -> JointPlan:
        """Plan vide, une fois le contact vérifié."""
        self.resolve(host, guest, params)
        return JointPlan()


def _contact_area(found: Contact | ObliqueContact, guest: PlacedBlock) -> float:
    """Surface (mm²) de la face de contact. Pièces d'équerre : le rectangle commun, aplati.
    En biais : la face de l'invitée qui rencontre l'hôte."""
    if isinstance(found, Contact):
        sizes = sorted(found.rectangle.size(index) for index in range(3))
        return sizes[1] * sizes[2]
    box = guest.local_box()
    first, second = (index for index in range(3) if index != found.guest_face.index)
    return box.size(first) * box.size(second)
