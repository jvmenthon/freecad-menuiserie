# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinage décrit en mots de menuisier : « 4 trous Ø 5 prof. 12, pas 32 (Parement) ».

Module privé, pur. Les mots sont des gabarits marqués pour ``lupdate`` que l'appelant traduit en
passant sa fonction ``translate`` (comme ``core/cutlist``) ; sans elle, le texte est français. Les
cotes sont écrites au dixième, à la française. Si les cotes de la pièce sont données, la position
d'un perçage seul et le pas d'une série répartie entre deux marges sont écrits aussi.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from freecad.menuiserie.core._validation import decimal_text
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._anchor import Anchored
from freecad.menuiserie.core.machining._contour_cut import ContourCut
from freecad.menuiserie.core.machining._cutout_params import CornerKind, Cutout, CutoutFamily
from freecad.menuiserie.core.machining._drilling import Drilling
from freecad.menuiserie.core.machining._faces import Face, PartSize, face_frame
from freecad.menuiserie.core.machining._footprint import Footprint
from freecad.menuiserie.core.machining._holes import COUNTERBORE_DEPTH_MM, HoleFamily
from freecad.menuiserie.core.machining._series import Series, SeriesKind
from freecad.menuiserie.core.machining._shapes import ArcMode, ShapeKind, ShapeParams
from freecad.menuiserie.core.machining._sketch_cut import SketchCut
from freecad.menuiserie.core.machining._summary import element_count

__all__ = ["FACE_NAMES", "machining_text"]

Translate = Callable[[str], str]
Words = tuple[str, str]  # singulier, pluriel (textes à traduire)

FACE_NAMES: Final = {
    Face.Z_POS: QT_TRANSLATE_NOOP("Menuiserie", "Parement"),
    Face.Z_NEG: QT_TRANSLATE_NOOP("Menuiserie", "Contre-parement"),
    Face.Y_POS: QT_TRANSLATE_NOOP("Menuiserie", "Chant 1"),
    Face.Y_NEG: QT_TRANSLATE_NOOP("Menuiserie", "Chant 2"),
    Face.X_POS: QT_TRANSLATE_NOOP("Menuiserie", "Bout 1"),
    Face.X_NEG: QT_TRANSLATE_NOOP("Menuiserie", "Bout 2"),
}
_HOLE_WORDS: Final[dict[HoleFamily, Words]] = {
    HoleFamily.HOLE: (
        QT_TRANSLATE_NOOP("Menuiserie", "trou"),
        QT_TRANSLATE_NOOP("Menuiserie", "trous"),
    ),
    HoleFamily.COUNTERBORE: (
        QT_TRANSLATE_NOOP("Menuiserie", "trou lamé"),
        QT_TRANSLATE_NOOP("Menuiserie", "trous lamés"),
    ),
    HoleFamily.COUNTERSINK: (
        QT_TRANSLATE_NOOP("Menuiserie", "trou fraisé"),
        QT_TRANSLATE_NOOP("Menuiserie", "trous fraisés"),
    ),
}
_FAMILY_WORDS: Final[dict[CutoutFamily, Words]] = {
    CutoutFamily.OPENING: (
        QT_TRANSLATE_NOOP("Menuiserie", "lumière"),
        QT_TRANSLATE_NOOP("Menuiserie", "lumières"),
    ),
    CutoutFamily.EDGE_CUT: (
        QT_TRANSLATE_NOOP("Menuiserie", "découpe de bord"),
        QT_TRANSLATE_NOOP("Menuiserie", "découpes de bord"),
    ),
    CutoutFamily.NOTCH: (
        QT_TRANSLATE_NOOP("Menuiserie", "encoche"),
        QT_TRANSLATE_NOOP("Menuiserie", "encoches"),
    ),
}
_SHAPE_WORDS: Final[dict[ShapeKind, Words]] = {
    ShapeKind.RECTANGLE: (
        QT_TRANSLATE_NOOP("Menuiserie", "rectangle"),
        QT_TRANSLATE_NOOP("Menuiserie", "rectangle"),
    ),
    ShapeKind.ROUND: (
        QT_TRANSLATE_NOOP("Menuiserie", "ronde"),
        QT_TRANSLATE_NOOP("Menuiserie", "rondes"),
    ),
    ShapeKind.OBLONG: (
        QT_TRANSLATE_NOOP("Menuiserie", "oblongue"),
        QT_TRANSLATE_NOOP("Menuiserie", "oblongues"),
    ),
    ShapeKind.TRIANGLE: (
        QT_TRANSLATE_NOOP("Menuiserie", "triangle"),
        QT_TRANSLATE_NOOP("Menuiserie", "triangle"),
    ),
    ShapeKind.POLYGON: (
        QT_TRANSLATE_NOOP("Menuiserie", "polygone"),
        QT_TRANSLATE_NOOP("Menuiserie", "polygone"),
    ),
    ShapeKind.ARC: (
        QT_TRANSLATE_NOOP("Menuiserie", "segment de disque"),
        QT_TRANSLATE_NOOP("Menuiserie", "segment de disque"),
    ),
    ShapeKind.SECTOR: (
        QT_TRANSLATE_NOOP("Menuiserie", "secteur"),
        QT_TRANSLATE_NOOP("Menuiserie", "secteur"),
    ),
    ShapeKind.POINTS: (
        QT_TRANSLATE_NOOP("Menuiserie", "polygone"),
        QT_TRANSLATE_NOOP("Menuiserie", "polygone"),
    ),
}
_THROUGH_HOLE: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "débouchant"),
    QT_TRANSLATE_NOOP("Menuiserie", "débouchants"),
)
_THROUGH: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "débouchante"),
    QT_TRANSLATE_NOOP("Menuiserie", "débouchantes"),
)
_STOPPED_GROOVE: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "rainure arrêtée"),
    QT_TRANSLATE_NOOP("Menuiserie", "rainures arrêtées"),
)
_RUNNING_GROOVE: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "rainure filante"),
    QT_TRANSLATE_NOOP("Menuiserie", "rainures filantes"),
)
_ROUND_CORNER: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "coin arrondi"),
    QT_TRANSLATE_NOOP("Menuiserie", "coins arrondis"),
)
_CHAMFER: Final[Words] = (
    QT_TRANSLATE_NOOP("Menuiserie", "pan coupé"),
    QT_TRANSLATE_NOOP("Menuiserie", "pans coupés"),
)
_DEPTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "prof. {depth}")
_STEP: Final = QT_TRANSLATE_NOOP("Menuiserie", "pas {step}")
_GRID: Final = QT_TRANSLATE_NOOP("Menuiserie", "en grille {columns} \u00d7 {rows}")
_AT: Final = QT_TRANSLATE_NOOP("Menuiserie", "à {position}")
_SINK_ANGLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "à {angle}°")
_AT_CORNER: Final = QT_TRANSLATE_NOOP("Menuiserie", "au coin")
_AT_EDGE: Final = QT_TRANSLATE_NOOP("Menuiserie", "sur un bord")
_INNER_RADIUS: Final = QT_TRANSLATE_NOOP("Menuiserie", "angles intérieurs R {radius}")
_ROUND_ENDS: Final = QT_TRANSLATE_NOOP("Menuiserie", "bouts ronds")
_SIDES: Final = QT_TRANSLATE_NOOP("Menuiserie", "{sides} côtés")
_FLATS: Final = QT_TRANSLATE_NOOP("Menuiserie", "sur plats {size}")
_CHORD: Final = QT_TRANSLATE_NOOP("Menuiserie", "corde {chord}, flèche {sagitta}")
_POINTS: Final = QT_TRANSLATE_NOOP("Menuiserie", "{count} points")
_FOOTPRINT: Final = QT_TRANSLATE_NOOP("Menuiserie", "empreinte de {names}, jeu {gap}")
_FOOTPRINT_ALONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "empreinte, jeu {gap}")
_SKETCH: Final = QT_TRANSLATE_NOOP("Menuiserie", "découpe d'après esquisse {name}")
_CONTOUR: Final = QT_TRANSLATE_NOOP("Menuiserie", "contour à {count} points")
_SKETCH_ALONE: Final = QT_TRANSLATE_NOOP("Menuiserie", "découpe d'après esquisse")
_AND: Final = QT_TRANSLATE_NOOP("Menuiserie", "{head} et {last}")
_TIMES: Final = " \u00d7 "
_DIAMETER: Final = "\u00d8"


def _mm(value: float) -> str:
    """Cote au dixième, écrite à la française (« 58,5 »)."""
    rounded = round(value, 1)
    return decimal_text(0.0 if rounded == 0 else rounded)


def _word(words: Words, count: int, translate: Translate) -> str:
    return translate(words[0] if count == 1 else words[1])


def _fill(template: str, translate: Translate, **values: str) -> str:
    return translate(template).format_map(values)


def _depth(depth: float, words: Words, count: int, translate: Translate) -> str:
    """« débouchante », ou « prof. 12 » pour une profondeur donnée."""
    if depth == 0.0:
        return _word(words, count, translate)
    return _fill(_DEPTH, translate, depth=_mm(depth))


def _steps(series: Series, face: Face, size: PartSize | None) -> list[float]:
    """Pas de la série sur chaque axe utilisé par plus d'un élément ; celui d'une répartition
    entre deux marges se calcule avec les cotes de la pièce (omis sans elles)."""
    frame = face_frame(face)
    extents = frame.extent(size) if size is not None else (0.0, 0.0)
    found = []
    for spacing, extent in zip(series.spacings, extents, strict=True):
        if spacing.count < 2:
            continue
        if spacing.step > 0:
            found.append(spacing.step)
        elif size is not None:
            found.append((extent - spacing.margin_start - spacing.margin_end) / (spacing.count - 1))
    return found


def _series_text(series: Series, face: Face, size: PartSize | None, translate: Translate) -> str:
    """« en grille 2 x 3, pas 32 x 64 » ou « pas 32 » ; vide pour un élément seul."""
    parts = []
    if series.kind is SeriesKind.GRID:
        columns, rows = series.counts
        parts.append(_fill(_GRID, translate, columns=str(columns), rows=str(rows)))
    steps = _steps(series, face, size)
    if steps:
        parts.append(_fill(_STEP, translate, step=_TIMES.join(_mm(step) for step in steps)))
    return ", ".join(parts)


def _position(
    anchors: tuple[Anchored, Anchored], face: Face, size: PartSize | None, translate: Translate
) -> str:
    """« à x 50 y 15 » : le point coté, depuis le coin du repère local (axes de la face)."""
    if size is None:
        return ""
    frame = face_frame(face)
    extents = frame.extent(size)
    axes = "xyz"
    text = " ".join(
        f"{axes[axis]} {_mm(anchor.resolve(extent))}"
        for axis, anchor, extent in zip((frame.u, frame.v), anchors, extents, strict=True)
    )
    return _fill(_AT, translate, position=text)


def _hole_sizes(description: Drilling, translate: Translate) -> str:
    """« Ø 5 », « Ø 8 / Ø 16 x 3 » (lamage) ou « Ø 5 / Ø 10 à 90° » (fraisure)."""
    params = description.params
    hole = f"{_DIAMETER} {_mm(params.diameter)}"
    if description.family is HoleFamily.COUNTERBORE:
        wide = params.counterbore_diameter or 2.0 * params.diameter
        depth = params.counterbore_depth or COUNTERBORE_DEPTH_MM
        return f"{hole} / {_DIAMETER} {_mm(wide)}{_TIMES}{_mm(depth)}"
    if description.family is HoleFamily.COUNTERSINK:
        wide = params.countersink_diameter or 2.0 * params.diameter
        angle = _fill(_SINK_ANGLE, translate, angle=_mm(params.countersink_angle))
        return f"{hole} / {_DIAMETER} {_mm(wide)} {angle}"
    return hole


def _joined(*parts: str) -> str:
    return ", ".join(part for part in parts if part)


def _counted(head: str, count: int) -> str:
    """``head`` précédé du nombre d'éléments s'il y en a plusieurs."""
    return head if count == 1 else f"{count} {head}"


def _where(description: Drilling | Cutout, size: PartSize | None, translate: Translate) -> str:
    """Position d'un usinage seul (« à x 50 y 15 »), vide pour une série."""
    if description.series.kind is not SeriesKind.SINGLE:
        return ""
    return _position((description.u, description.v), description.face, size, translate)


def _drilling_text(description: Drilling, size: PartSize | None, translate: Translate) -> str:
    count = element_count(description)
    noun = _word(_HOLE_WORDS[description.family], count, translate)
    depth = _depth(description.params.depth, _THROUGH_HOLE, count, translate)
    head = _counted(f"{noun} {_hole_sizes(description, translate)} {depth}", count)
    series = _series_text(description.series, description.face, size, translate)
    return _joined(head, series, _where(description, size, translate))


def _polygon_sizes(params: ShapeParams, translate: Translate) -> str:
    sides = _fill(_SIDES, translate, sides=str(params.sides))
    if params.across_flats:
        return f"{sides}, {_fill(_FLATS, translate, size=_mm(params.diameter))}"
    return f"{sides} {_DIAMETER} {_mm(params.diameter)}"


def _box_sizes(kind: ShapeKind, params: ShapeParams) -> str:
    text = f"{_mm(params.length)}{_TIMES}{_mm(params.width)}"
    radius = params.corner_radius
    return f"{text} R {_mm(radius)}" if kind is ShapeKind.RECTANGLE and radius else text


def _shape_sizes(kind: ShapeKind, params: ShapeParams, translate: Translate) -> str:
    """Cotes de la forme : « 100 x 50 », « Ø 50 », « R 50 90° »..."""
    if kind in (ShapeKind.RECTANGLE, ShapeKind.OBLONG, ShapeKind.TRIANGLE):
        return _box_sizes(kind, params)
    if kind is ShapeKind.ROUND:
        return f"{_DIAMETER} {_mm(params.diameter)}"
    if kind is ShapeKind.POLYGON:
        return _polygon_sizes(params, translate)
    if kind is ShapeKind.POINTS:
        return _fill(_POINTS, translate, count=str(len(params.points)))
    if kind is ShapeKind.ARC and params.arc_mode is ArcMode.CHORD:
        return _fill(_CHORD, translate, chord=_mm(params.chord), sagitta=_mm(params.sagitta))
    return f"R {_mm(params.radius)} {_mm(params.angle)}\u00b0"


def _opening_text(description: Cutout, size: PartSize | None, translate: Translate) -> str:
    count = element_count(description)
    noun = _word(_FAMILY_WORDS[description.family], count, translate)
    shape = _word(_SHAPE_WORDS[description.shape], count, translate)
    sizes = _shape_sizes(description.shape, description.params, translate)
    depth = _depth(description.depth, _THROUGH, count, translate)
    head = _counted(f"{noun} {shape} {sizes} {depth}", count)
    series = _series_text(description.series, description.face, size, translate)
    return _joined(head, series, _where(description, size, translate))


def _notch_text(description: Cutout, size: PartSize | None, translate: Translate) -> str:
    count = element_count(description)
    notch = description.notch
    noun = _word(_FAMILY_WORDS[CutoutFamily.NOTCH], count, translate)
    corner = notch.side.free_axis is None
    place = translate(_AT_CORNER if corner else _AT_EDGE)
    depth = _depth(description.depth, _THROUGH, count, translate)
    head = _counted(f"{noun} {_mm(notch.length)}{_TIMES}{_mm(notch.width)} {place} {depth}", count)
    radius = _fill(_INNER_RADIUS, translate, radius=_mm(notch.inner_radius))
    series = _series_text(description.series, description.face, size, translate)
    return _joined(head, radius if notch.inner_radius else "", series)


def _groove_text(description: Cutout, size: PartSize | None, translate: Translate) -> str:
    count = element_count(description)
    groove = description.groove
    stopped = groove.start_distance > 0 or groove.end_distance > 0
    noun = _word(_STOPPED_GROOVE if stopped else _RUNNING_GROOVE, count, translate)
    if description.depth == 0.0:
        sizes = f"{_mm(groove.width)} {_word(_THROUGH, count, translate)}"
    else:
        sizes = f"{_mm(groove.width)}{_TIMES}{_mm(description.depth)}"
    head = _counted(f"{noun} {sizes}", count)
    ends = translate(_ROUND_ENDS) if stopped and groove.round_ends else ""
    series = _series_text(description.series, description.face, size, translate)
    return _joined(head, ends, series)


def _corner_text(description: Cutout, _size: PartSize | None, translate: Translate) -> str:
    count = len(description.corner.corners)
    corner = description.corner
    if corner.kind is CornerKind.ROUND:
        noun = _word(_ROUND_CORNER, count, translate)
        sizes = f"R {_mm(corner.radius)}"
    else:
        noun = _word(_CHAMFER, count, translate)
        sizes = f"{_mm(corner.distance_u)}{_TIMES}{_mm(corner.distance_v)}"
    return _counted(f"{noun} {sizes}", count)


def _names_text(names: tuple[str, ...], translate: Translate) -> str:
    """« A », « A et B » ou « A, B et C »."""
    if len(names) < 2:
        return "".join(names)
    return _fill(_AND, translate, head=", ".join(names[:-1]), last=names[-1])


def _footprint_text(description: Footprint, translate: Translate) -> str:
    """« empreinte de Montant gauche, jeu 0,5 » ; « prof. 10 (Parement) » si elle est borgne :
    la face ne compte que pour la mesurer."""
    gap = _mm(description.gap)
    if description.through:
        names = _names_text(description.through, translate)
        head = _fill(_FOOTPRINT, translate, names=names, gap=gap)
    else:
        head = _fill(_FOOTPRINT_ALONE, translate, gap=gap)
    if description.depth == 0.0:
        return head
    depth = _fill(_DEPTH, translate, depth=_mm(description.depth))
    return f"{head}, {depth} ({translate(FACE_NAMES[description.face])})"


def _sketch_text(description: SketchCut, translate: Translate) -> str:
    """« découpe d'après esquisse Rosace, prof. 10 (Parement) » ; sans profondeur : débouchante."""
    if description.sketch:
        head = _fill(_SKETCH, translate, name=description.sketch)
    else:
        head = translate(_SKETCH_ALONE)
    if description.depth > 0.0:
        head = f"{head}, {_fill(_DEPTH, translate, depth=_mm(description.depth))}"
    return f"{head} ({translate(FACE_NAMES[description.face])})"


_CUTOUT_TEXTS: Final = {
    CutoutFamily.OPENING: _opening_text,
    CutoutFamily.EDGE_CUT: _opening_text,
    CutoutFamily.NOTCH: _notch_text,
    CutoutFamily.GROOVE: _groove_text,
    CutoutFamily.CORNER: _corner_text,
}


def machining_text(
    description: Drilling | Cutout | Footprint | SketchCut | ContourCut,
    translate: Translate = str,
    size: PartSize | None = None,
) -> str:
    """L'usinage en mots de menuisier, face nommée à la fin : « 4 trous Ø 5 prof. 12, pas 32
    (Parement) ». ``translate`` traduit chaque mot (gabarit français marqué pour lupdate) ;
    ``size`` : cotes de la pièce, pour écrire la position d'un perçage seul et le pas d'une
    série répartie entre deux marges."""
    if isinstance(description, ContourCut):  # « contour à 6 points (Parement) »
        head = _fill(_CONTOUR, translate, count=str(len(description.points)))
        return f"{head} ({translate(FACE_NAMES[description.face])})"
    if isinstance(description, SketchCut):
        return _sketch_text(description, translate)
    if isinstance(description, Footprint):
        return _footprint_text(description, translate)
    if isinstance(description, Drilling):
        body = _drilling_text(description, size, translate)
    else:
        body = _CUTOUT_TEXTS[description.family](description, size, translate)
    return f"{body} ({translate(FACE_NAMES[description.face])})"
