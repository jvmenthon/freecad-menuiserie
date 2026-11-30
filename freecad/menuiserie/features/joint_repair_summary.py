# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résumé lisible des pièces modifiées d'une réparation, pour le panneau « Réparer les
assemblages » (ADR 0074, spécification § 8) : « Tablette » : longueur +10 mm (côté droit), et ses
copies de répétition. Aucune écriture dans le document, aucun import de ``FreeCADGui``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.drawn_bounds import FaceDeltas
from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_model import GroupPlan, Modified, RepairPlan
from freecad.menuiserie.features.joint_repair_scope import ALIGNED
from freecad.menuiserie.features.repeat import copies_of
from freecad.menuiserie.features.thickness_common import length_text, quoted
from freecad.menuiserie.kit.resolve import AXIS_COUNT

__all__ = ["ModifiedLine", "modified_lines"]

_LINE: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} : {changes}")
_GROWTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "{axis} {amount} ({side})")
_SLID: Final = QT_TRANSLATE_NOOP("Menuiserie", "dessin déplacé de {amount} ({side})")
_ONE_COPY: Final = QT_TRANSLATE_NOOP("Menuiserie", "et sa copie")
_COPIES: Final = QT_TRANSLATE_NOOP("Menuiserie", "et ses {count} copies")
# Cotes de la pièce, par axe local (0, 1, 2).
_AXES: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "longueur"),
    QT_TRANSLATE_NOOP("Menuiserie", "largeur"),
    QT_TRANSLATE_NOOP("Menuiserie", "épaisseur"),
)
# Côté de la pièce selon la direction de sa face dans le document : (axe, signe) -> libellé.
_SIDES: Final = {
    (0, 1): QT_TRANSLATE_NOOP("Menuiserie", "côté droit"),
    (0, -1): QT_TRANSLATE_NOOP("Menuiserie", "côté gauche"),
    (1, 1): QT_TRANSLATE_NOOP("Menuiserie", "côté arrière"),
    (1, -1): QT_TRANSLATE_NOOP("Menuiserie", "côté avant"),
    (2, 1): QT_TRANSLATE_NOOP("Menuiserie", "côté haut"),
    (2, -1): QT_TRANSLATE_NOOP("Menuiserie", "côté bas"),
}
# Pièce en biais : le côté est dit sur la pièce elle-même.
_OWN_SIDES: Final = (
    QT_TRANSLATE_NOOP("Menuiserie", "extrémité basse"),
    QT_TRANSLATE_NOOP("Menuiserie", "extrémité haute"),
)


@dataclass(frozen=True)
class ModifiedLine:
    """Une pièce modifiée : ce qui a changé (``text``) et ses copies liées (``copies``, vide s'il
    n'y en a pas)."""

    text: str
    copies: str


def modified_lines(plan: RepairPlan) -> tuple[ModifiedLine, ...]:
    """Une ligne par pièce modifiée du plan, dans l'ordre des groupes."""
    return tuple(_line(group, item) for group in plan.groups for item in group.modified)


def _line(group: GroupPlan, item: Modified) -> ModifiedLine:
    changes = ", ".join(_changes(item))
    text = translated(_LINE, {"label": quoted(item.part), "changes": changes})
    count = sum(len(copies_of(repeat, item.part)) for repeat in group.repeats)
    return ModifiedLine(text, _copies_text(count))


def _copies_text(count: int) -> str:
    if count <= 0:
        return ""
    return translated(_ONE_COPY) if count == 1 else translated(_COPIES, {"count": str(count)})


def _changes(item: Modified) -> list[str]:
    """Écarts de chaque axe de la pièce : un texte par face déplacée, ou par glissement."""
    found: list[str] = []
    for axis, deltas in enumerate(item.deltas.axes):
        found.extend(_axis_changes(item.part, axis, deltas))
    return found


def _axis_changes(part: DocumentObject, axis: int, deltas: FaceDeltas) -> list[str]:
    low_moved = abs(deltas.low) > CONTACT_TOLERANCE_MM
    high_moved = abs(deltas.high) > CONTACT_TOLERANCE_MM
    if low_moved and high_moved and abs(deltas.low - deltas.high) <= CONTACT_TOLERANCE_MM:
        side = _side_text(part, axis, deltas.high > 0)
        return [translated(_SLID, {"amount": length_text(deltas.high), "side": side})]
    found = []
    if low_moved:  # face basse : elle s'éloigne (grandit) en reculant
        found.append(_growth_text(part, axis, False, -deltas.low))
    if high_moved:
        found.append(_growth_text(part, axis, True, deltas.high))
    return found


def _growth_text(part: DocumentObject, axis: int, high: bool, growth: float) -> str:
    """Cote de l'axe ``axis`` changée de ``growth`` (mm) du côté de sa face haute ou basse."""
    sign = "+" if growth > 0 else "-"
    params = {
        "axis": translated(_AXES[axis]),
        "amount": sign + length_text(growth),
        "side": _side_text(part, axis, high),
    }
    return translated(_GROWTH, params)


def _side_text(part: DocumentObject, axis: int, high: bool) -> str:
    """Côté de la face haute ou basse de l'axe local ``axis`` : celui qu'elle regarde dans le
    document si elle est tournée vers un axe, sinon son extrémité."""
    unit = App.Vector(*(1.0 if k == axis else 0.0 for k in range(AXIS_COUNT)))
    direction = part.Placement.Rotation.multVec(unit)
    if not high:
        direction = direction * -1.0
    components = (direction.x, direction.y, direction.z)
    for index, value in enumerate(components):
        if abs(value) > ALIGNED:
            return translated(_SIDES[(index, 1 if value > 0 else -1)])
    return translated(_OWN_SIDES[1 if high else 0])
