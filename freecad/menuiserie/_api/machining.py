# SPDX-License-Identifier: LGPL-2.1-or-later
"""Perçages et découpes d'une pièce de la façade publique (spécification « Découpes et
perçages », ADR 0083).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App

from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Cutout, Description, Drilling, Face, Slot
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_part import machined_part_of
from freecad.menuiserie.features.part_machining_create import (
    check_creation,
    check_update,
    create_machining,
    machinings_of,
    update_machining,
)
from freecad.menuiserie.features.part_machining_create import (
    remove_machining as _remove_machining,
)
from freecad.menuiserie.features.part_machining_refs import (
    MachiningReference,
    check_reference_target,
    clear_reference,
    reference_of,
    set_reference,
)

__all__ = [
    "MachiningReference",
    "clear_machining_reference",
    "machining_reference",
    "machinings_of",
    "make_cutout",
    "make_drilling",
    "remove_machining",
    "set_machining",
    "set_machining_reference",
]

_DRILL_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Percer")
_CUT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Découper")
_EDIT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier l'usinage")
_REFERENCE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Référence de l'usinage")
_REMOVE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Supprimer l'usinage")
_NOT_A_DRILLING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "make_drilling attend un perçage (Drilling), pas un {type}."
)
_NOT_A_CUTOUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "make_cutout attend une découpe (Cutout), pas un {type}."
)


def make_drilling(
    part: DocumentObject, drilling: Drilling | None = None, *, transaction: bool = True
) -> DocumentObject:
    """Perce la pièce de bois ``part`` (brute ou usinée) : crée un objet « Usinage » décrit par
    ``drilling`` (:class:`Drilling` : famille, face, cotes ancrées, paramètres, série ; trou
    Ø 8 débouchant, centré sur la face ``Z+``, sans argument), l'ajoute à ``Machinings`` de sa
    pièce usinée (créée si besoin) et recalcule le document. Renvoie l'usinage.

    Le préréglage ``system32`` de ``core.machining`` donne une ligne de trous au pas de 32 mm.
    ``TypeError`` ou ``ValueError`` traduites, avant toute création, si ``part`` n'est pas une
    pièce de bois, si ``drilling`` n'est pas un perçage, si elle porte déjà 500 usinages ou si le
    perçage est impossible à ses cotes (hors bornes, entièrement hors de la pièce). Une seule
    transaction « Percer » (annulable en une fois) ; avec ``transaction=False`` c'est à
    l'appelant de la ouvrir et de la valider."""
    chosen = Drilling() if drilling is None else drilling
    if not isinstance(chosen, Drilling):
        raise TypeError(translated(_NOT_A_DRILLING, {"type": type(chosen).__name__}))
    return _make(part, chosen, _DRILL_TRANSACTION, transaction)


def make_cutout(
    part: DocumentObject, cutout: Cutout | None = None, *, transaction: bool = True
) -> DocumentObject:
    """Découpe la pièce de bois ``part`` (brute ou usinée) : crée un objet « Usinage » décrit par
    ``cutout`` (:class:`Cutout` : lumière, encoche, découpe de bord, rainure arrêtée ou coin ;
    lumière rectangulaire de 100 x 50 débouchante, centrée sur la face ``Z+``, sans argument),
    l'ajoute à ``Machinings`` de sa pièce usinée (créée si besoin) et recalcule le document.
    Renvoie l'usinage. Mêmes refus que :func:`make_drilling`, transaction « Découper »."""
    chosen = Cutout() if cutout is None else cutout
    if not isinstance(chosen, Cutout):
        raise TypeError(translated(_NOT_A_CUTOUT, {"type": type(chosen).__name__}))
    return _make(part, chosen, _CUT_TRANSACTION, transaction)


def _make(
    part: DocumentObject, description: Description, title: str, transaction: bool
) -> DocumentObject:
    doc = check_creation(part, description).Document  # refus avant d'ouvrir la transaction
    with undoable(doc, title, own=transaction):
        machining = create_machining(part, description)
        _show(machining)
    return machining


def set_machining(
    machining: DocumentObject, description: Description, *, transaction: bool = True
) -> None:
    """Remplace la description (perçage ou découpe) de l'usinage ``machining`` et recalcule le
    document. Mêmes refus et même transaction que :func:`make_drilling` (« Modifier l'usinage »),
    avant toute écriture."""
    check_update(machining, description)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, _EDIT_TRANSACTION, own=transaction):
        update_machining(machining, description)


def machining_reference(machining: DocumentObject, slot: Slot) -> MachiningReference | None:
    """Référence de ``machining`` pour ``slot`` (position sur u ou v, longueur ou largeur de la
    forme) : pièce brute ou ensemble, face locale (``None`` : la pièce entière) et jeu d'une
    taille ; ``None`` si l'emplacement est libre ou si sa pièce n'existe plus (la dernière valeur
    est gardée)."""
    return reference_of(machining, slot)


def set_machining_reference(
    machining: DocumentObject,
    slot: Slot,
    target: DocumentObject,
    face: Face | None = None,
    gap: float = 0.0,
    *,
    transaction: bool = True,
) -> None:
    """Fait suivre à ``machining`` une autre pièce ou un ensemble (spécification § 5 bis) et
    recalcule le document. ``slot`` : ``Slot.U`` ou ``Slot.V`` (la cote ancrée de cet axe se mesure
    sur ``target`` : début, centre ou fin de sa face ``face`` ou de la pièce entière, plus le
    décalage) ; ``Slot.LENGTH`` ou ``Slot.WIDTH`` (longueur ou largeur de la forme = étendue de
    ``target`` sur u ou v, plus ``gap`` mm). ``target`` : pièce de bois (une pièce usinée est lue
    par sa brute) ou ensemble, lu par ses seules cotes et son placement. La référence remplace la
    valeur saisie.

    ``TypeError`` ou ``ValueError`` traduites, avant toute écriture, si ``target`` n'est ni une
    pièce ni un ensemble, est la pièce usinée elle-même, vient d'un autre document ou dépend de la
    pièce usinée (boucle). Même transaction que :func:`set_machining`."""
    check_reference_target(machining, target)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, _REFERENCE_TRANSACTION, own=transaction):
        set_reference(machining, slot, target, face, gap)


def clear_machining_reference(
    machining: DocumentObject, slot: Slot, *, transaction: bool = True
) -> None:
    """Détache ``slot`` de ``machining`` : la cote reprend sa valeur saisie. Sans effet si
    l'emplacement est libre. Même transaction que :func:`set_machining_reference`."""
    with undoable(machining.Document, _REFERENCE_TRANSACTION, own=transaction):
        clear_reference(machining, slot)


def remove_machining(machining: DocumentObject, *, transaction: bool = True) -> None:
    """Supprime l'usinage ``machining`` et recalcule le document ; la pièce usinée disparaît aussi
    quand il ne lui reste ni assemblage, ni profil, ni usinage (la brute est réaffichée)."""
    with undoable(machining.Document, _REMOVE_TRANSACTION, own=transaction):
        _remove_machining(machining)


def _show(machining: DocumentObject) -> None:
    """Pose les ViewProviders de l'usinage et de sa pièce usinée si l'interface est chargée."""
    if App.GuiUp:
        from freecad.menuiserie.gui.view_providers.machined_part import ViewProviderMachinedPart
        from freecad.menuiserie.gui.view_providers.part_machining import (
            ViewProviderPartMachining,
        )

        if not isinstance(machining.ViewObject.Proxy, ViewProviderPartMachining):
            ViewProviderPartMachining(machining.ViewObject)
        machined = machined_part_of(machining.Part)
        if machined is not None and not isinstance(
            machined.ViewObject.Proxy, ViewProviderMachinedPart
        ):
            ViewProviderMachinedPart(machined.ViewObject)
