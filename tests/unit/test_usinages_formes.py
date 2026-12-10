# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formes prêtes à l'emploi : contours exacts, ancrage, rotation, bornes (spécification § 4.3,
10 ; lot U-b)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Arc, Section, Segment
from freecad.menuiserie.core.machining import (
    MAX_ANGLE_DEG,
    MIN_ANGLE_DEG,
    SHAPES,
    ArcMode,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    shape,
    shape_section,
)
from freecad.menuiserie.core.machining._errors import (
    ANGLE_RANGE,
    OBLONG_PROPORTION,
    OFFSET_TOO_LARGE,
    RADIUS_TOO_LARGE,
    RADIUS_TOO_SMALL,
    SHAPE_TOO_SMALL,
    SIDES_RANGE,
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


# --- registre ------------------------------------------------------------------------------


def test_une_strategie_par_forme() -> None:
    assert set(SHAPES) == set(ShapeKind)
    assert all(shape(kind).kind is kind for kind in ShapeKind)


def test_le_registre_est_fige() -> None:
    with pytest.raises(TypeError):
        SHAPES[ShapeKind.ROUND] = shape(ShapeKind.RECTANGLE)  # type: ignore[index]


def test_valeurs_persistees_des_formes() -> None:
    assert [kind.value for kind in ShapeKind] == [
        "rectangle",
        "round",
        "oblong",
        "triangle",
        "polygon",
        "arc",
        "sector",
        "points",
    ]
    assert [anchor.value for anchor in ShapeAnchor][:2] == ["center", "origin"]
    assert {mode.value for mode in ArcMode} == {"chord", "radius"}


@pytest.mark.parametrize("kind", [kind for kind in ShapeKind if kind is not ShapeKind.POINTS])
def test_chaque_forme_par_defaut_est_un_contour_direct_valide(kind: ShapeKind) -> None:
    result = section(kind)
    assert result.area() > 0
    low, high = box(result)
    assert (low[0] + high[0], low[1] + high[1]) == pytest.approx((0.0, 0.0))  # ancrée au centre


# --- rectangle, oblong, rond ---------------------------------------------------------------


def test_rectangle_vif() -> None:
    result = section(ShapeKind.RECTANGLE, length=100.0, width=50.0)
    assert (len(segments(result)), len(arcs(result))) == (4, 0)
    assert result.area() == pytest.approx(5000.0)
    assert box(result) == ((-50.0, -25.0), (50.0, 25.0))


def test_rectangle_a_angles_arrondis() -> None:
    result = section(ShapeKind.RECTANGLE, length=100.0, width=50.0, corner_radius=10.0)
    assert (len(segments(result)), len(arcs(result))) == (4, 4)
    assert result.area() == pytest.approx(5000.0 - (4 - math.pi) * 100.0)
    assert {(arc.rx, arc.ry) for arc in arcs(result)} == {(10.0, 10.0)}


def test_rectangle_rayon_maximal_est_la_moitie_du_petit_cote() -> None:
    result = section(ShapeKind.RECTANGLE, length=100.0, width=50.0, corner_radius=25.0)
    assert len(segments(result)) == 2 and len(arcs(result)) == 4


def test_rectangle_rayon_trop_grand() -> None:
    with refused(RADIUS_TOO_LARGE):
        section(ShapeKind.RECTANGLE, length=100.0, width=50.0, corner_radius=25.1)


@pytest.mark.parametrize("radius", [0.05, 0.0999, -1.0])
def test_rayon_d_angle_non_nul_sous_le_minimum(radius: float) -> None:
    with refused(RADIUS_TOO_SMALL):
        section(ShapeKind.RECTANGLE, corner_radius=radius)


def test_rayon_d_angle_au_minimum() -> None:
    assert section(ShapeKind.RECTANGLE, corner_radius=0.1).area() > 0


def test_rond_est_fait_de_deux_demi_cercles_exacts() -> None:
    result = section(ShapeKind.ROUND, diameter=60.0)
    assert len(arcs(result)) == 2 and not segments(result)
    assert result.area() == pytest.approx(math.pi * 900.0)
    assert box(result) == ((-30.0, -30.0), (30.0, 30.0))


def test_oblong_bouts_en_demi_cercle() -> None:
    result = section(ShapeKind.OBLONG, length=100.0, width=30.0)
    assert (len(segments(result)), len(arcs(result))) == (2, 4)
    assert result.area() == pytest.approx(70.0 * 30.0 + math.pi * 225.0)
    assert box(result) == ((-50.0, -15.0), (50.0, 15.0))


def test_oblong_aussi_long_que_large_est_un_rond() -> None:
    assert section(ShapeKind.OBLONG, length=40.0, width=40.0).area() == pytest.approx(
        math.pi * 400.0
    )


def test_oblong_plus_large_que_long_refuse() -> None:
    with refused(OBLONG_PROPORTION):
        section(ShapeKind.OBLONG, length=30.0, width=30.1)


# --- triangle ------------------------------------------------------------------------------


def apexes(section_: Section) -> set[tuple[float, float]]:
    return {
        (round(point[0], 6) + 0.0, round(point[1], 6) + 0.0)
        for s in segments(section_)
        for point in (s.start, s.end)
    }


def test_triangle_isocele_par_defaut() -> None:
    result = shape_section(ShapeKind.TRIANGLE, ShapeParams(length=80.0, width=60.0, anchor=ORIGIN))
    assert apexes(result) == {(0.0, 0.0), (80.0, 0.0), (40.0, 60.0)}
    assert result.area() == pytest.approx(2400.0)


def test_triangle_sommet_decale() -> None:
    result = shape_section(
        ShapeKind.TRIANGLE, ShapeParams(length=80.0, width=60.0, apex_offset=25.0, anchor=ORIGIN)
    )
    assert (65.0, 60.0) in apexes(result)
    assert result.area() == pytest.approx(2400.0)  # l'aire ne dépend pas du décalage


def test_triangle_rectangle_sommet_au_bout() -> None:
    start = shape_section(
        ShapeKind.TRIANGLE, ShapeParams(length=80.0, width=60.0, right_angle=True, anchor=ORIGIN)
    )
    end = shape_section(
        ShapeKind.TRIANGLE,
        ShapeParams(length=80.0, width=60.0, right_angle=True, apex_offset=1.0, anchor=ORIGIN),
    )
    assert (0.0, 60.0) in apexes(start)  # angle droit au début de la base
    assert (80.0, 60.0) in apexes(end)  # du côté du décalage
    assert start.area() == pytest.approx(2400.0)


def test_triangle_decalage_enorme_refuse() -> None:
    with refused(OFFSET_TOO_LARGE):
        section(ShapeKind.TRIANGLE, apex_offset=10_001.0)


# --- polygone régulier ---------------------------------------------------------------------


@pytest.mark.parametrize("sides", range(3, 13))
def test_polygone_regulier_inscrit_dans_le_cercle(sides: int) -> None:
    result = shape_section(
        ShapeKind.POLYGON, ShapeParams(sides=sides, diameter=80.0, anchor=ORIGIN)
    )
    assert len(segments(result)) == sides
    assert result.area() == pytest.approx(sides / 2 * 1600.0 * math.sin(2 * math.pi / sides))
    radii = {round(math.hypot(*s.start), 6) for s in segments(result)}
    assert radii == {40.0}  # sommets sur le cercle circonscrit


@pytest.mark.parametrize("sides", [3, 4, 6, 12])
def test_polygone_regulier_cote_sur_plats(sides: int) -> None:
    result = shape_section(
        ShapeKind.POLYGON,
        ShapeParams(sides=sides, diameter=80.0, across_flats=True, anchor=ORIGIN),
    )
    assert result.area() == pytest.approx(sides * 1600.0 * math.tan(math.pi / sides))
    # Un côté à plat en bas, à 40 mm (la demi-cote sur plats) sous le centre.
    assert min(point[1] for s in segments(result) for point in (s.start, s.end)) == pytest.approx(
        -40.0
    )


def test_hexagone_cote_sur_plats_de_clef_13() -> None:
    result = section(ShapeKind.POLYGON, sides=6, diameter=13.0, across_flats=True)
    low, high = box(result)
    assert high[1] - low[1] == pytest.approx(13.0)  # plats en haut et en bas
    assert high[0] - low[0] == pytest.approx(13.0 / math.cos(math.pi / 6))


@pytest.mark.parametrize("sides", [2, 13, 0, -3, 6.0, True])
def test_polygone_nombre_de_cotes_hors_bornes(sides: Any) -> None:
    with refused(SIDES_RANGE):
        section(ShapeKind.POLYGON, sides=sides)


# --- arc (segment de disque) ---------------------------------------------------------------


def disc_segment_area(chord: float, sagitta: float) -> float:
    radius = (chord**2 / 4 + sagitta**2) / (2 * sagitta)
    angle = 2 * math.atan2(chord / 2, radius - sagitta)
    return radius**2 / 2 * (angle - math.sin(angle))


@pytest.mark.parametrize(("chord", "sagitta"), [(100.0, 25.0), (100.0, 50.0), (100.0, 80.0)])
def test_arc_par_corde_et_fleche(chord: float, sagitta: float) -> None:
    result = section(ShapeKind.ARC, chord=chord, sagitta=sagitta)
    assert result.area() == pytest.approx(disc_segment_area(chord, sagitta))
    low, high = box(result)
    assert high[1] - low[1] == pytest.approx(sagitta)  # la flèche est la hauteur
    assert (len(segments(result)), len(arcs(result))) == (1, 1)


def test_arc_par_rayon_et_angle_equivaut_a_la_corde_et_la_fleche() -> None:
    by_radius = section(ShapeKind.ARC, arc_mode=ArcMode.RADIUS, radius=50.0, angle=90.0)
    chord = 2 * 50.0 * math.sin(math.radians(45.0))
    sagitta = 50.0 * (1 - math.cos(math.radians(45.0)))
    by_chord = section(ShapeKind.ARC, chord=chord, sagitta=sagitta)
    assert by_radius.area() == pytest.approx(by_chord.area())
    assert sum(box(by_radius), ()) == pytest.approx(sum(box(by_chord), ()))
    assert arcs(by_radius)[0].rx == pytest.approx(50.0)


def test_demi_disque_par_rayon_et_angle_de_180() -> None:
    result = section(ShapeKind.ARC, arc_mode=ArcMode.RADIUS, radius=40.0, angle=180.0)
    assert result.area() == pytest.approx(math.pi * 1600.0 / 2)


def test_arc_cotes_ignorees_selon_le_mode() -> None:
    chord = section(ShapeKind.ARC, chord=100.0, sagitta=25.0, radius=1e9, angle=0.0)
    assert chord.area() == pytest.approx(disc_segment_area(100.0, 25.0))
    radius = section(ShapeKind.ARC, arc_mode=ArcMode.RADIUS, radius=50.0, angle=90.0, chord=0.0)
    assert radius.area() > 0


@pytest.mark.parametrize("angle", [0.0, MIN_ANGLE_DEG - 0.01, MAX_ANGLE_DEG + 0.01, 360.0, -90.0])
def test_arc_angle_hors_bornes(angle: float) -> None:
    with refused(ANGLE_RANGE):
        section(ShapeKind.ARC, arc_mode=ArcMode.RADIUS, angle=angle)


def test_arc_trop_plat_ou_corde_trop_courte() -> None:
    with refused(SHAPE_TOO_SMALL):
        section(ShapeKind.ARC, chord=100.0, sagitta=0.5)
    with refused(SHAPE_TOO_SMALL):  # corde de 2 R sin(0,5°) < 1 mm
        section(ShapeKind.ARC, arc_mode=ArcMode.RADIUS, radius=50.0, angle=MIN_ANGLE_DEG)


# --- secteur et demi-rond ------------------------------------------------------------------


def test_secteur_aire_et_sommet_a_l_origine() -> None:
    result = shape_section(ShapeKind.SECTOR, ShapeParams(radius=50.0, angle=60.0, anchor=ORIGIN))
    assert result.area() == pytest.approx(math.pi * 2500.0 / 6)
    assert (len(segments(result)), len(arcs(result))) == (2, 1)
    assert apexes(result) >= {(0.0, 0.0), (50.0, 0.0)}


def test_demi_rond_a_plat_le_long_de_u() -> None:
    result = shape_section(ShapeKind.SECTOR, ShapeParams(radius=50.0, angle=180.0, anchor=ORIGIN))
    assert box(result) == ((-50.0, 0.0), (50.0, 50.0))
    assert result.area() == pytest.approx(math.pi * 1250.0)


def test_secteur_concave_de_270_degres() -> None:
    result = section(ShapeKind.SECTOR, radius=50.0, angle=270.0)
    assert result.area() == pytest.approx(math.pi * 2500.0 * 0.75)


@pytest.mark.parametrize("angle", [0.0, 0.99, 359.01, 360.0])
def test_secteur_angle_hors_bornes(angle: float) -> None:
    with refused(ANGLE_RANGE):
        section(ShapeKind.SECTOR, angle=angle)
