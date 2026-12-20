# SPDX-License-Identifier: LGPL-2.1-or-later
"""Valeurs du panneau « Percer » et « Découper » : lecture, écriture et contrôle (spécification
§ 7).

Module privé, pur. Les valeurs du formulaire sont le dictionnaire à plat des propriétés de
l'usinage (:func:`~._properties.values_from_description`) : le panneau les lit dans ses champs,
les rend à l'objet « Usinage » par l'API et les relit de l'objet pour modifier un usinage. Rien ici
n'écrit dans un document.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any, Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._contour_cut import ContourCut
from freecad.menuiserie.core.machining._cutout_params import Corner, Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._errors import MachiningError
from freecad.menuiserie.core.machining._faces import Face, PartSize
from freecad.menuiserie.core.machining._footprint import Footprint
from freecad.menuiserie.core.machining._form import Mode
from freecad.menuiserie.core.machining._form_layout import series_axis, uses_position
from freecad.menuiserie.core.machining._presets import system32
from freecad.menuiserie.core.machining._properties import (
    PROPERTY_DEFAULTS,
    Description,
    description_from_values,
    description_solids,
    is_drilling_family,
    values_from_description,
)
from freecad.menuiserie.core.machining._series import SeriesDirection
from freecad.menuiserie.core.machining._shapes import ShapeKind
from freecad.menuiserie.core.machining._sketch_cut import SKETCH_FAMILY, SketchCut

__all__ = [
    "GROOVE_DEPTH_MM",
    "Values",
    "check_values",
    "corner_flags",
    "corners_from_flags",
    "default_values",
    "description_of",
    "format_points",
    "mode_of",
    "normalized",
    "parse_points",
    "system32_values",
    "with_family",
    "with_shape",
]

Values = dict[str, Any]
Point = tuple[float, float, float]  # (u, v, rayon)

GROOVE_DEPTH_MM: Final = 8.0  # profondeur d'une rainure arrêtée neuve (spécification § 4.2)
DEFAULT_POINTS: Final[tuple[Point, ...]] = ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (50.0, 60.0, 0.0))
SYSTEM32_COUNT: Final = 5
_NOT_IN_FORM: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une empreinte se règle avec la commande « Empreinte », pas ici."
)
_BAD_POINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ligne {line} des points : écrivez « x ; y » ou « x ; y ; rayon » (en mm)."
)


def mode_of(values: Values) -> Mode:
    """Commande qui règle ``values`` : « Percer » pour un perçage, « Découper » sinon."""
    return Mode.DRILL if is_drilling_family(str(values["Family"])) else Mode.CUT


def default_values(mode: Mode) -> Values:
    """Valeurs d'un usinage neuf : trou Ø 8 débouchant pour « Percer », lumière rectangulaire de
    100 x 50 débouchante pour « Découper », centrés sur le parement."""
    fresh: Description = Drilling() if mode is Mode.DRILL else Cutout()
    values = {**PROPERTY_DEFAULTS, **values_from_description(fresh)}
    return {key: list(value) if isinstance(value, list) else value for key, value in values.items()}


def with_family(values: Values, family: str) -> Values:
    """``values`` pour la famille ``family`` : la profondeur de la rainure arrêtée devient celle par
    défaut (8 mm) en y entrant, et redevient « débouchant » en en sortant ; les formes à points
    reçoivent un triangle de départ."""
    result = dict(values)
    result["Family"] = family
    was = values["Family"] == CutoutFamily.GROOVE.value
    now = family == CutoutFamily.GROOVE.value
    if was != now:
        result["Depth"] = GROOVE_DEPTH_MM if now else 0.0
    return normalized(result)


def with_shape(values: Values, kind: str) -> Values:
    """``values`` avec la forme ``kind`` ; « Points » reçoit un triangle de départ s'il n'a pas
    encore de points."""
    result = dict(values)
    result["ShapeKind"] = kind
    if kind == ShapeKind.POINTS.value and not result["ShapePoints"]:
        result["ShapePoints"] = list(DEFAULT_POINTS)
    return result


def normalized(values: Values) -> Values:
    """``values`` cohérentes : l'axe d'une ligne est celui que la famille permet (rainure,
    encoche de bord) et une série interdite (coin, encoche de coin) est retirée."""
    result = dict(values)
    allowed = uses_position(result)
    if not any(allowed) or str(result["Family"]) == SKETCH_FAMILY:
        result["SeriesKind"] = "single"
    elif not all(allowed):
        result["SeriesDirection"] = series_axis(result)
        if result["SeriesKind"] == "grid":
            result["SeriesKind"] = "line"
    return result


def system32_values(values: Values, count: int = SYSTEM32_COUNT) -> Values:
    """``values`` d'une ligne système 32 (trous Ø 5 borgnes de 12 mm, pas de 32 mm, le premier à
    37 mm du chant) sur la face de ``values``."""
    preset = system32(Face(values["Face"]), count, SeriesDirection.U)
    return {**values, **values_from_description(preset)}


def description_of(values: Values) -> Drilling | Cutout | SketchCut:
    """Description du calcul d'après ``values`` (une ``SketchCut`` pour la découpe par esquisse) ;
    ``MachiningError`` si une valeur est refusée ou si ``values`` décrit une empreinte ou un contour
    (ils ont leur propre commande)."""
    description = description_from_values(normalized(values))
    if isinstance(description, Footprint | ContourCut):
        raise MachiningError(_NOT_IN_FORM, {})
    return description


def check_values(values: Values, size: PartSize) -> None:
    """``MachiningError`` si l'usinage de ``values`` est impossible sur une pièce de cotes
    ``size`` (valeur hors bornes, entièrement hors de la pièce)."""
    description_solids(size, description_of(values))


def corner_flags(values: Values) -> dict[str, bool]:
    """Coins traités (valeur de :class:`Corner` → coché) d'après ``Corners``."""
    chosen = set(values["Corners"])
    return {corner.value: corner.value in chosen for corner in Corner}


def corners_from_flags(flags: dict[str, bool]) -> list[str]:
    """Valeur de ``Corners`` d'après les coins cochés, dans l'ordre de :class:`Corner`."""
    return [corner.value for corner in Corner if flags.get(corner.value, False)]


def format_points(points: Iterable[Sequence[float]]) -> str:
    """Un sommet par ligne : « u ; v » ou « u ; v ; rayon » si le rayon n'est pas nul."""
    lines = []
    for point in points:
        u, v, radius = (*point, 0.0)[:3]
        fields = [f"{u:g}", f"{v:g}"] + ([f"{radius:g}"] if radius else [])
        lines.append(" ; ".join(fields))
    return "\n".join(lines)


def parse_points(text: str) -> list[Point]:
    """Sommets (u, v, rayon) lus dans ``text``, un par ligne (champs séparés par « ; » ou des
    espaces, virgule décimale permise) ; les lignes vides sont ignorées. ``MachiningError`` si une
    ligne n'a pas deux ou trois nombres."""
    points: list[Point] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        fields = line.replace(";", " ").replace(",", ".").split()
        try:
            numbers = [float(field) for field in fields]
        except ValueError:
            numbers = []
        if not 2 <= len(numbers) <= 3:
            raise MachiningError(_BAD_POINT, {"line": str(number)})
        u, v, radius = (*numbers, 0.0)[:3]
        points.append((u, v, radius))
    return points
