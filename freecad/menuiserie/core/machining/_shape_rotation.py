# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rotation d'une forme à la souris (retour de jv du 2026-12-10, maquette E) : une poignée ronde
au bout d'une tige, au-dessus de la forme, tirée autour de son point de pose. Module privé, pur,
pour :mod:`._shape_editor`."""

from __future__ import annotations

import math
from typing import Any, Final

from freecad.menuiserie.core._extrusion import Point2

__all__ = [
    "MAX_ROTATION_DEG",
    "ROTATION_STEP_DEG",
    "STEM_PX",
    "angle_text",
    "dragged_angle",
    "grab_offset",
    "normalized",
    "stem",
    "with_rotation",
]

Values = dict[str, Any]
MAX_ROTATION_DEG: Final = 360.0  # bornes du champ Rotation du panneau
ROTATION_STEP_DEG: Final = 15.0  # aimantation de l'angle ; Maj : au degré
STEM_PX: Final = 36.0  # longueur de la tige au-delà de la forme, à l'écran
ROTATION_PROPERTY: Final = "ShapeRotation"
_MIN_DRAG_MM: Final = 1e-6


def _direction(rotation: float) -> Point2:
    """Direction de la tige : « vers le haut » (sens de v) de la forme tournée de ``rotation``°."""
    angle = math.radians(90.0 + rotation)
    return math.cos(angle), math.sin(angle)


def stem(centre: Point2, rotation: float, radius: float, length: float) -> tuple[Point2, Point2]:
    """Pied et bout de la tige : du bord de la forme (``radius`` mm du point de pose) jusqu'à
    ``length`` mm plus loin, dans le sens de v de la forme tournée."""
    du, dv = _direction(rotation)
    foot = (centre[0] + radius * du, centre[1] + radius * dv)
    tip = (foot[0] + length * du, foot[1] + length * dv)
    return foot, tip


def normalized(angle: float) -> float:
    """``angle`` ramené dans ]-180, 180] degrés."""
    result = math.fmod(angle, 360.0)
    if result <= -180.0:
        result += 360.0
    elif result > 180.0:
        result -= 360.0
    return 0.0 if result == 0 else result


def dragged_angle(centre: Point2, at: Point2, grab: float, fine: bool) -> float | None:
    """Rotation de la forme quand la poignée est tirée en ``at`` autour de ``centre``, ``grab``
    degrés d'écart entre la tige et le curseur à la saisie : aimantée tous les
    :data:`ROTATION_STEP_DEG` degrés, au degré si ``fine``. ``None`` au point de pose même."""
    du, dv = at[0] - centre[0], at[1] - centre[1]
    if math.hypot(du, dv) < _MIN_DRAG_MM:
        return None
    angle = math.degrees(math.atan2(dv, du)) - 90.0 + grab
    step = 1.0 if fine else ROTATION_STEP_DEG
    return normalized(round(angle / step) * step)


def grab_offset(centre: Point2, at: Point2, rotation: float) -> float:
    """Écart, en degrés, entre la tige de la forme tournée de ``rotation``° et le curseur ``at``
    à la saisie : la forme ne saute pas quand le clic n'est pas au centre exact de la poignée."""
    du, dv = at[0] - centre[0], at[1] - centre[1]
    if math.hypot(du, dv) < _MIN_DRAG_MM:
        return 0.0
    return normalized(rotation - (math.degrees(math.atan2(dv, du)) - 90.0))


def with_rotation(values: Values, angle: float) -> Values:
    """``values`` dont la forme est tournée de ``angle`` degrés (sens direct)."""
    return {**values, ROTATION_PROPERTY: round(normalized(angle), 6)}


def angle_text(angle: float) -> str:
    """Angle écrit sur l'étiquette : au degré, au dixième sinon (« 15° », « 7.5° »)."""
    text = f"{round(angle, 1):.1f}".rstrip("0").rstrip(".")
    return ("0" if text in ("", "-0") else text) + "°"
