# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour modifiable d'une pièce de la façade publique (spécification « Découpes et perçages »
§ 5 ter, ADR 0083 décision 7, lot U-g).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique. Le contour est un
usinage de famille ``contour`` (pas de nouvel objet) : un polygone de points ancrés posé sur le
parement ou le contre-parement ; la matière hors du contour est enlevée, bornée à la brute.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie._api.machining import make_described, set_machining
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import ContourCut
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_lookup import blank_of
from freecad.menuiserie.features.part_machining import (
    description_of_machining,
    is_contour,
)
from freecad.menuiserie.features.part_machining_create import machinings_of
from freecad.menuiserie.features.repeat_machining_link import check_not_copied

__all__ = ["contour_machining", "machining_contour", "make_contour", "set_contour"]

_CONTOUR_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Contour")
_NOT_A_CONTOUR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est pas un contour : set_contour ne règle que les contours de pièce.",
)
_NOT_A_CONTOUR_CUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "make_contour attend un contour (ContourCut), pas un {type}."
)


def make_contour(
    part: DocumentObject, contour: ContourCut | None = None, *, transaction: bool = True
) -> DocumentObject:
    """Pose un contour sur la pièce de bois ``part`` (brute ou usinée) : crée un objet « Usinage »
    de famille ``contour`` décrit par ``contour`` (:class:`ContourCut` : points ancrés et rayon par
    sommet, sur ``Z+`` ou ``Z-`` ; sans argument, les quatre coins du parement : la pièce entière,
    rien n'est enlevé), l'ajoute à ``Machinings`` de sa pièce usinée (créée si besoin) et recalcule
    le document. La matière hors du contour est enlevée sur toute l'épaisseur, **bornée à la boîte
    de la brute** (un tenon rapporté n'est jamais touché) ; le débit garde la brute. Renvoie
    l'usinage.

    ``TypeError`` ou ``ValueError`` traduites, avant toute création, si ``part`` n'est pas une pièce
    de bois, si ``contour`` n'est pas un :class:`ContourCut`, si un point sort de la brute, si le
    contour se recoupe (points confondus ou alignés, rayon trop grand) ou si ``part`` porte déjà
    500 usinages, ou un contour recopié par une répétition. Transaction « Contour » ; avec
    ``transaction=False`` c'est à l'appelant de l'ouvrir et de la valider."""
    chosen = ContourCut() if contour is None else contour
    if not isinstance(chosen, ContourCut):
        raise TypeError(translated(_NOT_A_CONTOUR_CUT, {"type": type(chosen).__name__}))
    existing = contour_machining(blank_of(part))
    if existing is not None:
        check_not_copied(existing)  # contour recopié par une répétition : régler l'original
    return make_described(part, chosen, _CONTOUR_TRANSACTION, transaction)


def set_contour(
    machining: DocumentObject, contour: ContourCut, *, transaction: bool = True
) -> None:
    """Remplace le contour de l'usinage ``machining`` par ``contour`` et recalcule le document.
    Mêmes refus que :func:`make_contour` ; ``TypeError`` si ``machining`` n'est pas un contour.
    Même transaction que :func:`~freecad.menuiserie.api.set_machining`."""
    if not is_contour(machining):
        raise TypeError(translated(_NOT_A_CONTOUR, {"label": machining.Label}))
    set_machining(machining, contour, transaction=transaction)


def machining_contour(machining: DocumentObject) -> ContourCut | None:
    """Contour de l'usinage ``machining`` (références comprises), ``None`` si ce n'est pas un
    contour. ``ValueError`` traduite si une valeur enregistrée est refusée."""
    if not is_contour(machining):
        return None
    description = description_of_machining(machining)
    return description if isinstance(description, ContourCut) else None


def contour_machining(part: DocumentObject) -> DocumentObject | None:
    """Usinage « contour » de la pièce ``part`` (brute ou usinée), ``None`` si elle n'en a pas ;
    le premier s'il y en a plusieurs."""
    return next((item for item in machinings_of(part) if is_contour(item)), None)
