# SPDX-License-Identifier: LGPL-2.1-or-later
"""État de référence de l'encombrement du dessin d'une pièce en bois (ADR 0074, spécification
« Réparer les assemblages », § 4.1).

Trois propriétés masquées de la pièce : ``DrawnBounds`` (encombrement courant, écrit par
``execute()``), ``SourceBounds`` (la référence, avec laquelle les assemblages ont été faits) et
``SourceBoundsAxes`` (les axes de cette mesure). Ce module lit leur écart (:func:`reference_state`),
écrit la référence (:func:`accept_reference`, :func:`copy_reference`) et la recale quand
``SourceAxes`` a changé (:func:`realign_reference`). Il ne lit jamais la source de la pièce : les
contrôles se font **après** un recalcul, jamais pendant (les écritures sont alors refusées).

Une copie liée de répétition n'a pas de référence propre : son état est celui de sa source.
"""

from __future__ import annotations

from contextlib import nullcontext
from typing import Any

from freecad.menuiserie.core.drawn_bounds import (
    IDENTITY_TURN,
    Bounds,
    BoundsDeltas,
    bounds_deltas,
    quarter_turn,
    rotated_bounds,
)
from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM, Matrix3
from freecad.menuiserie.features.drawn_bounds_store import read_bounds, write_bounds
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.repeat import is_copy
from freecad.menuiserie.features.solids import rigid_transform

__all__ = [
    "DRAWN_BOUNDS",
    "SOURCE_BOUNDS",
    "SOURCE_BOUNDS_AXES",
    "accept_reference",
    "copy_reference",
    "is_modified",
    "realign_reference",
    "reference_owner",
    "reference_state",
]

DRAWN_BOUNDS = "DrawnBounds"
SOURCE_BOUNDS = "SourceBounds"
SOURCE_BOUNDS_AXES = "SourceBoundsAxes"
_RECOMPUTING = ("Recompute", "Recompute2")


def reference_owner(part: DocumentObject) -> DocumentObject:
    """Pièce qui porte la référence de ``part`` : sa source si c'est une copie liée de répétition
    (détection par ``RepeatSource``), elle-même sinon."""
    if is_copy(part) and part.RepeatSource is not None:
        return part.RepeatSource
    return part


def reference_state(part: DocumentObject) -> BoundsDeltas | None:
    """Écarts de l'encombrement du dessin de ``part`` à sa référence, tournée au besoin avec
    ``SourceAxes`` (lecture seule : rien n'est écrit). ``None`` : « à initialiser », la référence
    ou l'encombrement est absent ou invalide, ou le passage des axes de la référence aux axes
    actuels n'est pas un quart de tour exact."""
    owner = reference_owner(part)
    drawn = read_bounds(owner, DRAWN_BOUNDS)
    reference = _aligned_reference(owner)
    if drawn is None or reference is None:
        return None
    return bounds_deltas(drawn, reference)


def is_modified(part: DocumentObject, tolerance: float = CONTACT_TOLERANCE_MM) -> bool:
    """Vrai si un écart de ``part`` (ou de sa source, pour une copie liée) dépasse ``tolerance``
    (mm). Faux si la référence est à initialiser."""
    state = reference_state(part)
    return state is not None and state.modified(tolerance)


def accept_reference(part: DocumentObject) -> bool:
    """Prend l'état courant pour référence : ``DrawnBounds`` est copiée dans ``SourceBounds`` et
    ``SourceAxes`` dans ``SourceBoundsAxes``, sans que ``onChanged`` y réagisse. Vrai si quelque
    chose a été écrit ; faux si ``DrawnBounds`` est absente ou invalide, si une propriété manque,
    ou pendant un recalcul (rien n'est écrit alors)."""
    drawn = read_bounds(part, DRAWN_BOUNDS)
    return drawn is not None and _store_reference(part, drawn)


def copy_reference(copy: DocumentObject, source: DocumentObject) -> bool:
    """Référence de ``copy`` initialisée à l'état courant de ``source`` (l'encombrement du dessin
    de la source et les axes de ``copy``, recopiés de la source) : sert à la création d'une copie,
    dont ``DrawnBounds`` n'est pas encore calculée. Mêmes conditions que
    :func:`accept_reference`."""
    drawn = read_bounds(source, DRAWN_BOUNDS)
    return drawn is not None and _store_reference(copy, drawn)


def realign_reference(part: DocumentObject) -> bool:
    """Recale la référence de ``part`` si ``SourceAxes`` n'est plus celui de ``SourceBoundsAxes`` :
    tournée de la rotation exacte entre les deux (quart de tour), sinon réinitialisée à l'état
    courant (``DrawnBounds``), sans proposition. Sans effet sur une copie liée (elle n'a pas de
    référence propre), sur une référence absente (initialisée au premier contrôle) ou à jour.
    Vrai si quelque chose a été écrit. À appeler après un recalcul, jamais pendant."""
    if is_copy(part) or _recomputing(part) or SOURCE_BOUNDS_AXES not in part.PropertiesList:
        return False
    reference = read_bounds(part, SOURCE_BOUNDS)
    if reference is None:
        return False
    before, after = _axes(part, SOURCE_BOUNDS_AXES), _axes(part, "SourceAxes")
    if quarter_turn(before, after) == IDENTITY_TURN:
        return False
    rotated = rotated_bounds(reference, before, after)
    return _store_reference(part, read_bounds(part, DRAWN_BOUNDS) if rotated is None else rotated)


def _aligned_reference(owner: DocumentObject) -> Bounds | None:
    """``SourceBounds`` de ``owner`` exprimée dans ses axes actuels (sans rien écrire)."""
    reference = read_bounds(owner, SOURCE_BOUNDS)
    if reference is None or SOURCE_BOUNDS_AXES not in owner.PropertiesList:
        return None
    return rotated_bounds(reference, _axes(owner, SOURCE_BOUNDS_AXES), _axes(owner, "SourceAxes"))


def _axes(part: DocumentObject, name: str) -> Matrix3:
    """Rotation du ``Placement`` ``name`` de ``part``, en lignes de trois coefficients."""
    return rigid_transform(getattr(part, name)).rotation


def _store_reference(part: DocumentObject, bounds: Bounds | None) -> bool:
    """Écrit ``bounds`` (``None`` : référence effacée, donc à initialiser) dans ``SourceBounds`` et
    ``SourceAxes`` dans ``SourceBoundsAxes`` de ``part``, seulement si la valeur change, hors
    recalcul et sans réaction d'``onChanged``."""
    if _recomputing(part) or SOURCE_BOUNDS_AXES not in part.PropertiesList:
        return False
    with _quiet(part):
        written = write_bounds(part, SOURCE_BOUNDS, bounds)
        if part.SourceBoundsAxes != part.SourceAxes:
            part.SourceBoundsAxes = part.SourceAxes
            written = True
    return written


def _recomputing(part: DocumentObject) -> bool:
    """Vrai si ``part`` est en cours de recalcul (aucune écriture alors)."""
    return any(state in part.State for state in _RECOMPUTING)


def _quiet(part: DocumentObject) -> Any:
    """Contexte où les écritures de ``part`` ne sont pas lues comme des changements de
    l'utilisateur (``synchronizing`` du proxy) ; sans effet si le proxy n'en a pas."""
    proxy: Any = getattr(part, "Proxy", None)
    return proxy.synchronizing() if hasattr(proxy, "synchronizing") else nullcontext()
