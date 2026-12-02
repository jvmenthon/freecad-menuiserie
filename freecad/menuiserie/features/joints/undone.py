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

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features import schema
from freecad.menuiserie.features.freecad_types import HIDDEN_READ_ONLY, DocumentObject
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["UNDONE", "UNDONE_SPEC", "prepare_undone", "record_undone", "undone_reason"]

UNDONE: Final = "Undone"
OUTPUT_STATUS: Final = "Output"
UNDONE_SPEC: Final = PropertySpec(
    UNDONE,
    "App::PropertyString",
    "Assemblage",
    QT_TRANSLATE_NOOP(
        "App::Property",
        "Raison pour laquelle l'assemblage est défait (pièces qui ne se touchent plus…), vide "
        "s'il tient. Écrite au recalcul.",
    ),
    default="",
    mode=HIDDEN_READ_ONLY,
)


def prepare_undone(obj: DocumentObject) -> None:
    """``Undone`` ajoutée si elle manque (assemblage d'avant l'ADR 0077, sans changer
    ``Version``), puis statut ``Output`` et mode masqué en lecture seule."""
    schema.add_missing_properties(obj, (UNDONE_SPEC,))
    if OUTPUT_STATUS not in obj.getPropertyStatus(UNDONE):
        obj.setPropertyStatus(UNDONE, OUTPUT_STATUS)
    schema.apply_editor_modes(obj, (UNDONE_SPEC,))


def record_undone(obj: DocumentObject, reason: str) -> None:
    """Raison ``reason`` (vide : l'assemblage tient) écrite seulement si elle change."""
    if UNDONE in obj.PropertiesList and str(obj.Undone) != reason:
        obj.Undone = reason


def undone_reason(obj: DocumentObject) -> str:
    """Raison écrite dans ``Undone`` (vide si l'assemblage tient ou n'a pas la propriété)."""
    if UNDONE not in obj.PropertiesList:
        return ""
    return str(obj.Undone or "").strip()
