# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collage : deux pièces simplement collées face contre face, sans usinage (ADR 0085, décision 7).

Le plan d'usinage est vide : ni ajout, ni enlèvement, ni pièce rapportée. L'assemblage n'est
faisable que si les pièces se touchent par une face d'au moins ``min_contact_area_mm2`` (le seuil
du contact de la vérification des collisions, réglé dans la configuration de l'atelier et passé en
paramètre : un contact signalé par la vérification se colle toujours) ; il fonctionne aussi entre
pièces en biais (:func:`~freecad.menuiserie.core.contact.relation`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Final

from freecad.menuiserie.core.contact import (
    Contact,
    ObliqueContact,
    Overlap,
    contact_area,
    relation,
)
from freecad.menuiserie.core.geometry import JointError, PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints._base import (
    SEPARATED,
    JointKind,
    JointPlan,
    derived_param,
    mm_text,
)
from freecad.menuiserie.core.joints._links import ContactLinks
from freecad.menuiserie.core.tolerances import MIN_CONTACT_AREA_MM2

__all__ = ["GlueParams", "GlueStrategy", "GlueValues"]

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
    """Paramètres du collage : aucun réglé par l'utilisateur (la colle n'usine rien).

    ``min_contact_area_mm2`` : surface de contact minimale (mm²), champ dérivé sans propriété :
    l'assemblage du document le lit dans la configuration de l'atelier (le seuil de la
    vérification) ; défaut : :data:`~freecad.menuiserie.core.tolerances.MIN_CONTACT_AREA_MM2`."""

    min_contact_area_mm2: float = derived_param(MIN_CONTACT_AREA_MM2)


@dataclass(frozen=True)
class GlueValues:
    """Valeurs effectives : surface de la face de contact (mm²)."""

    area: float


class GlueStrategy(ContactLinks):
    """Collage : plan vide, faisable si les pièces se touchent par une face."""

    kind: ClassVar[JointKind] = JointKind.GLUE

    def resolve(self, host: PlacedBlock, guest: PlacedBlock, params: GlueParams) -> GlueValues:
        """Surface de contact ; :class:`JointError` si les pièces ne se touchent pas assez."""
        found = relation(host, guest)
        if isinstance(found, Overlap):
            raise JointError(GLUE_OVERLAPPING, {})
        if not isinstance(found, (Contact, ObliqueContact)):
            raise JointError(SEPARATED, {})
        area = contact_area(found, guest)
        if area < params.min_contact_area_mm2:
            values = {"area": mm_text(area), "minimum": mm_text(params.min_contact_area_mm2)}
            raise JointError(CONTACT_TOO_SMALL, values)
        return GlueValues(area)

    def plan(self, host: PlacedBlock, guest: PlacedBlock, params: GlueParams) -> JointPlan:
        """Plan vide, une fois le contact vérifié."""
        self.resolve(host, guest, params)
        return JointPlan()
