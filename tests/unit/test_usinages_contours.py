# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contours plans exacts des usinages : polygone arrondi, transformations, découpe par la face
(lot U-b)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core._extrusion import Arc, Point2, Segment
from freecad.menuiserie.core.machining._clip import clipped
from freecad.menuiserie.core.machining._contour import (
    Elements,
    area,
    mirror,
    rotation,
    rounded_polygon,
    section_of,
    transformed,
)
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    RADIUS_TOO_LARGE,
)
from tests.unit.aides_usinages import refused

SQUARE: list[Point2] = [(0.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0)]
EXTENTS = (100.0, 60.0)


def arcs(elements: Elements) -> list[Arc]:
    return [element for element in elements if isinstance(element, Arc)]


def segments(elements: Elements) -> list[Segment]:
    return [element for element in elements if isinstance(element, Segment)]


def circle(centre: Point2, radius: float) -> Elements:
    return (
        Arc(centre, radius, radius, 0.0, math.pi),
        Arc(centre, radius, radius, math.pi, 2 * math.pi),
    )


# --- polygone arrondi ----------------------------------------------------------------------


def test_polygone_a_angles_vifs_n_a_que_des_segments() -> None:
    elements = rounded_polygon(SQUARE, [0.0] * 4)
    assert len(segments(elements)) == 4 and not arcs(elements)
    assert area(elements) == pytest.approx(1600.0)


def test_angles_arrondis_aire_exacte() -> None:
    elements = rounded_polygon(SQUARE, [5.0] * 4)
    assert (len(segments(elements)), len(arcs(elements))) == (4, 4)
    assert area(elements) == pytest.approx(1600.0 - (4 - math.pi) * 25.0)
    assert section_of(elements).area() == pytest.approx(area(elements))


def test_un_seul_sommet_arrondi() -> None:
    elements = rounded_polygon(SQUARE, [0.0, 0.0, 10.0, 0.0])
    (arc,) = arcs(elements)
    assert arc.center == pytest.approx((30.0, 30.0))
    assert arc.last - arc.first == pytest.approx(math.pi / 2)  # sens direct


def test_polygone_donne_dans_le_sens_horaire_est_retourne() -> None:
    elements = rounded_polygon(SQUARE[::-1], [0.0] * 4)
    assert area(elements) == pytest.approx(1600.0)
    assert section_of(elements).area() == pytest.approx(1600.0)


def test_sommet_rentrant_arrondi_ajoute_de_la_matiere() -> None:
    corner = [(0.0, 0.0), (60.0, 0.0), (60.0, 20.0), (20.0, 20.0), (20.0, 60.0), (0.0, 60.0)]
    sharp = area(rounded_polygon(corner, [0.0] * 6))
    rounded = area(rounded_polygon(corner, [0.0, 0.0, 0.0, 5.0, 0.0, 0.0]))
    assert sharp == pytest.approx(2000.0)
    assert rounded - sharp == pytest.approx((4 - math.pi) / 4 * 25.0)
    (arc,) = arcs(rounded_polygon(corner, [0.0, 0.0, 0.0, 5.0, 0.0, 0.0]))
    assert arc.last < arc.first  # arc horaire : le contour tourne à droite


def test_sommet_aligne_ignore_le_rayon() -> None:
    line = [(0.0, 0.0), (20.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0)]
    elements = rounded_polygon(line, [0.0, 5.0, 0.0, 0.0, 0.0])
    assert not arcs(elements)


def test_rayon_egal_a_la_moitie_du_cote_donne_un_bout_rond() -> None:
    elements = rounded_polygon([(0.0, 0.0), (100.0, 0.0), (100.0, 20.0), (0.0, 20.0)], [10.0] * 4)
    assert len(arcs(elements)) == 4 and len(segments(elements)) == 2
    assert section_of(elements).area() == pytest.approx(100.0 * 20.0 - (4 - math.pi) * 100.0)


def test_rayon_trop_grand_pour_les_cotes_voisins() -> None:
    with refused(RADIUS_TOO_LARGE):
        rounded_polygon(SQUARE, [21.0] * 4)
    with refused(RADIUS_TOO_LARGE):
        rounded_polygon(SQUARE, [30.0, 0.0, 0.0, 30.0])


@pytest.mark.parametrize(
    "points",
    [
        [(0.0, 0.0), (10.0, 0.0)],
        [(0.0, 0.0), (10.0, 0.0), (20.0, 0.0)],  # alignés
        [(0.0, 0.0), (10.0, 0.0), (10.0, 0.0), (10.0, 10.0)],  # confondus
        [(0.0, 0.0), (100.0, 0.0), (0.0, 0.00001)],  # pointe : demi-tour
    ],
)
def test_polygone_impossible_refuse(points: list[Point2]) -> None:
    with refused(CONTOUR_INVALID):
        rounded_polygon(points, [5.0] * len(points))


def test_nombre_de_rayons_different_du_nombre_de_points_refuse() -> None:
    with refused(CONTOUR_INVALID):
        rounded_polygon(SQUARE, [0.0, 0.0])


def test_section_refuse_un_contour_qui_se_recoupe() -> None:
    bow_tie = [Segment((0.0, 0.0), (10.0, 10.0)), Segment((10.0, 10.0), (10.0, 0.0))]
    with refused(CONTOUR_INVALID):
        section_of(bow_tie)


# --- transformations -----------------------------------------------------------------------


def test_translation_deplace_segments_et_arcs() -> None:
    moved = transformed(rounded_polygon(SQUARE, [5.0] * 4), rotation(0.0), (10.0, 20.0))
    low, high = section_of(moved).bounds()
    assert low == pytest.approx((10.0, 20.0)) and high == pytest.approx((50.0, 60.0))


def test_rotation_de_90_degres_tourne_les_arcs() -> None:
    sector = (
        Segment((0.0, 0.0), (10.0, 0.0)),
        Arc((0.0, 0.0), 10.0, 10.0, 0.0, math.pi / 2),
        Segment((0.0, 10.0), (0.0, 0.0)),
    )
    low, high = section_of(transformed(sector, rotation(90.0))).bounds()
    assert low == pytest.approx((-10.0, 0.0), abs=1e-9)
    assert high == pytest.approx((0.0, 10.0), abs=1e-9)


@pytest.mark.parametrize("across", [(True, False), (False, True), (True, True)])
def test_symetrie_garde_le_sens_direct(across: tuple[bool, bool]) -> None:
    shape = (
        Segment((0.0, 0.0), (10.0, 0.0)),
        Arc((10.0, 5.0), 5.0, 5.0, -math.pi / 2, math.pi / 2),
        Segment((10.0, 10.0), (0.0, 10.0)),
        Segment((0.0, 10.0), (0.0, 0.0)),
    )
    flipped = transformed(shape, mirror(*across), (100.0, 100.0))
    assert section_of(flipped).area() == pytest.approx(area(shape))
    assert len(flipped) == len(shape)


def test_symetrie_en_u_place_l_arc_de_l_autre_cote() -> None:
    half = (Arc((0.0, 0.0), 5.0, 5.0, -math.pi / 2, math.pi / 2), Segment((0.0, 5.0), (0.0, -5.0)))
    low, high = section_of(transformed(half, mirror(True, False))).bounds()
    assert low == pytest.approx((-5.0, -5.0)) and high == pytest.approx((0.0, 5.0))


# --- découpe par le rectangle de la face ---------------------------------------------------


def test_contour_dans_la_face_est_rendu_tel_quel() -> None:
    inside = rounded_polygon(SQUARE, [0.0] * 4)
    assert clipped(inside, EXTENTS) is inside


def test_contour_tangent_aux_bords_n_est_pas_coupe() -> None:
    flush = rounded_polygon([(0.0, 0.0), (100.0, 0.0), (100.0, 60.0), (0.0, 60.0)], [0.0] * 4)
    assert clipped(flush, EXTENTS) is flush


def test_rectangle_qui_deborde_a_droite() -> None:
    shifted = transformed(rounded_polygon(SQUARE, [0.0] * 4), rotation(0.0), (80.0, 10.0))
    kept = clipped(shifted, EXTENTS)
    assert kept is not None
    low, high = section_of(kept).bounds()
    assert low == pytest.approx((80.0, 10.0)) and high == pytest.approx((100.0, 50.0))
    assert area(kept) == pytest.approx(20.0 * 40.0)


def test_rectangle_qui_deborde_sur_un_coin() -> None:
    shifted = transformed(rounded_polygon(SQUARE, [0.0] * 4), rotation(0.0), (-10.0, -15.0))
    kept = clipped(shifted, EXTENTS)
    assert kept is not None
    assert area(kept) == pytest.approx(30.0 * 25.0)
    low, high = section_of(kept).bounds()
    assert low == pytest.approx((0.0, 0.0)) and high == pytest.approx((30.0, 25.0))


def test_demi_disque_sur_un_bord_garde_un_arc_exact() -> None:
    kept = clipped(transformed(circle((0.0, 0.0), 20.0), rotation(0.0), (0.0, 30.0)), EXTENTS)
    assert kept is not None
    assert len(segments(kept)) == 1  # le diamètre sur le bord
    assert sum(abs(arc.last - arc.first) for arc in arcs(kept)) == pytest.approx(math.pi)
    assert {(arc.center, arc.rx) for arc in arcs(kept)} == {((0.0, 30.0), 20.0)}  # même cercle
    assert area(kept) == pytest.approx(math.pi * 400.0 / 2)
    low, high = section_of(kept).bounds()
    assert low == pytest.approx((0.0, 10.0)) and high == pytest.approx((20.0, 50.0))


def test_segment_de_disque_coupe_a_la_fleche_voulue() -> None:
    radius, height = 20.0, 8.0  # le cercle déborde de 8 mm par la gauche
    kept = clipped(transformed(circle((12.0, 30.0), radius), rotation(0.0)), EXTENTS)
    assert kept is not None
    expected = radius**2 * math.acos((radius - height) / radius) - (radius - height) * math.sqrt(
        2 * radius * height - height**2
    )
    assert area(kept) == pytest.approx(math.pi * radius**2 - expected)


def test_cercle_qui_deborde_de_deux_cotes() -> None:
    kept = clipped(circle((0.0, 0.0), 20.0), EXTENTS)
    assert kept is not None
    assert area(kept) == pytest.approx(math.pi * 400.0 / 4)
    assert sum(abs(arc.last - arc.first) for arc in arcs(kept)) == pytest.approx(math.pi / 2)


def test_contour_hors_de_la_face_ne_laisse_rien() -> None:
    far = transformed(rounded_polygon(SQUARE, [0.0] * 4), rotation(0.0), (200.0, 0.0))
    assert clipped(far, EXTENTS) is None


def test_contour_qui_ne_touche_la_face_que_par_un_bord_ne_laisse_rien() -> None:
    beside = transformed(rounded_polygon(SQUARE, [0.0] * 4), rotation(0.0), (-40.0, 10.0))
    assert clipped(beside, EXTENTS) is None


def test_forme_coupee_en_deux_morceaux_refusee() -> None:
    comb = rounded_polygon(
        [
            (0.0, 0.0),
            (10.0, 0.0),
            (10.0, 40.0),
            (30.0, 40.0),
            (30.0, 0.0),
            (40.0, 0.0),
            (40.0, 50.0),
            (0.0, 50.0),
        ],
        [0.0] * 8,
    )
    # Peigne à deux dents vers le bas, dont le dos (v >= 40) sort de la face de 30 mm de large.
    with refused(CONTOUR_INVALID):
        clipped(transformed(comb, rotation(0.0), (0.0, 15.0)), (40.0, 45.0))


def test_forme_concave_dont_une_dent_est_coupee_reste_d_un_morceau() -> None:
    comb = rounded_polygon(
        [
            (0.0, 0.0),
            (10.0, 0.0),
            (10.0, 40.0),
            (30.0, 40.0),
            (30.0, 0.0),
            (40.0, 0.0),
            (40.0, 50.0),
            (0.0, 50.0),
        ],
        [0.0] * 8,
    )
    kept = clipped(comb, (40.0, 45.0))  # le dos est raboté, les dents restent reliées
    assert kept is not None
    assert area(kept) == pytest.approx(area(comb) - 40.0 * 5.0)


def test_arc_horaire_du_coin_arrondi_est_coupe_a_l_intersection_exacte() -> None:
    radius = 20.0
    hollow = (  # matière enlevée d'un coin arrondi : l'arc tourne dans le sens horaire
        Segment((0.0, 0.0), (radius, 0.0)),
        Arc((radius, radius), radius, radius, -math.pi / 2, -math.pi),
        Segment((0.0, radius), (0.0, 0.0)),
    )
    kept = clipped(transformed(hollow, rotation(0.0), (0.0, -radius / 2)), EXTENTS)
    assert kept is not None
    expected = radius**2 * (0.5 - math.sqrt(3) / 8 - math.pi / 12)
    assert area(kept) == pytest.approx(expected)
    assert [arc.last < arc.first for arc in arcs(kept)] == [True]  # reste horaire
