# SPDX-License-Identifier: LGPL-2.1-or-later
"""Orientation d'une pièce posée perpendiculairement à la face d'une autre pièce (issue #136).

La nouvelle pièce est toujours perpendiculaire à la pièce qui porte la face, et ses axes restent
parallèles aux siens : contre une grande face (épaisseur), la longueur part de la face (normale
sortante) et la largeur reste parallèle à celle de l'autre ; contre un chant (largeur), la
longueur part du chant et l'épaisseur reste parallèle ; contre une extrémité, la longueur suit
l'épaisseur de l'autre pièce (angle droit), la largeur reste parallèle et l'épaisseur de la
nouvelle pièce s'appuie sur la face.
"""

from __future__ import annotations

from freecad.menuiserie.core.geometry import ANGLE_TOLERANCE, Matrix3, Vec3, squared_rotation
from freecad.menuiserie.core.part_model import MAX_DIMENSION_MM, MIN_DIMENSION_MM
from freecad.menuiserie.core.snap._model import Orientation, product
from freecad.menuiserie.core.targets import Frame
from freecad.menuiserie.core.vectors import cross, dot, unit

__all__ = [
    "along_edge",
    "face_section",
    "footprint",
    "owner_aligned_frame",
    "perpendicular_orientation",
]

_LENGTH, _WIDTH, _THICKNESS = 0, 1, 2
_NORMAL_ROW = 2  # ligne « normale sortante » du repère d'appui


def _transposed(matrix: Matrix3) -> Matrix3:
    columns = tuple(zip(*matrix, strict=True))
    return (columns[0], columns[1], columns[2])


def _column(matrix: Matrix3, index: int) -> Vec3:
    return Vec3(matrix[0][index], matrix[1][index], matrix[2][index])


def perpendicular_orientation(support: Matrix3, owner: Matrix3) -> Orientation | None:
    """Orientation (repère local de la nouvelle pièce → repère d'appui) d'une pièce perpendiculaire
    à la face de repère d'appui ``support`` (rotation repère d'appui → document), portée par une
    pièce de rotation ``owner`` (repère local → document).

    ``None`` si la pièce qui porte la face n'est pas d'équerre avec la face (rotation oblique) :
    l'appelant garde alors l'orientation habituelle."""
    seen = squared_rotation(product(_transposed(support), owner))
    if any(value not in (-1.0, 0.0, 1.0) for row in seen for value in row):
        return None
    normal_axis = next(i for i in range(3) if seen[_NORMAL_ROW][i] != 0.0)
    length = Vec3(0.0, 0.0, 1.0)
    if normal_axis == _LENGTH:  # extrémité : angle droit, largeur parallèle à l'autre
        length = _column(seen, _THICKNESS)
        width = _column(seen, _WIDTH)
        thickness = cross(length, width)
    elif normal_axis == _THICKNESS:  # grande face : la largeur reste parallèle à l'autre
        width = _column(seen, _WIDTH)
        thickness = cross(length, width)
    else:  # chant : l'épaisseur reste parallèle à l'autre
        thickness = _column(seen, _THICKNESS)
        width = cross(thickness, length)
    axes = (length, width, thickness)
    rows = [[axis.component(row) for axis in axes] for row in range(3)]
    x, y, z = (Vec3.of(row) for row in rows)
    return Orientation(((x.x, x.y, x.z), (y.x, y.y, y.z), (z.x, z.y, z.z)))


def owner_aligned_frame(frame: Frame, owner: Matrix3) -> Frame | None:
    """``frame`` tourné autour de sa normale pour que ses axes x et y suivent ceux de la pièce de
    rotation ``owner`` (repère local → document) qui porte la face.

    Le repère d'une face non rectangulaire (pièce dessinée à arête oblique) suit le rectangle
    englobant le plus serré, souvent en biais avec la pièce ; la pièce perpendiculaire, elle, se
    pose d'équerre avec la pièce. ``None`` si la normale ne suit aucun axe de la pièce (face en
    biais avec elle : rien à redresser) ou si le repère est déjà d'équerre. L'axe x pris est le
    premier axe de la pièce dans le plan de la face (longueur, sinon largeur) ; le départ
    perpendiculaire choisit ensuite l'arête suivie d'après le clic."""
    columns = [_column(owner, i) for i in range(3)]
    normal_axis = next(
        (i for i, axis in enumerate(columns) if abs(dot(axis, frame.z)) >= 1.0 - ANGLE_TOLERANCE),
        None,
    )
    if normal_axis is None:
        return None
    in_plane = [axis for i, axis in enumerate(columns) if i != normal_axis]
    if any(abs(dot(axis, frame.x)) >= 1.0 - ANGLE_TOLERANCE for axis in in_plane):
        return None
    x = unit(in_plane[0] - frame.z.scaled(dot(in_plane[0], frame.z)))  # exactement dans le plan
    return Frame(frame.origin, x, cross(frame.z, x), frame.z)


def face_section(
    support: Matrix3,
    owner: Matrix3,
    orientation: Orientation,
    extent: tuple[float, float],
    section: tuple[float, float],
    edge_row: int | None = None,
) -> tuple[float, float]:
    """Section (largeur, épaisseur) de la nouvelle pièce posée contre une face d'étendue ``extent``
    (selon les deux premiers axes du repère d'appui ``support``), portée par une pièce de rotation
    ``owner`` et de section ``section``, la nouvelle pièce partant dans l'``orientation`` donnée.

    La pièce garde la section de celle qui porte la face, sauf la largeur quand elle reste
    parallèle à celle de l'autre pièce et dans le plan de la face : elle prend alors l'étendue de la
    face selon cet axe, à l'endroit du clic (sur une pièce dessinée, la face peut être plus petite
    que l'encombrement). Une étendue hors des bornes d'une cote (pointe d'une face triangulaire,
    face démesurée) est ignorée : la largeur de la pièce est gardée. ``edge_row`` : axe d'appui (0
    ou 1) de l'arête la plus proche du clic ; une largeur qui le suit prend l'étendue de la face
    selon lui (la longueur de l'arête), même sur un repère d'appui oblique (arête oblique)."""
    seen = squared_rotation(product(_transposed(support), owner))
    squared = all(value in (-1.0, 0.0, 1.0) for row in seen for value in row)
    if not squared and edge_row is None:
        return section
    # repère d'appui oblique (arête oblique suivie) : la largeur de l'autre pièce n'y compte pas
    owner_width = _column(seen, _WIDTH) if squared else Vec3(0.0, 0.0, 0.0)
    rotation = orientation.rotation()
    new_width, new_thickness = _column(rotation, _WIDTH), _column(rotation, _THICKNESS)
    width, thickness = section
    for row in (0, 1):
        usable = MIN_DIMENSION_MM <= extent[row] <= MAX_DIMENSION_MM
        along = abs(new_width.component(row)) == 1.0
        if usable and along and (row == edge_row or abs(owner_width.component(row)) == 1.0):
            width = extent[row]
        elif usable and along:
            width = min(width, extent[row])  # largeur dans le plan de la face : pas au delà du bord
        elif usable and abs(new_thickness.component(row)) == 1.0:
            thickness = min(thickness, extent[row])  # la place disponible jusqu'à l'arête
    return width, thickness


def footprint(orientation: Orientation, section: tuple[float, float]) -> tuple[float, float]:
    """Emprise (selon les deux premiers axes du repère d'appui) de la nouvelle pièce de section
    ``section`` (largeur, épaisseur) posée dans l'``orientation`` donnée : la taille de la pièce sur
    chacun de ces axes (0 si la longueur de la pièce s'y trouve : jamais à angle droit)."""
    rotation = orientation.rotation()
    width, thickness = _column(rotation, _WIDTH), _column(rotation, _THICKNESS)
    sizes = []
    for row in (0, 1):
        if abs(width.component(row)) == 1.0:
            sizes.append(section[0])
        elif abs(thickness.component(row)) == 1.0:
            sizes.append(section[1])
        else:
            sizes.append(0.0)
    return sizes[0], sizes[1]


_QUARTER_TURN: Matrix3 = (
    (0.0, -1.0, 0.0),
    (1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0),
)  # autour de la normale


def along_edge(orientation: Orientation, row: int) -> Orientation:
    """``orientation`` tournée d'un quart de tour autour de la normale de la face pour que la
    largeur de la pièce suive l'axe d'appui ``row`` (0 ou 1) : l'arête la plus proche du clic.
    Inchangée si la largeur le suit déjà ou si la longueur de la pièce ne part pas de la face
    (extrémité : la pièce y est couchée) ou si ``row`` n'est pas un axe du plan de la face."""
    rotation = orientation.rotation()
    if row not in (0, 1) or abs(_column(rotation, _LENGTH).component(_NORMAL_ROW)) != 1.0:
        return orientation
    if abs(_column(rotation, _WIDTH).component(row)) == 1.0:
        return orientation
    return Orientation(product(_QUARTER_TURN, rotation))
