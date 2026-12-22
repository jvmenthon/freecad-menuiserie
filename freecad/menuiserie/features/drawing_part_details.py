# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages et lignes de notes d'une pièce de bois pour son plan, d'après les plans de ses
assemblages (extrait de :mod:`~freecad.menuiserie.features.drawing_parts`)."""

from __future__ import annotations

from typing import Any, Final

from freecad.menuiserie.core.drawing import (
    Machining,
    MachiningItem,
    MachiningKind,
    NoteLine,
    bevel_line,
    joint_note_lines,
    machining_name,
    machinings,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.drawing_tooling import tooling_notes
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.base import is_joint, plan_for, resolved_for
from freecad.menuiserie.features.machined_part import machined_part_of

__all__ = ["part_details", "size_of"]

_WITH: Final = QT_TRANSLATE_NOOP("Menuiserie", "{kind} avec « {other} »")
_KINDS: Final = {
    "host_cuts": MachiningKind.CUT,
    "host_additions": MachiningKind.ADDED,
    "guest_cuts": MachiningKind.CUT,
    "guest_trims": MachiningKind.CUT,
    "guest_additions": MachiningKind.ADDED,
}


def size_of(blank: DocumentObject) -> tuple[float, float, float]:
    """Longueur, largeur et épaisseur (mm) de la pièce de bois ``blank``."""
    return (
        float(blank.Length.Value),
        float(blank.Width.Value),
        float(blank.Thickness.Value),
    )


def _joint_label(joint: DocumentObject, blank: DocumentObject) -> str:
    """« Queue d'aronde avec « Côté » » : le type d'assemblage et l'autre pièce."""
    other = joint.GuestPart if joint.HostPart == blank else joint.HostPart
    kind = translated(str(getattr(joint.Proxy, "LABEL", "")))
    return translated(_WITH, {"kind": kind, "other": str(getattr(other, "Label", ""))})


def _groups(plan: Any, joint: DocumentObject, blank: DocumentObject) -> list[tuple[str, Any]]:
    """Groupes de formes du plan qui usinent ``blank`` : (nom du groupe, formes)."""
    names: list[str] = []
    if joint.HostPart == blank:
        names += ["host_cuts", "host_additions"]
    if joint.GuestPart == blank:
        names += ["guest_cuts", "guest_trims", "guest_additions"]
    return [(name, getattr(plan, name)) for name in names]


def part_details(blank: DocumentObject) -> tuple[list[Machining], list[NoteLine]]:
    """Usinages de la pièce de bois ``blank`` d'après les plans de ses assemblages, et les
    lignes propres à chaque assemblage (angle des queues d'aronde, onglet, tourillons, bouts
    coupés en biais). Un assemblage impossible est ignoré (il signale lui-même son erreur)."""
    machined = machined_part_of(blank)
    if machined is None:
        return [], []
    items: list[MachiningItem] = []
    notes: list[NoteLine] = []
    for joint in machined.Joints:
        if not is_joint(joint):
            continue
        try:
            plan = plan_for(joint)
            values = resolved_for(joint)
        except ValueError:
            continue
        label = _joint_label(joint, blank)
        kind = joint.Proxy.KIND
        for group, solids in _groups(plan, joint, blank):
            name = machining_name(kind, group, bool(getattr(joint, "TailsOnHost", False)))
            items.extend((label, solid, _KINDS[group], name) for solid in solids)
        notes.extend(joint_note_lines(label, values, joint.HostPart == blank))
        if joint.GuestPart == blank:
            for bevel in plan.guest_bevels:
                face = (bevel.face.index, bevel.face.sign)
                line = bevel_line(label, face, bevel.saw_angles())
                if line is not None:
                    notes.append(line)
    notes.extend(tooling_notes(blank, size_of(blank)))
    return machinings(items, size_of(blank)), notes
