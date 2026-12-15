# SPDX-License-Identifier: LGPL-2.1-or-later
"""Propriété ``HardwareReference`` des assemblages de quincaillerie (ADR 0033).

Elle mémorise l'identifiant de la référence du catalogue posée, pour la liste d'achat.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from freecad.menuiserie.core.hardware import HARDWARE_JOINT_KINDS, joint_params, params_match
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.features.freecad_types import READ_ONLY, restoring_or_undoing
from freecad.menuiserie.features.hardware import get_catalog
from freecad.menuiserie.features.schema import PropertySpec

__all__ = [
    "HARDWARE_REFERENCE_PROPERTY",
    "HARDWARE_REFERENCE_SPEC",
    "drop_outdated_reference",
    "hardware_reference_specs",
]

HARDWARE_REFERENCE_PROPERTY: Final = "HardwareReference"
HARDWARE_REFERENCE_SPEC: Final = PropertySpec(
    "HardwareReference",
    "App::PropertyString",
    "Assemblage",
    QT_TRANSLATE_NOOP(
        "App::Property",
        "Identifiant de la référence du catalogue de quincaillerie posée (liste d'achat). Vide : "
        "cotes réglées à la main.",
    ),
    mode=READ_ONLY,
)


def hardware_reference_specs(kind: JointKind) -> tuple[PropertySpec, ...]:
    """Propriété de référence pour un assemblage de quincaillerie, rien sinon."""
    return (HARDWARE_REFERENCE_SPEC,) if kind in HARDWARE_JOINT_KINDS else ()


def drop_outdated_reference(
    joint: Any, prop: str, kind: JointKind, property_of: Callable[[str], str]
) -> None:
    """Efface ``HardwareReference`` de ``joint`` quand la propriété ``prop``, qui vient de changer,
    est une cote que fixe la référence et qu'elle ne la respecte plus : la liste d'achat ne cite
    plus une référence qui ne correspond plus aux cotes réglées. ``property_of`` donne le nom de
    la propriété d'un paramètre. Sans effet pendant une restauration, une annulation ou
    l'écriture de la référence elle-même."""
    if kind not in HARDWARE_JOINT_KINDS or prop == HARDWARE_REFERENCE_PROPERTY:
        return
    if restoring_or_undoing(joint):
        return
    reference = str(getattr(joint, HARDWARE_REFERENCE_PROPERTY, ""))
    item = get_catalog().find(reference) if reference else None
    if item is None:
        return
    try:
        fixed = joint_params(item, kind)
    except ValueError:  # famille qui ne se pose plus comme ce type d'assemblage
        return
    names = {property_of(name): name for name in fixed}
    if prop not in names:
        return
    if any(not hasattr(joint, property_of(name)) for name in fixed):
        return  # propriété pas encore ajoutée (migration d'un ancien fichier)
    values = {
        name: getattr(value, "Value", value)
        for name in fixed
        if not isinstance(fixed[name], str)
        for value in (getattr(joint, property_of(name)),)
    }
    if not params_match(item, kind, values):
        setattr(joint, HARDWARE_REFERENCE_PROPERTY, "")
