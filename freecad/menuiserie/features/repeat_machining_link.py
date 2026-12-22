# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lien d'un usinage recopié vers son usinage d'origine (répétition, ADR 0090).

Module feuille, lu par les modules des usinages sans qu'ils connaissent la répétition : la règle de
recopie elle-même est dans :mod:`.repeat_machinings`. Contrat de persistance (ADR 0003) : le nom
de la propriété ``RepeatMachining`` ne change jamais.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import READ_ONLY, DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.schema import PropertySpec

__all__ = [
    "PROPERTY",
    "SPEC",
    "check_not_copied",
    "first_origin_of",
    "origin_of",
    "sketch_host",
]

PROPERTY: Final = "RepeatMachining"
SPEC: Final = PropertySpec(
    PROPERTY,
    "App::PropertyLinkGlobal",
    "Répétition",
    QT_TRANSLATE_NOOP(
        "App::Property", "Usinage d'origine dont celui-ci est la copie liée (répétition)."
    ),
    mode=READ_ONLY,
)
# ``PartMachining.TYPE``, écrit ici pour garder le module feuille (test unitaire d'égalité).
_MACHINING_TYPE: Final = "Menuiserie::PartMachining"
_COPIED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » est la copie d'un usinage de « {part} » : modifiez l'usinage d'origine, les "
    "copies suivent.",
)


def origin_of(machining: DocumentObject) -> DocumentObject | None:
    """Usinage d'origine de ``machining`` s'il est recopié par une répétition, ``None`` sinon (ou
    si le lien d'un document abîmé vise autre chose qu'un usinage)."""
    origin: DocumentObject | None = getattr(machining, PROPERTY, None)
    if getattr(getattr(origin, "Proxy", None), "TYPE", None) != _MACHINING_TYPE:
        return None
    return origin


def first_origin_of(machining: DocumentObject) -> DocumentObject:
    """Usinage à modifier pour changer ``machining`` : son origine (l'origine de celle-ci si elle
    est elle-même une copie, répétition dans un ensemble répété), lui-même s'il n'est pas
    recopié."""
    seen = {machining.Name}
    while (origin := origin_of(machining)) is not None and origin.Name not in seen:
        seen.add(origin.Name)
        machining = origin
    return machining


def check_not_copied(machining: DocumentObject) -> None:
    """``ValueError`` traduite si ``machining`` est une copie liée : ses paramètres sont ceux de
    l'usinage d'origine, une écriture serait perdue au recalcul."""
    if origin_of(machining) is None:
        return
    part = first_origin_of(machining).Part
    params = {
        "label": quoted_value(machining.Label),
        "part": "" if part is None else quoted_value(part.Label),
    }
    raise ValueError(translated(_COPIED, params))


def sketch_host(machining: DocumentObject) -> DocumentObject | None:
    """Pièce par rapport à laquelle l'esquisse de ``machining`` est placée : la sienne ou, pour un
    usinage recopié, celle de l'usinage d'origine (l'esquisse n'est dessinée qu'une fois ; elle
    découpe la copie au même endroit que l'original)."""
    part: DocumentObject | None = first_origin_of(machining).Part
    return part
