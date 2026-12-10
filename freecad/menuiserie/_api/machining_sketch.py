# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse de la façade publique (spécification « Découpes et perçages »
§ 4.2 et § 4.3, ADR 0083, lot U-f).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie._api.machining import show_machining
from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Face, SketchCut, SketchDatum
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_part import blank_or_self
from freecad.menuiserie.features.part_machining import is_sketch_cut
from freecad.menuiserie.features.part_machining_create import (
    check_creation,
    check_update,
    create_machining,
    update_machining,
)
from freecad.menuiserie.features.part_machining_sketch import (
    check_sketch,
    deduced_face,
    is_sketch,
    set_sketch,
    sketch_of,
)
from freecad.menuiserie.features.part_machining_sketch_edit import (
    datums_of,
    new_sketch,
    set_datum,
)
from freecad.menuiserie.features.shaped_part import is_timber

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

_CUT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Découper")
_EDIT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier l'usinage")
_SKETCH_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Esquisse de découpe")
_NOT_A_SKETCH_CUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est pas une découpe par esquisse : set_sketch_cut ne règle que celles-là.",
)
_NO_SKETCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Cette découpe n'a pas d'esquisse (supprimée ou pas encore choisie)."
)
_NOT_A_PART: Final = QT_TRANSLATE_NOOP("Menuiserie", "« {label} » n'est pas une pièce de bois.")


def _blank(part: DocumentObject) -> DocumentObject:
    """Brute de ``part`` (pièce de bois brute ou usinée) ; ``TypeError`` traduite sinon."""
    blank = blank_or_self(part)
    if not is_timber(blank):
        raise TypeError(translated(_NOT_A_PART, {"label": str(getattr(blank, "Label", blank))}))
    return blank


def sketch_face(part: DocumentObject, sketch: DocumentObject) -> Face:
    """Face de la pièce ``part`` (brute ou usinée) que désigne le plan de ``sketch``, parallèle à
    elle à 1° près ; du côté où l'esquisse se trouve (``Z+`` si elle est au milieu). ``TypeError``
    ou ``ValueError`` traduites si ``part`` n'est pas une pièce de bois, si ``sketch`` n'est pas
    une esquisse ou si elle n'est parallèle à aucune face."""
    blank = _blank(part)
    if not is_sketch(sketch):
        return check_sketch(blank, sketch)  # lève la TypeError traduite
    return deduced_face(blank, sketch)


def make_sketch_cut(
    part: DocumentObject,
    sketch: DocumentObject | None = None,
    depth: float = 0.0,
    face: Face = Face.Z_POS,
    *,
    transaction: bool = True,
) -> DocumentObject:
    """Découpe la pièce de bois ``part`` (brute ou usinée) d'après le contour fermé de ``sketch``
    (esquisse Sketcher posée sur une face, parallèle à elle ; les contours intérieurs sont des
    îlots de matière) : crée un objet « Usinage » de famille ``sketch``, l'ajoute à ``Machinings``
    de sa pièce usinée (créée si besoin) et recalcule le document. ``depth`` (0 : débouchant) est
    mesurée depuis la face, **déduite de l'esquisse** si elle est donnée, sinon ``face``. Sans
    esquisse (ou si elle est perdue, vide, ouverte), l'usinage est ignoré et avertit dans la vue
    rapport : jamais d'erreur de recalcul. Renvoie l'usinage.

    ``TypeError`` ou ``ValueError`` traduites, avant toute création, si ``part`` n'est pas une
    pièce de bois, si ``sketch`` n'est pas une esquisse, vient d'un autre document, dépend de la
    pièce usinée (boucle) ou n'est parallèle à aucune face, si ``depth`` est négative ou si
    ``part`` porte déjà 500 usinages. Une seule transaction « Découper » ; avec
    ``transaction=False`` c'est à l'appelant de la ouvrir et de la valider."""
    blank = _blank(part)
    chosen = face if sketch is None else check_sketch(blank, sketch)
    description = SketchCut(chosen, depth)
    doc = check_creation(part, description).Document  # refus avant d'ouvrir la transaction
    with undoable(doc, _CUT_TRANSACTION, own=transaction):
        machining = create_machining(part, description)
        set_sketch(machining, sketch)
        show_machining(machining)
    return machining


def set_sketch_cut(
    machining: DocumentObject,
    *,
    sketch: DocumentObject | None = None,
    depth: float | None = None,
    face: Face | None = None,
    transaction: bool = True,
) -> None:
    """Règle la découpe par esquisse ``machining`` : esquisse remplacée par ``sketch`` (la face est
    alors déduite d'elle), ``depth`` (0 : débouchant) et, sans esquisse nouvelle, ``face`` si
    donnés ; les autres réglages restent. Mêmes refus que :func:`make_sketch_cut`, avant toute
    écriture ; ``TypeError`` si ``machining`` n'est pas une découpe par esquisse. Même transaction
    que :func:`~freecad.menuiserie.api.set_machining`."""
    if not is_sketch_cut(machining):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    chosen = face if face is not None else Face(machining.Face)
    if sketch is not None:
        chosen = check_sketch(machining.Part, sketch, machining)
    description = SketchCut(chosen, machining.Depth.Value if depth is None else depth)
    check_update(machining, description)  # refus avant d'ouvrir la transaction
    with undoable(machining.Document, _EDIT_TRANSACTION, own=transaction):
        update_machining(machining, description)
        if sketch is not None:
            set_sketch(machining, sketch)


def clear_machining_sketch(machining: DocumentObject, *, transaction: bool = True) -> None:
    """Détache l'esquisse de la découpe ``machining`` : sans esquisse, elle est ignorée et
    avertit. ``TypeError`` si ``machining`` n'est pas une découpe par esquisse. Même transaction
    que :func:`set_sketch_cut`."""
    if not is_sketch_cut(machining):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    with undoable(machining.Document, _EDIT_TRANSACTION, own=transaction):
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
    blank = _blank(part)
    with undoable(blank.Document, _SKETCH_TRANSACTION, own=transaction):
        sketch = new_sketch(blank, face)
    return sketch
