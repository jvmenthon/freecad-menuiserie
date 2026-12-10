# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fabrique et suppression des usinages d'une pièce (spécification « Découpes et perçages »,
ADR 0083).

La fabrique valide tout avant de créer quoi que ce soit (pièce de bois, plafond d'usinages,
usinage possible aux cotes de la pièce), crée l'usinage, puis la pièce usinée de la brute si
besoin. Ni transaction ni recalcul : c'est à l'appelant de les faire.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    ContourCut,
    Description,
    PartSize,
    check_contour,
    description_solids,
    values_from_description,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.machined_part import (
    ensure_machined_part,
    has_tools,
    is_machined_part,
    machined_part_of,
    remove_machined_part,
)
from freecad.menuiserie.features.machined_plans import MAX_MACHININGS
from freecad.menuiserie.features.part_machining import (
    LABEL,
    OBJECT_NAME,
    PartMachining,
    description_of_machining,
    is_part_machining,
    machining_solids,
    referenced_description,
    write_values,
)
from freecad.menuiserie.features.shaped_part import is_timber
from freecad.menuiserie.features.wood_part_record import dimensions_of

__all__ = [
    "check_creation",
    "check_update",
    "create_machining",
    "described_machinings",
    "machinings_of",
    "remove_machining",
    "update_machining",
]

_NOT_A_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est ni une pièce de bois ni sa pièce usinée."
)
_NOT_A_MACHINING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas un usinage de l'atelier Menuiserie."
)
_TOO_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La pièce « {label} » porte déjà {maximum} usinages, le maximum."
)


def machinings_of(part: DocumentObject) -> list[DocumentObject]:
    """Usinages de la pièce ``part`` (brute ou usinée), vide s'il n'y en a pas."""
    blank = part.Base if is_machined_part(part) else part
    machined = None if blank is None else machined_part_of(blank)
    if machined is None:
        return []
    return [item for item in getattr(machined, "Machinings", ()) if is_part_machining(item)]


def described_machinings(part: DocumentObject) -> list[tuple[DocumentObject, Description]]:
    """Usinages possibles de la pièce ``part`` (brute ou usinée) avec leur description, dans
    l'ordre de la liste. Un usinage impossible (valeur refusée, entièrement hors de la pièce)
    est ignoré, comme au calcul de la pièce usinée : il se signale lui-même."""
    found: list[tuple[DocumentObject, Description]] = []
    for item in machinings_of(part):
        try:
            description = description_of_machining(item)
            machining_solids(item)
        except ValueError:
            continue
        found.append((item, description))
    return found


def _blank_of(part: DocumentObject) -> DocumentObject:
    """Pièce de bois brute de ``part`` (brute ou usinée) ; ``TypeError`` traduite sinon."""
    blank = part.Base if is_machined_part(part) else part
    if not is_timber(blank):
        label = quoted_value(getattr(part, "Label", part))
        raise TypeError(translated(_NOT_A_PART, {"label": label}))
    return blank


def _checked(blank: DocumentObject, description: Description) -> None:
    """``ValueError`` traduite si l'usinage est impossible aux cotes de ``blank`` (valeur hors
    bornes, entièrement hors de la pièce)."""
    with translated_errors():
        dimensions = dimensions_of(blank)
        size = PartSize(dimensions.length, dimensions.width, dimensions.thickness)
        if isinstance(description, ContourCut):
            check_contour(description, size)  # points dans la brute, contour simple
        description_solids(size, description)


def check_creation(part: DocumentObject, description: Description) -> DocumentObject:
    """Pièce de bois brute de ``part`` si on peut lui ajouter l'usinage ``description`` ;
    ``TypeError`` ou ``ValueError`` traduites sinon (pas une pièce de bois, déjà 500 usinages,
    usinage impossible à ses cotes). N'écrit rien : à appeler avant d'ouvrir une transaction."""
    blank = _blank_of(part)
    _checked(blank, description)
    existing = machined_part_of(blank)
    if existing is not None and len(existing.Machinings) >= MAX_MACHININGS:
        params = {"label": quoted_value(blank.Label), "maximum": str(MAX_MACHININGS)}
        raise ValueError(translated(_TOO_MANY, params))
    return blank


def check_update(machining: DocumentObject, description: Description) -> None:
    """``TypeError`` ou ``ValueError`` traduites si ``machining`` n'est pas un usinage ou si
    ``description`` est impossible à la pièce ; n'écrit rien."""
    _require_machining(machining)
    _checked(_blank_of(machining.Part), referenced_description(machining, description))


def create_machining(part: DocumentObject, description: Description) -> DocumentObject:
    """Crée l'usinage ``description`` (un perçage ou une découpe, série comprise) de la pièce de
    bois ``part`` (brute ou usinée), l'ajoute à ``Machinings`` de sa pièce usinée, créée si besoin.

    Mêmes refus que :func:`check_creation`, avant toute création."""
    blank = check_creation(part, description)
    obj = blank.Document.addObject("Part::FeaturePython", OBJECT_NAME)
    PartMachining(obj)
    container = blank.getParentGeoFeatureGroup()
    if container is not None:
        container.addObject(obj)
    obj.Part = blank
    write_values(obj, values_from_description(description))
    obj.Label = translated(LABEL)
    machined = ensure_machined_part(blank)
    machined.Machinings = [*machined.Machinings, obj]
    return obj


def update_machining(machining: DocumentObject, description: Description) -> None:
    """Remplace la description de ``machining`` (même validation et mêmes refus que
    :func:`create_machining`, avant toute écriture). Sans recalcul ni transaction.
    ``TypeError`` traduite si ``machining`` n'est pas un usinage."""
    check_update(machining, description)
    write_values(machining, values_from_description(description))


def _require_machining(obj: DocumentObject) -> None:
    if not is_part_machining(obj):
        raise TypeError(translated(_NOT_A_MACHINING, {"label": quoted_value(obj.Label)}))


def remove_machining(machining: DocumentObject) -> None:
    """Supprime l'usinage ``machining`` ; la pièce usinée disparaît aussi (et la brute est
    réaffichée) quand il ne lui reste ni assemblage, ni profil, ni usinage. Sans transaction ni
    recalcul. ``TypeError`` traduite si ``machining`` n'est pas un usinage."""
    _require_machining(machining)
    blank = machining.Part
    machined = None if blank is None else machined_part_of(blank)
    machining.Document.removeObject(machining.Name)
    if machined is not None and not has_tools(machined):
        remove_machined_part(machined)
