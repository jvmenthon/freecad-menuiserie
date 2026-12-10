# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblages à recalculer quand un Std Part change de ``Placement`` (ADR 0054)."""

from __future__ import annotations

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joints.base import is_joint
from freecad.menuiserie.features.joints.frames import STD_PART, frame_containers

__all__ = ["touch_framed_joints"]


def touch_framed_joints(part: DocumentObject) -> None:
    """Touche les assemblages entre conteneurs différents dont le repère passe par le Std Part
    ``part`` dont le ``Placement`` vient de changer ; ils se recalculent au prochain recalcul.

    Un déplacement de Std Part ne touche pas les pièces qu'il contient, et un lien de
    l'assemblage vers le Std Part ferait un cycle (le Std Part contient l'assemblage). L'appel
    vient donc de l'observateur de ``gui/drag`` (ADR 0007 : pas d'observateur dans ``features``).
    """
    if getattr(part, "TypeId", "") != STD_PART:
        return
    for obj in part.Document.Objects:
        if not is_joint(obj) or obj.HostPart is None or obj.GuestPart is None:
            continue
        if any(holder == part for holder in frame_containers(obj.HostPart, obj.GuestPart)):
            obj.touch()
