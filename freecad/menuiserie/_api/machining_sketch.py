# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse de la façade publique (spécification « Découpes et perçages »
§ 4.2 et § 4.3, ADR 0083, lot U-f).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from freecad.menuiserie._api.machining import show_machining
from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Face,
    SketchCut,
    SketchDatum,
    description_from_values,
)
from freecad.menuiserie.core.machining.sketch_pose import SketchPlacement
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.machined_lookup import blank_of
from freecad.menuiserie.features.machining_titles import CUT_TITLE, MODIFY_TITLE
from freecad.menuiserie.features.part_machining import is_sketch_cut, read_values
from freecad.menuiserie.features.part_machining_create import (
    check_creation,
    check_update,
    create_machining,
    update_machining,
)
from freecad.menuiserie.features.part_machining_sketch import (
    check_sketch,
    check_sketch_usable,
    deduced_face,
    drawn_face,
    drawn_fit,
    is_attached_to,
    is_sketch,
    set_sketch,
    sketch_label,
    sketch_of,
)
from freecad.menuiserie.features.part_machining_sketch_edit import (
    datums_of,
    new_sketch,
    set_datum,
)

__all__ = [
    "clear_machining_sketch",
    "machining_sketch",
    "make_sketch_cut",
    "new_sketch_on_face",
    "set_sketch_cut",
    "set_sketch_datum",
    "sketch_datums",
    "sketch_face",
]

_SKETCH_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Esquisse de découpe")
_NOT_A_SKETCH_CUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est pas une découpe par esquisse : set_sketch_cut ne règle que celles-là.",
)
_NO_SKETCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Cette découpe n'a pas d'esquisse (supprimée ou pas encore choisie)."
)
_MIRRORED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse « {label} » regarde la face de l'autre côté : posée sur la pièce, son dessin est "
    "en miroir (la position et le sens de son axe X sont conservés).",
)


def sketch_face(part: DocumentObject, sketch: DocumentObject) -> Face:
    """Face de la pièce ``part`` (brute ou usinée) que désigne le plan de ``sketch``, parallèle à
    elle à 1° près ; du côté où l'esquisse se trouve (``Z+`` si elle est au milieu). ``TypeError``
    ou ``ValueError`` traduites si ``part`` n'est pas une pièce de bois, si ``sketch`` n'est pas
    une esquisse ou si elle n'est parallèle à aucune face."""
    blank = blank_of(part)
    if not is_sketch(sketch):
        return check_sketch(blank, sketch)  # lève la TypeError traduite
    return deduced_face(blank, sketch)


def _creation_placement(
    blank: DocumentObject, sketch: DocumentObject | None, placement: SketchPlacement | str | None
) -> SketchPlacement:
    """Pose d'une découpe neuve : ``placement`` s'il est donné ; sinon « Sur cette pièce », sauf si
    ``sketch`` est rattachée à la pièce brute (les deux poses coïncident : « Comme dessinée »)."""
    if placement is not None:
        return SketchPlacement(placement)
    attached = sketch is not None and is_attached_to(sketch, blank)
    return SketchPlacement.DRAWN if attached else SketchPlacement.PART


def make_sketch_cut(
    part: DocumentObject,
    sketch: DocumentObject | None = None,
    depth: float = 0.0,
    face: Face = Face.Z_POS,
    *,
    placement: SketchPlacement | str | None = None,
    transaction: bool = True,
) -> DocumentObject:
    """Découpe la pièce de bois ``part`` (brute ou usinée) d'après le contour fermé de ``sketch``
    (esquisse Sketcher ; les contours intérieurs sont des îlots de matière) : crée un objet
    « Usinage » de famille ``sketch``, l'ajoute à ``Machinings`` de sa pièce usinée (créée si
    besoin) et recalcule le document. ``depth`` (0 : débouchant) est mesurée depuis la face.

    ``placement`` : pose du contour (``SketchPlacement``). « Sur cette pièce » (``part``) pose
    l'origine de l'esquisse au centre de ``face`` (à régler ensuite par la position et la rotation
    de l'usinage) : le plan de l'esquisse ne compte pas. « Comme dessinée » (``drawn``) la laisse à
    sa place dans l'espace, parallèle à une face, **déduite de l'esquisse** si elle est donnée.
    Par défaut ``part``, sauf pour une esquisse rattachée à cette pièce (``drawn``). Sans esquisse
    (ou si elle est perdue, vide, ouverte), l'usinage est ignoré et avertit dans la vue rapport :
    jamais d'erreur de recalcul. Renvoie l'usinage.

    ``TypeError`` ou ``ValueError`` traduites, avant toute création, si ``part`` n'est pas une
    pièce de bois, si ``sketch`` n'est pas une esquisse, vient d'un autre document, dépend de la
    pièce usinée (boucle) ou, « comme dessinée », n'est parallèle à aucune face, si ``depth`` est
    négative ou si ``part`` porte déjà 500 usinages. Une seule transaction « Découper » ; avec
    ``transaction=False`` c'est à l'appelant de la ouvrir et de la valider."""
    blank = blank_of(part)
    if sketch is not None:
        check_sketch_usable(blank, sketch)
    mode = _creation_placement(blank, sketch, placement)
    chosen = face
    if sketch is not None and mode is SketchPlacement.DRAWN:
        chosen = deduced_face(blank, sketch)
    description = SketchCut(chosen, depth, placement=mode)
    doc = check_creation(part, description).Document  # refus avant d'ouvrir la transaction
    with undoable(doc, CUT_TITLE, own=transaction):
        machining = create_machining(part, description)
        set_sketch(machining, sketch)
        show_machining(machining)
    return machining


def _target_placement(
    machining: DocumentObject,
    current: SketchCut,
    sketch: DocumentObject | None,
    placement: SketchPlacement | str | None,
) -> SketchPlacement:
    """Pose de ``machining`` après le réglage : ``placement`` s'il est donné ; la première esquisse
    d'une découpe qui n'en avait pas suit le défaut de la création ; sinon la pose en place."""
    if placement is not None:
        return SketchPlacement(placement)
    if sketch is not None and sketch_of(machining) is None:
        return _creation_placement(blank_of(machining.Part), sketch, None)
    return current.placement


def _drawn_description(
    blank: DocumentObject,
    current: SketchCut,
    active: DocumentObject | None,
    face: Face | None,
    deduce: bool,
) -> SketchCut:
    """Description « comme dessinée » : face de ``face`` ou de ``current``, déduite du plan de
    l'esquisse ``active`` si ``deduce`` (esquisse nouvelle ou retour de « sur cette pièce »)."""
    chosen = deduced_face(blank, active) if deduce and active is not None else face or current.face
    return replace(current, face=chosen, placement=SketchPlacement.DRAWN)


def _seamless_description(
    blank: DocumentObject, current: SketchCut, active: DocumentObject, face: Face | None
) -> tuple[SketchCut, bool]:
    """Description « sur cette pièce » qui reproduit la place actuelle de ``active`` (passage sans
    saut) et vrai si le dessin s'y retrouve en miroir."""
    chosen = face if face is not None else drawn_face(blank, active, current.face)
    fit = drawn_fit(blank, active, chosen)
    moved = replace(
        current,
        face=chosen,
        placement=SketchPlacement.PART,
        u=fit.u,
        v=fit.v,
        rotation=fit.rotation,
    )
    return moved, fit.mirrored


def _next_description(
    machining: DocumentObject,
    current: SketchCut,
    sketch: DocumentObject | None,
    mode: SketchPlacement,
    face: Face | None,
) -> tuple[SketchCut, bool]:
    """Description de ``machining`` après le réglage, avec la pose ``mode`` : « comme dessinée »
    déduit la face du plan de l'esquisse ; le passage à « sur cette pièce » en déduit face, u, v et
    rotation de la place actuelle de l'esquisse (la découpe ne bouge pas) ; le reste est gardé.
    Une découpe qui n'avait pas encore d'esquisse n'a pas de place à reproduire : elle garde la
    position centrée par défaut.
    Rend aussi vrai si le dessin se retrouve en miroir (esquisse vue de l'autre côté)."""
    blank = blank_of(machining.Part)
    active = sketch if sketch is not None else sketch_of(machining)
    was_part = current.placement is SketchPlacement.PART
    if mode is SketchPlacement.DRAWN:
        deduce = sketch is not None or was_part
        return _drawn_description(blank, current, active, face, deduce), False
    if not was_part and active is not None and sketch_of(machining) is not None:
        return _seamless_description(blank, current, active, face)
    return replace(current, face=face or current.face, placement=mode), False


def _current_cut(machining: DocumentObject) -> SketchCut:
    """Description « brute » de la découpe ``machining`` (valeurs enregistrées, références non
    appliquées) ; ``ValueError`` traduite si une valeur est refusée."""
    with translated_errors():
        description = description_from_values(read_values(machining))
    if not isinstance(description, SketchCut):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    return description


def set_sketch_cut(
    machining: DocumentObject,
    *,
    sketch: DocumentObject | None = None,
    depth: float | None = None,
    face: Face | None = None,
    placement: SketchPlacement | str | None = None,
    transaction: bool = True,
) -> None:
    """Règle la découpe par esquisse ``machining`` : esquisse remplacée par ``sketch``, ``depth``
    (0 : débouchant), ``face`` et ``placement`` si donnés ; les autres réglages restent.

    « Comme dessinée » : la face est déduite de l'esquisse. Passer à « Sur cette pièce »
    (``placement="part"``) remplit face, u, v et rotation avec la place actuelle de l'esquisse sur
    la pièce, la découpe ne bouge pas (un dessin vu de l'autre côté de la face reste en miroir : la
    position et le sens de X sont conservés, avec un avertissement) ; l'inverse déduit la face du
    plan, refus clair s'il n'est parallèle à aucune face. Sans pose donnée, la première esquisse
    d'une découpe qui n'en avait pas suit le défaut de :func:`make_sketch_cut`. Mêmes refus que
    :func:`make_sketch_cut`, avant toute écriture ; ``TypeError`` si ``machining`` n'est pas une
    découpe par esquisse. Même transaction que :func:`~freecad.menuiserie.api.set_machining`."""
    if not is_sketch_cut(machining):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    if sketch is not None:
        check_sketch_usable(blank_of(machining.Part), sketch, machining)
    current = _current_cut(machining)
    mode = _target_placement(machining, current, sketch, placement)
    description, mirrored = _next_description(machining, current, sketch, mode, face)
    if depth is not None:
        with translated_errors():
            description = replace(description, depth=depth)
    check_update(machining, description)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        update_machining(machining, description)
        if sketch is not None:
            set_sketch(machining, sketch)
    if mirrored:
        report_warning(translated(_MIRRORED, {"label": sketch_label(machining)}))


def clear_machining_sketch(machining: DocumentObject, *, transaction: bool = True) -> None:
    """Détache l'esquisse de la découpe ``machining`` : sans esquisse, elle est ignorée et
    avertit. ``TypeError`` si ``machining`` n'est pas une découpe par esquisse. Même transaction
    que :func:`set_sketch_cut`."""
    if not is_sketch_cut(machining):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    with undoable(machining.Document, MODIFY_TITLE, own=transaction):
        set_sketch(machining, None)


def machining_sketch(machining: DocumentObject) -> DocumentObject | None:
    """Esquisse de la découpe ``machining``, ``None`` si elle n'en a pas, si elle est supprimée ou
    si ``machining`` n'est pas une découpe par esquisse."""
    return sketch_of(machining) if is_sketch_cut(machining) else None


def sketch_datums(machining: DocumentObject) -> list[SketchDatum]:
    """Cotes nommées de l'esquisse de ``machining`` (contraintes pilotantes qui ont un nom) : nom,
    nature (longueur en mm, angle en degrés) et valeur ; vide sans esquisse."""
    sketch = machining_sketch(machining)
    return [] if sketch is None else datums_of(sketch)


def set_sketch_datum(
    machining: DocumentObject, name: str, value: float, *, transaction: bool = True
) -> None:
    """Règle la cote nommée ``name`` de l'esquisse de ``machining`` à ``value`` (mm ou degrés) par
    ``setDatum`` et recalcule le document : la pièce usinée suit. ``ValueError`` traduite si
    l'esquisse manque, n'a pas cette cote, si ``value`` n'est pas finie ou si l'esquisse la refuse.
    Transaction « Esquisse de découpe »."""
    sketch = machining_sketch(machining)
    if sketch is None:
        raise ValueError(translated(_NO_SKETCH))
    with undoable(machining.Document, _SKETCH_TRANSACTION, own=transaction):
        set_datum(sketch, name, value)


def new_sketch_on_face(
    part: DocumentObject, face: Face = Face.Z_POS, *, transaction: bool = True
) -> DocumentObject:
    """Esquisse neuve rattachée (``Support`` et ``MapMode`` « FlatFace ») à la face ``face`` de la
    pièce brute de ``part`` (brute ou usinée), rangée dans son conteneur ; vide : l'utilisateur
    la dessine. ``TypeError`` ou ``ValueError`` traduites si ``part`` n'est pas une pièce de bois
    ou si c'est une pièce en bois de forme libre (ses faces ne se numérotent pas d'avance).
    Transaction « Esquisse de découpe »."""
    blank = blank_of(part)
    with undoable(blank.Document, _SKETCH_TRANSACTION, own=transaction):
        sketch = new_sketch(blank, face)
    return sketch
