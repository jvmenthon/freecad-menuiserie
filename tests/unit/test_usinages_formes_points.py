# SPDX-License-Identifier: LGPL-2.1-or-later
"""Polygone par points, ancrage, rotation et bornes des formes (suite de test_usinages_formes).
10 ; lot U-b)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Arc, Section, Segment
from freecad.menuiserie.core.machining import (
    MAX_POINTS,
    MAX_SIZE_MM,
    MIN_SIZE_MM,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    Vertex,
    shape_section,
)
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    NOT_FINITE,
    OFFSET_TOO_LARGE,
    POINTS_COUNT,
    RADIUS_TOO_LARGE,
    RADIUS_TOO_SMALL,
    SHAPE_TOO_LARGE,
    SHAPE_TOO_SMALL,
)
from tests.unit.aides_usinages import refused

ORIGIN = ShapeAnchor.ORIGIN


def section(kind: ShapeKind, **params: Any) -> Section:
    """Contour de la forme ``kind``, ancré au centre de sa boîte sauf indication."""
    return shape_section(kind, ShapeParams(**params))


def box(section_: Section) -> tuple[tuple[float, float], tuple[float, float]]:
    low, high = section_.bounds()
    return (round(low[0], 6) + 0.0, round(low[1], 6) + 0.0), (
        round(high[0], 6) + 0.0,
        round(high[1], 6) + 0.0,
    )


def arcs(section_: Section) -> list[Arc]:
    return [element for element in section_.elements if isinstance(element, Arc)]


def segments(section_: Section) -> list[Segment]:
    return [element for element in section_.elements if isinstance(element, Segment)]


# --- polygone par points -------------------------------------------------------------------


def vertices(*points: tuple[float, ...]) -> tuple[Vertex, ...]:
    return tuple(Vertex(*point) for point in points)


def test_polygone_par_points_direct_ou_retourne() -> None:
    corners = ((0.0, 0.0), (80.0, 0.0), (80.0, 30.0), (0.0, 30.0))
    forward = section(ShapeKind.POINTS, points=vertices(*corners), anchor=ORIGIN)
    backward = section(ShapeKind.POINTS, points=vertices(*corners[::-1]), anchor=ORIGIN)
    assert forward.area() == backward.area() == pytest.approx(2400.0)


def test_polygone_par_points_rayon_a_un_sommet() -> None:
    result = section(
        ShapeKind.POINTS,
        points=vertices((0.0, 0.0), (80.0, 0.0), (80.0, 30.0, 10.0), (0.0, 30.0)),
        anchor=ORIGIN,
    )
    assert len(arcs(result)) == 1
    assert result.area() == pytest.approx(2400.0 - (4 - math.pi) / 4 * 100.0)


def test_polygone_par_points_origine_des_points_saisis() -> None:
    result = section(
        ShapeKind.POINTS, points=vertices((10.0, 20.0), (50.0, 20.0), (30.0, 60.0)), anchor=ORIGIN
    )
    assert box(result) == ((10.0, 20.0), (50.0, 60.0))


def test_polygone_par_points_concave() -> None:
    ell = vertices((0, 0), (60, 0), (60, 20), (20, 20), (20, 60), (0, 60))
    assert section(ShapeKind.POINTS, points=ell).area() == pytest.approx(2000.0)


def test_polygone_par_points_qui_se_recoupe_refuse() -> None:
    with refused(CONTOUR_INVALID):
        section(ShapeKind.POINTS, points=vertices((0, 0), (10, 10), (10, 0), (0, 10)))


@pytest.mark.parametrize(
    "points",
    [(), ((0, 0), (10, 0)), tuple((float(i), float(i * i)) for i in range(MAX_POINTS + 1))],
)
def test_polygone_par_points_nombre_de_points(points: tuple[tuple[float, float], ...]) -> None:
    with refused(POINTS_COUNT):
        section(ShapeKind.POINTS, points=vertices(*points))


def test_polygone_par_points_au_maximum_de_points() -> None:
    ring = tuple(
        (
            50.0 * math.cos(2 * math.pi * i / MAX_POINTS),
            50.0 * math.sin(2 * math.pi * i / MAX_POINTS),
        )
        for i in range(MAX_POINTS)
    )
    assert section(ShapeKind.POINTS, points=vertices(*ring)).area() > 7000.0


def test_polygone_par_points_alignes_ou_confondus() -> None:
    with refused(CONTOUR_INVALID):
        section(ShapeKind.POINTS, points=vertices((0, 0), (10, 0), (20, 0)))
    with refused(CONTOUR_INVALID):
        section(ShapeKind.POINTS, points=vertices((0, 0), (10, 0), (10, 0), (10, 10)))


def test_polygone_par_points_rayon_de_sommet_hors_bornes() -> None:
    with refused(RADIUS_TOO_LARGE):
        section(ShapeKind.POINTS, points=vertices((0, 0), (20, 0), (20, 20, 25), (0, 20)))
    with refused(RADIUS_TOO_SMALL):
        section(ShapeKind.POINTS, points=vertices((0, 0), (20, 0), (20, 20, 0.05), (0, 20)))


def test_sommet_hors_bornes_ou_non_fini() -> None:
    with refused(OFFSET_TOO_LARGE):
        Vertex(10_001.0, 0.0)
    with refused(NOT_FINITE):
        Vertex(0.0, math.nan)
    with refused(NOT_FINITE):
        Vertex(0.0, 0.0, math.inf)


# --- ancrage -------------------------------------------------------------------------------

RECTANGLE = {"length": 100.0, "width": 50.0}


@pytest.mark.parametrize(
    ("anchor", "low", "high"),
    [
        (ShapeAnchor.CENTER, (-50.0, -25.0), (50.0, 25.0)),
        (ShapeAnchor.ORIGIN, (0.0, 0.0), (100.0, 50.0)),
        (ShapeAnchor.U_START, (0.0, -25.0), (100.0, 25.0)),
        (ShapeAnchor.U_END, (-100.0, -25.0), (0.0, 25.0)),
        (ShapeAnchor.V_START, (-50.0, 0.0), (50.0, 50.0)),
        (ShapeAnchor.V_END, (-50.0, -50.0), (50.0, 0.0)),
        (ShapeAnchor.CORNER_START_START, (0.0, 0.0), (100.0, 50.0)),
        (ShapeAnchor.CORNER_END_START, (-100.0, 0.0), (0.0, 50.0)),
        (ShapeAnchor.CORNER_START_END, (0.0, -50.0), (100.0, 0.0)),
        (ShapeAnchor.CORNER_END_END, (-100.0, -50.0), (0.0, 0.0)),
    ],
)
def test_point_d_ancrage_est_a_l_origine(
    anchor: ShapeAnchor, low: tuple[float, float], high: tuple[float, float]
) -> None:
    assert box(section(ShapeKind.RECTANGLE, anchor=anchor, **RECTANGLE)) == (low, high)


def test_ancrage_sur_la_boite_englobante_d_un_arc() -> None:
    result = section(ShapeKind.ARC, chord=100.0, sagitta=20.0, anchor=ShapeAnchor.V_START)
    assert box(result) == ((-50.0, 0.0), (50.0, 20.0))  # milieu de la corde


def test_origine_du_rond_et_du_secteur_est_le_centre() -> None:
    assert box(section(ShapeKind.ROUND, diameter=20.0, anchor=ORIGIN)) == (
        (-10.0, -10.0),
        (10.0, 10.0),
    )
    assert box(section(ShapeKind.SECTOR, radius=20.0, angle=90.0, anchor=ORIGIN)) == (
        (0.0, 0.0),
        (20.0, 20.0),
    )


# --- rotation ------------------------------------------------------------------------------


def test_rotation_de_90_degres_autour_du_centre() -> None:
    result = section(ShapeKind.RECTANGLE, rotation=90.0, **RECTANGLE)
    low, high = box(result)
    assert low == pytest.approx((-25.0, -50.0)) and high == pytest.approx((25.0, 50.0))
    assert result.area() == pytest.approx(5000.0)


def test_rotation_autour_du_point_d_ancrage() -> None:
    result = section(
        ShapeKind.RECTANGLE, rotation=90.0, anchor=ShapeAnchor.CORNER_START_START, **RECTANGLE
    )
    low, high = box(result)
    assert low == pytest.approx((-50.0, 0.0)) and high == pytest.approx((0.0, 100.0))


def test_rotation_de_45_degres_agrandit_l_encombrement() -> None:
    low, high = box(section(ShapeKind.RECTANGLE, rotation=45.0, **RECTANGLE))
    assert high[0] - low[0] == pytest.approx((100.0 + 50.0) / math.sqrt(2))


@pytest.mark.parametrize("angle", [0.0, 360.0, -720.0])
def test_rotation_d_un_nombre_entier_de_tours_ne_change_rien(angle: float) -> None:
    turned = section(ShapeKind.RECTANGLE, rotation=angle, **RECTANGLE)
    low, high = box(turned)
    assert low == pytest.approx((-50.0, -25.0)) and high == pytest.approx((50.0, 25.0))


def test_rotation_du_secteur_tourne_ses_arcs() -> None:
    result = section(ShapeKind.SECTOR, radius=20.0, angle=90.0, anchor=ORIGIN, rotation=90.0)
    low, high = box(result)
    assert low == pytest.approx((-20.0, 0.0), abs=1e-5) and high == pytest.approx((0.0, 20.0))
    assert result.area() == pytest.approx(math.pi * 100.0)


def test_rotation_non_finie_refusee() -> None:
    with refused(NOT_FINITE):
        ShapeParams(rotation=math.nan)


# --- bornes des cotes (spécification § 10) -------------------------------------------------

SIZED = [
    (ShapeKind.RECTANGLE, "length"),
    (ShapeKind.RECTANGLE, "width"),
    (ShapeKind.ROUND, "diameter"),
    (ShapeKind.OBLONG, "width"),
    (ShapeKind.TRIANGLE, "length"),
    (ShapeKind.TRIANGLE, "width"),
    (ShapeKind.POLYGON, "diameter"),
    (ShapeKind.ARC, "chord"),
    (ShapeKind.ARC, "sagitta"),
    (ShapeKind.SECTOR, "radius"),
]


@pytest.mark.parametrize(("kind", "field"), SIZED)
def test_cote_sous_le_minimum_refusee_et_au_minimum_acceptee(kind: ShapeKind, field: str) -> None:
    with refused(SHAPE_TOO_SMALL):
        section(kind, **{field: MIN_SIZE_MM - 0.01})
    with refused(SHAPE_TOO_SMALL):
        section(kind, **{field: 0.0})
    with refused(SHAPE_TOO_SMALL):
        section(kind, **{field: -5.0})
    assert section(kind, **{field: MIN_SIZE_MM}).area() > 0


@pytest.mark.parametrize(("kind", "field"), SIZED)
def test_cote_au_dessus_du_maximum_refusee(kind: ShapeKind, field: str) -> None:
    with refused(SHAPE_TOO_LARGE):
        section(kind, **{field: MAX_SIZE_MM + 0.01})


def test_cote_au_maximum_acceptee() -> None:
    assert section(ShapeKind.ROUND, diameter=MAX_SIZE_MM).area() > 0
    assert section(ShapeKind.RECTANGLE, length=MAX_SIZE_MM, width=MAX_SIZE_MM).area() > 0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize(
    "field", ["length", "width", "corner_radius", "diameter", "chord", "radius", "angle"]
)
def test_cote_non_finie_refusee(field: str, bad: float) -> None:
    with refused(NOT_FINITE):
        fields: dict[str, Any] = {field: bad}
        ShapeParams(**fields)
