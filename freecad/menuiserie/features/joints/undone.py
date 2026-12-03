# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblage défait (ADR 0077) : sa raison traduite est gardée dans la propriété ``Undone`` de
l'assemblage au lieu d'une erreur de recalcul de FreeCAD (ni trace, ni notification).

``Undone`` est masquée, en lecture seule et de statut ``Output`` : ``execute()`` l'écrit sur son
propre objet, seulement si elle change, sans rien remettre à recalculer (exception de l'ADR 0020
étendue). Lecture : :func:`.feasible.joint_problem`. Contrat de persistance (ADR 0003) : nom et
type de la propriété figés.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features import schema
from freecad.menuiserie.features.freecad_types import HIDDEN_READ_ONLY, DocumentObject
from freecad.menuiserie.features.i18n import console_text, translated
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["UNDONE", "UNDONE_SPEC", "prepare_undone", "record_undone", "undone_reason"]

UNDONE: Final = "Undone"
UNDONE_TYPE: Final = "App::PropertyString"
OUTPUT_STATUS: Final = "Output"
_HOLDS: Final = QT_TRANSLATE_NOOP("Menuiserie", "l'assemblage tient de nouveau.")
UNDONE_SPEC: Final = PropertySpec(
    UNDONE,
    UNDONE_TYPE,
    "Assemblage",
    QT_TRANSLATE_NOOP(
        "App::Property",
        "Raison pour laquelle l'assemblage est défait (pièces qui ne se touchent plus…), vide "
        "s'il tient. Écrite au recalcul.",
    ),
    default="",
    mode=HIDDEN_READ_ONLY,
)


def _has_undone(obj: DocumentObject) -> bool:
    """Vrai si ``obj`` porte ``Undone`` du bon type (une propriété de même nom et d'un autre
    type, ajoutée par un script ou un fichier retouché, est ignorée)."""
    return UNDONE in obj.PropertiesList and obj.getTypeIdOfProperty(UNDONE) == UNDONE_TYPE


def prepare_undone(obj: DocumentObject) -> None:
    """``Undone`` ajoutée si elle manque (assemblage d'avant l'ADR 0077, sans changer
    ``Version``), puis statut ``Output`` et mode masqué en lecture seule."""
    schema.add_missing_properties(obj, (UNDONE_SPEC,))
    if not _has_undone(obj):
        return
    if OUTPUT_STATUS not in obj.getPropertyStatus(UNDONE):
        obj.setPropertyStatus(UNDONE, OUTPUT_STATUS)
    schema.apply_editor_modes(obj, (UNDONE_SPEC,))


def record_undone(obj: DocumentObject, reason: str) -> None:
    """Raison ``reason`` (vide : l'assemblage tient) écrite seulement si elle change, et notée
    dans le journal de FreeCAD (``PrintLog`` : ni erreur, ni notification)."""
    if not _has_undone(obj) or str(obj.Undone) == reason:
        return
    obj.Undone = reason
    state = reason or translated(_HOLDS)
    App.Console.PrintLog(console_text(f"{quoted_value(obj.Label)} : {state}"))


def undone_reason(obj: DocumentObject) -> str:
    """Raison écrite dans ``Undone`` (vide si l'assemblage tient ou n'a pas la propriété)."""
    if not _has_undone(obj):
        return ""
    return str(obj.Undone or "").strip()
