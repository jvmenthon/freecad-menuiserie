# SPDX-License-Identifier: LGPL-2.1-or-later
"""Limites d'un glissement à la souris (B4, B5, B6 bis) : axes qu'une formule de l'utilisateur
fige, cotes qu'une poignée peut tirer, crans d'épaisseur d'un panneau. Sorties de
``part_drag`` (taille du module), qui les réexporte. Aucun import de ``FreeCADGui``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.geometry import ANGLE_TOLERANCE
from freecad.menuiserie.core.magnet import Blocker
from freecad.menuiserie.core.thickness_steps import thickness_steps
from freecad.menuiserie.core.user_dimensions import listed_thicknesses
from freecad.menuiserie.features import user_dimensions
from freecad.menuiserie.features.distance import AXES, distances_touching
from freecad.menuiserie.features.drag_blockers import blocked_sizes
from freecad.menuiserie.features.freecad_types import DocumentObject, expressions_of
from freecad.menuiserie.features.furniture_bindings import workshop_expressions
from freecad.menuiserie.features.library import get_library
from freecad.menuiserie.features.shaped_part import is_shaped_part
from freecad.menuiserie.features.snap_geometry import to_vec3
from freecad.menuiserie.features.thickness_common import SIZE_PROPS
from freecad.menuiserie.features.wood_part_schema import part_kind

__all__ = ["PLACEMENT_BASE", "DragLimits", "drag_limits", "panel_steps"]

PLACEMENT_BASE: Final = ("Placement.Base.x", "Placement.Base.y", "Placement.Base.z")
_WHOLE_PLACEMENT: Final = ("Placement", "Placement.Base")


@dataclass(frozen=True)
class DragLimits:
    """Ce qu'un glissement a le droit de faire sur une pièce brute.

    ``fixed_axes`` : axes de la pièce (0 = X, 1 = Y, 2 = Z) dont une formule **de
    l'utilisateur** pilote la position (aucune flèche) ; ``resizable_axes`` : axes dont une
    poignée est permise (l'axe 2, l'épaisseur : massif, ou panneau par crans d'épaisseur
    standard, :func:`panel_steps`), vide si la pièce est verrouillée (``Locked``, ADR 0019) ou en
    bois (cotes du dessin, #87) ; ``locked_sizes`` : les autres axes, chacun avec la raison
    traduite (titre, explication, piste) de sa poignée grisée (ADR 0068)."""

    fixed_axes: frozenset[int] = frozenset()
    resizable_axes: frozenset[int] = frozenset()
    locked_sizes: tuple[tuple[int, Blocker], ...] = ()


def _solid(part: DocumentObject) -> bool:
    """Vrai si la brute ``part`` est du massif : son épaisseur se tire librement (Q4). Celle d'un
    panneau (contreplaqué, MDF, mélaminé) va par crans (:func:`panel_steps`)."""
    # is_panel est une propriété : la règle Semgrep la prend à tort pour une méthode non appelée.
    # nosemgrep: python.lang.maintainability.is-function-without-parentheses
    return not part_kind(part, None).is_panel


def panel_steps(part: DocumentObject) -> tuple[float, ...]:
    """Crans (mm, croissants) de l'épaisseur tirée à la souris de la brute ``part`` : épaisseurs
    standard de son matériau et épaisseurs personnelles **de ce matériau** (ADR 0073), si c'est un
    panneau ; vide pour le massif (épaisseur libre) ou un panneau sans aucune épaisseur (jv,
    2026-11-26 et 2026-11-29, ADR 0021)."""
    if _solid(part):
        return ()
    personal = user_dimensions.read_dimensions().thicknesses_of(_material_id(part))
    return thickness_steps(listed_thicknesses(_standard(part), personal))  # règle du menu


def _material_id(part: DocumentObject) -> str:
    return str(getattr(part, "MaterialId", ""))


def _standard(part: DocumentObject) -> tuple[float, ...]:
    material = get_library().find(_material_id(part))
    return material.thicknesses if material is not None else ()


def _stepped(part: DocumentObject) -> bool:
    """Vrai si le panneau ``part`` a des crans ; le fichier personnel n'est lu que si son
    matériau n'a aucune épaisseur standard (appelé à chaque pas de la souris)."""
    return bool(_standard(part)) or bool(panel_steps(part))


def _thickness_mm(part: DocumentObject) -> float:
    """Épaisseur de la brute ``part`` en mm (0 si elle n'en a pas), citée par l'infobulle."""
    return float(getattr(getattr(part, "Thickness", None), "Value", 0.0))


def _user_expressions(part: DocumentObject) -> set[str]:
    return set(expressions_of(part)) - set(workshop_expressions(part))


def _coordinates(axis: int, rotation: App.Rotation) -> set[int]:
    """Coordonnées du ``Placement`` (0 = x…) que déplacer la pièce sur son axe ``axis`` change."""
    unit = [App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)][axis]
    direction = rotation.multVec(unit)
    return {i for i in range(3) if abs(to_vec3(direction).component(i)) > ANGLE_TOLERANCE}


def _fixed_coordinates(user: set[str]) -> set[int]:
    if user & set(_WHOLE_PLACEMENT):
        return {0, 1, 2}
    return {i for i, path in enumerate(PLACEMENT_BASE) if path in user}


def _driven_gap_coordinates(part: DocumentObject) -> set[int]:
    """Axes (0 = X…) des Distances gardées de ``part`` dont ``Value`` porte une expression : le
    suivi n'y touche pas (:func:`follow_distances`), la pièce glissée reviendrait au recalcul."""
    return {
        AXES.index(distance.Axis)
        for distance in distances_touching(part.Document, {part.Name})
        if "Value" in expressions_of(distance) and distance.Axis in AXES
    }


def drag_limits(part: DocumentObject) -> DragLimits:
    """Limites du glissement de la brute ``part`` (B4, B5, B6 bis) d'après ses formules **de
    l'utilisateur**, sur la pièce ou sur la ``Value`` de l'une de ses Distances gardées (les
    liaisons de l'atelier sont mises de côté, donc ne comptent pas)."""
    user = _user_expressions(part)
    coordinates = _fixed_coordinates(user) | _driven_gap_coordinates(part)
    rotation = part.Placement.Rotation
    fixed = frozenset(i for i in range(3) if _coordinates(i, rotation) & coordinates)
    blocked = blocked_sizes(
        locked=bool(getattr(part, "Locked", False)),
        shaped=is_shaped_part(part),
        formulas=tuple(prop in user for prop in SIZE_PROPS),
        fixed=fixed,
        panel=not _solid(part) and not _stepped(part),  # panneau sans aucun cran
        thickness=_thickness_mm(part),
    )
    resizable = frozenset(range(3)) - {axis for axis, _ in blocked}
    return DragLimits(fixed, resizable, blocked)
