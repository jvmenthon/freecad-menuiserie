# SPDX-License-Identifier: LGPL-2.1-or-later
"""Écriture des valeurs du panneau « Percer » et « Découper » dans les usinages de ses pièces
(spécification § 7) : la description de chaque usinage par l'API et le jeu des tailles référencées.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from freecad.menuiserie import api
from freecad.menuiserie.core.machining import Drilling, SketchCut, Slot, description_of
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.i18n import translated_errors
from freecad.menuiserie.features.part_machining import read_values

__all__ = ["create_machinings", "write_machinings"]

_GAP_TOLERANCE: Final = 1e-9


def _own_values(
    obj: DocumentObject, values: dict[str, Any], previous: dict[str, Any]
) -> dict[str, Any]:
    """``values`` pour ``obj`` : une cote pilotée par une expression de ``obj`` que la saisie n'a
    pas changée (``previous`` : valeurs d'avant ; le formulaire montre celles de la première
    pièce) garde la valeur de ``obj``, sans quoi l'écrire retirerait l'expression des autres
    pièces (une cote relative se calcule sur chaque brute)."""
    held = [
        name
        for name in expressions_of(obj)
        if name in values and values[name] == previous.get(name)
    ]
    return {**values, **{name: read_values(obj)[name] for name in held}} if held else values


def _write_gaps(obj: DocumentObject, values: dict[str, Any]) -> None:
    """Jeu des tailles référencées de ``obj`` : celui saisi (le champ d'une taille référencée
    règle le jeu)."""
    for slot in (Slot.LENGTH, Slot.WIDTH):
        reference = api.machining_reference(obj, slot)
        gap = float(values[slot.gap_property])
        if reference is not None and abs(reference.gap - gap) > _GAP_TOLERANCE:
            api.set_machining_reference(
                obj, slot, reference.target, reference.face, gap, transaction=False
            )


def write_machinings(
    machinings: Sequence[DocumentObject], values: dict[str, Any], previous: dict[str, Any] | None
) -> None:
    """``values`` écrites dans chaque usinage, par l'API, dans la transaction ouverte ; les
    descriptions sont toutes contrôlées avant la première écriture (``ValueError`` traduite)."""
    with translated_errors():
        descriptions = [
            description_of(_own_values(obj, values, previous or {})) for obj in machinings
        ]
    fixed = values.get(FIXED_PROPERTY)  # cotes fixées (lot C-b), gardées si absentes
    for obj, description in zip(machinings, descriptions, strict=True):
        api.set_machining(obj, description, fixed=fixed, transaction=False)
        _write_gaps(obj, values)


def create_machinings(parts: Sequence[DocumentObject], values: dict[str, Any]) -> list[str]:
    """Un usinage par pièce de ``parts``, aux valeurs de départ ``values``, dans la transaction de
    la commande ; rend leurs noms. Un refus (``TypeError``, ``ValueError``) se propage et abandonne
    la transaction."""
    with translated_errors():
        description = description_of(values)
    names = []
    for part in parts:
        if isinstance(description, Drilling):
            created = api.make_drilling(part, description, transaction=False)
        elif isinstance(description, SketchCut):
            created = api.make_sketch_cut(
                part, depth=description.depth, face=description.face, transaction=False
            )
        else:
            created = api.make_cutout(part, description, transaction=False)
        names.append(created.Name)
    return names
