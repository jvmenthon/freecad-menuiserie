# SPDX-License-Identifier: LGPL-2.1-or-later
"""Perçages et découpes d'une pièce de la façade publique (spécification « Découpes et
perçages », ADR 0083).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.

Perçages et découpes d'une pièce : un objet « Usinage » par perçage ou découpe, série comprise,
rangé sous la pièce usinée ; les cotes sont ancrées au début, au centre ou à la fin de la face
(codes du repère local de la pièce : ``Face.Z_POS`` est le parement) ::

    from freecad.menuiserie.api import (
        Anchor, Anchored, Cutout, Drilling, Face, HoleParams, Series, SeriesKind, Spacing,
        make_cutout, make_drilling, system32,
    )

    percage = make_drilling(
        planche,
        Drilling(
            face=Face.Z_POS,
            u=Anchored(Anchor.START, 50.0),
            params=HoleParams(diameter=8.0, depth=12.0),
            series=Series(SeriesKind.LINE, u=Spacing(count=4, step=64.0)),
        ),
    )
    make_drilling(planche, system32(Face.Y_POS, count=8))  # ligne système 32
    lumiere = make_cutout(planche, Cutout())  # lumière 100 x 50 débouchante, centrée

Empreinte d'une ou de plusieurs pièces traversantes (jeu 0,5 mm tout autour par défaut, profondeur
0 : débouchant) ; elle suit les pièces traversantes, qui ne sont pas touchées ::

    from freecad.menuiserie.api import make_footprint, set_footprint

    empreinte = make_footprint(etagere, [montant_gauche], gap=0.5)
    set_footprint(empreinte, through_parts=[montant_gauche, montant_droit], gap=1.0)
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

import FreeCAD as App

from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    DEFAULT_GAP_MM,
    Cutout,
    Description,
    Drilling,
    Face,
    Footprint,
    Slot,
)
from freecad.menuiserie.core.machining.constraint import Constraint
from freecad.menuiserie.core.machining.relative import Relative, RelativePlan, RelativeRead
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_lookup import machined_part_of
from freecad.menuiserie.features.machining_titles import (
    CUT_TITLE,
    DRILL_TITLE,
    FOOTPRINT_TITLE,
    MODIFY_TITLE,
)
from freecad.menuiserie.features.part_machining import is_footprint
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
from freecad.menuiserie.features.part_machining_footprint import (
    FOOTPRINT_LABEL,
    check_through_parts,
    set_through_parts,
    suggested_face,
    through_parts_of,
)
from freecad.menuiserie.features.part_machining_free import (
    constraint_of_machining,
    write_free,
)
from freecad.menuiserie.features.part_machining_refs import (
    MachiningReference,
    check_reference_target,
    clear_reference,
    reference_of,
    set_reference,
)
from freecad.menuiserie.features.part_machining_relative import (
    clear_relative,
    pose_relative,
    relative_of,
    set_relative,
)

__all__ = [
    "MachiningReference",
    "apply_machining_relative",
    "clear_machining_reference",
    "clear_machining_relative",
    "machining_constraint",
    "machining_reference",
    "machining_relative",
    "machinings_of",
    "make_cutout",
    "make_described",
    "make_drilling",
    "make_footprint",
    "remove_machining",
    "set_footprint",
    "set_machining",
    "set_machining_reference",
    "set_machining_relative",
    "show_machining",
    "through_parts",
]

_NOT_A_FOOTPRINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas une empreinte : set_footprint ne règle que les empreintes."
)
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
    return make_described(part, chosen, DRILL_TITLE, transaction)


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
    return make_described(part, chosen, CUT_TITLE, transaction)


def make_footprint(
    part: DocumentObject,
    through_parts: Iterable[DocumentObject],
    gap: float = DEFAULT_GAP_MM,
    depth: float = 0.0,
    *,
    transaction: bool = True,
) -> DocumentObject:
    """Découpe dans la pièce de bois ``part`` (brute ou usinée) l'empreinte des pièces
    ``through_parts`` (spécification § 5 bis) : crée un objet « Usinage » de famille
    ``footprint``, l'ajoute à ``Machinings`` de sa pièce usinée (créée si besoin) et recalcule le
    document. La découpe est l'intersection de la boîte de chaque pièce traversante, grossie de
    ``gap`` mm sur ses six faces, avec la pièce ; elle suit leur position et leurs cotes. ``depth``
    (0 : débouchant) borne la profondeur, mesurée depuis la face de ``part`` du côté de la première
    pièce traversante. Les pièces traversantes ne sont pas touchées ; une pièce usinée est lue par
    sa brute. Renvoie l'usinage.

    ``TypeError`` ou ``ValueError`` traduites, avant toute création, si ``part`` ou une pièce
    traversante n'est pas une pièce de bois (un ensemble n'est pas permis), si une pièce traversante
    est ``part`` elle-même, vient d'un autre document ou dépend de ``part`` usinée (boucle), s'il y
    en a moins d'une ou plus de vingt, si ``gap`` n'est pas de 0 à 20 mm, si ``depth`` est négative
    ou si ``part`` porte déjà 500 usinages. Transaction « Empreinte » ; avec ``transaction=False``
    c'est à l'appelant de l'ouvrir et de la valider."""
    blanks = check_through_parts(part, through_parts)
    face = suggested_face(part, blanks[0])
    description = Footprint(face, depth, gap)
    doc = check_creation(part, description).Document  # refus avant d'ouvrir la transaction
    with undoable(doc, FOOTPRINT_TITLE, own=transaction):
        machining = create_machining(part, description)
        machining.Label = translated(FOOTPRINT_LABEL)
        set_through_parts(machining, blanks)
        show_machining(machining)
    return machining


def set_footprint(
    machining: DocumentObject,
    *,
    through_parts: Iterable[DocumentObject] | None = None,
    gap: float | None = None,
    depth: float | None = None,
    transaction: bool = True,
) -> None:
    """Règle l'empreinte ``machining`` : pièces traversantes remplacées par ``through_parts``,
    ``gap`` et ``depth`` si donnés (les autres réglages restent). Mêmes refus que
    :func:`make_footprint`, avant toute écriture ; ``TypeError`` si ``machining`` n'est pas une
    empreinte. Même transaction que :func:`set_machining`."""
    if not is_footprint(machining):
        raise TypeError(translated(_NOT_A_FOOTPRINT, {"label": machining.Label}))
    blanks = (
        None
        if through_parts is None
        else check_through_parts(machining.Part, through_parts, machining)
    )
    current = through_parts_of(machining)
    values = Footprint(
        Face(machining.Face),
        machining.Depth.Value if depth is None else depth,
        machining.FootprintGap.Value if gap is None else gap,
    )
    if blanks is not None and blanks != current:
        values = Footprint(suggested_face(machining.Part, blanks[0]), values.depth, values.gap)
    check_update(machining, values)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        update_machining(machining, values)
        if blanks is not None:
            set_through_parts(machining, blanks)


def through_parts(machining: DocumentObject) -> list[DocumentObject]:
    """Pièces brutes traversantes de l'empreinte ``machining`` qui existent encore, dans l'ordre
    de la liste (vide pour un usinage qui n'est pas une empreinte)."""
    return through_parts_of(machining) if is_footprint(machining) else []


def make_described(
    part: DocumentObject, description: Description, title: str, transaction: bool
) -> DocumentObject:
    """Usinage ``description`` de la pièce ``part`` créé dans une transaction ``title`` (celle de
    l'appelant avec ``transaction=False``) ; les refus précèdent toute écriture."""
    doc = check_creation(part, description).Document  # refus avant d'ouvrir la transaction
    with undoable(doc, title, own=transaction):
        machining = create_machining(part, description)
        show_machining(machining)
    return machining


def set_machining(
    machining: DocumentObject,
    description: Description,
    *,
    free: Iterable[str] | None = None,
    transaction: bool = True,
) -> None:
    """Remplace la description (perçage ou découpe) de l'usinage ``machining`` et recalcule le
    document. Mêmes refus et même transaction que :func:`make_drilling` (« Modifier l'usinage »),
    avant toute écriture. ``free`` : noms des cotes laissées libres (``FreeDimensions``, voir
    :func:`machining_constraint`), gardées telles quelles si ``None`` ; un appel de script n'en
    donne jamais, le panneau y met les cotes tirées à la souris."""
    check_update(machining, description)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        update_machining(machining, description)
        if free is not None:
            write_free(machining, free)


def machining_constraint(machining: DocumentObject) -> Constraint:
    """État de l'usinage ``machining`` (spécification « Cotes relatives et contraintes » § 3) :
    ``.fully`` (« Entièrement contraint »), ``.count`` et ``.free`` (cotes libres : ``UOffset``,
    ``ShapeLength``, ``ShapePoints[3].u``…, c'est-à-dire posées à la souris et jamais fixées par une
    valeur tapée, une expression, une référence ou un préréglage), ``.sketch_loose`` (esquisse du
    Sketcher sous-contrainte). Un usinage de script est entièrement contraint ; une empreinte l'est
    toujours. Information seule : le calcul de la pièce n'en dépend jamais."""
    return constraint_of_machining(machining)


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


def set_machining_relative(
    machining: DocumentObject, prop: str, relative: Relative | str, *, transaction: bool = True
) -> None:
    """Donne la cote ``prop`` de ``machining`` en part de sa pièce brute (spécification « Cotes
    relatives et contraintes » § 2) : ``relative`` est une :class:`Relative` ou le texte tapé
    (``"1/3"``, ``"50 %"``). Cotes permises : ``UOffset`` et ``VOffset`` (la référence « centre »
    devient « début »), ``ShapeLength`` et ``ShapeWidth``. La valeur du moment est écrite puis une
    expression native est posée (``UOffset = <brute>.Length * 1 / 3``) : la cote suit la pièce.
    Écrire ensuite un nombre dans la propriété retire l'expression.

    ``ValueError`` traduite, avant toute écriture, pour une autre cote (diamètre, rayon, angle,
    profondeur, point du contour), une cote qui suit une autre pièce (détachez-la d'abord), un
    texte qui n'est pas relatif, une part hors de 0 à 100 % (dénominateur de 1 à 100) ou un usinage
    impossible. Même transaction que :func:`set_machining`."""
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        pose_relative(machining, prop, relative)


def apply_machining_relative(
    machining: DocumentObject, plan: RelativePlan, *, transaction: bool = True
) -> None:
    """Pose l'expression d'un plan de cote relative (``core.machining.relative_plan``) dont les
    valeurs numériques sont déjà écrites : pour un panneau qui écrit lui-même ses valeurs. Mêmes
    refus que :func:`set_machining_relative` pour une cote qui suit une autre pièce."""
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        set_relative(machining, plan)


def clear_machining_relative(
    machining: DocumentObject, prop: str, *, transaction: bool = True
) -> None:
    """Retire l'expression relative de la cote ``prop`` : elle garde sa valeur du moment en mm. Sans
    effet si elle n'est pas relative ; une formule de l'utilisateur n'est jamais touchée."""
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        clear_relative(machining, prop)


def machining_relative(machining: DocumentObject, prop: str) -> RelativeRead | None:
    """Part de la pièce brute qui pilote la cote ``prop`` de ``machining`` (``.relative.text`` :
    « 1/3 », « 50 % » ; ``.dimension`` : ``Length``, ``Width`` ou ``Thickness`` ; ``.constant`` :
    mm ajoutés) ; ``None`` si la cote n'est pas relative."""
    return relative_of(machining, prop)


def remove_machining(machining: DocumentObject, *, transaction: bool = True) -> None:
    """Supprime l'usinage ``machining`` et recalcule le document ; la pièce usinée disparaît aussi
    quand il ne lui reste ni assemblage, ni profil, ni usinage (la brute est réaffichée)."""
    with undoable(machining.Document, _REMOVE_TRANSACTION, own=transaction):
        _remove_machining(machining)


def show_machining(machining: DocumentObject) -> None:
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
