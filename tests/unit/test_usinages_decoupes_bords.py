# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpes de bord, rainures arrêtées et coins (suite de test_usinages_decoupes).
(spécification § 4.2, 5, 6, 10 ; lot U-b)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Arc, Extrusion
from freecad.menuiserie.core.machining import (
    MAX_OFFSET_MM,
    OVERRUN_MM,
    Anchor,
    Anchored,
    Cutout,
    CutoutFamily,
    GrooveParams,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    Spacing,
    cutout_solids,
)
from freecad.menuiserie.core.machining._errors import (
    DEPTH_TOO_LARGE,
    DISTANCE_NEGATIVE,
    GROOVE_LENGTH,
    OFFSET_TOO_LARGE,
    OUTSIDE_PART,
    RADIUS_TOO_LARGE,
    SERIES_STEP,
    SERIES_UNSUPPORTED,
    SHAPE_TOO_SMALL,
)
from tests.unit.aides_usinages import PLATE, box_of, extrusions, refused

LENGTH, WIDTH, THICKNESS = 600.0, 400.0, 18.0
WHOLE = ((0.0, 0.0, 0.0), (LENGTH, WIDTH, THICKNESS))  # la boîte de la pièce


def cut(size: PartSize = PLATE, **fields: Any) -> list[Extrusion]:
    """Découpes de ``Cutout(**fields)`` dans le plateau."""
    return extrusions(cutout_solids(size, Cutout(**fields)))


def volume(solids: list[Extrusion]) -> float:
    return sum(solid.volume() for solid in solids)


def only(solids: list[Extrusion]) -> Extrusion:
    assert len(solids) == 1
    return solids[0]


def line(count: int, step: float, along: SeriesDirection = SeriesDirection.U) -> Series:
    return Series(SeriesKind.LINE, along, Spacing(count, step), Spacing(count, step))


def within_part(solid: Extrusion) -> bool:
    low, high = box_of(solid)
    return all(WHOLE[0][i] <= low[i] and high[i] <= WHOLE[1][i] for i in range(3))


# --- découpe de bord -----------------------------------------------------------------------


def edge_cut(**fields: Any) -> list[Extrusion]:
    return cut(family=CutoutFamily.EDGE_CUT, **fields)


def test_decoupe_de_bord_demi_rond_borne_a_la_boite() -> None:
    solid = only(
        edge_cut(
            shape=ShapeKind.ROUND,
            params=ShapeParams(diameter=100.0),
            u=Anchored(Anchor.START, 0.0),
        )
    )
    assert box_of(solid) == ((0.0, 150.0, 0.0), (50.0, 250.0, THICKNESS))
    assert solid.volume() == pytest.approx(math.pi * 2500.0 / 2 * THICKNESS)


def test_decoupe_de_bord_segment_de_disque_sur_le_bord() -> None:
    solid = only(
        edge_cut(
            shape=ShapeKind.ARC,
            params=ShapeParams(chord=200.0, sagitta=60.0, anchor=ShapeAnchor.V_START),
            v=Anchored(Anchor.START, 0.0),
        )
    )
    radius = (100.0**2 + 60.0**2) / 120.0
    angle = 2 * math.atan2(100.0, radius - 60.0)
    assert solid.section.area() == pytest.approx(radius**2 / 2 * (angle - math.sin(angle)))
    assert box_of(solid)[0][1] == 0.0 and box_of(solid)[1][1] == 60.0


def test_decoupe_de_bord_pignon_triangulaire() -> None:
    solid = only(
        edge_cut(
            shape=ShapeKind.TRIANGLE,
            params=ShapeParams(length=200.0, width=100.0, anchor=ShapeAnchor.V_START),
            v=Anchored(Anchor.START, 0.0),
        )
    )
    assert box_of(solid) == ((200.0, 0.0, 0.0), (400.0, 100.0, THICKNESS))
    assert solid.section.area() == pytest.approx(10000.0)


def test_decoupe_de_bord_a_un_coin_est_coupee_sur_deux_bords() -> None:
    solid = only(
        edge_cut(
            shape=ShapeKind.ROUND,
            params=ShapeParams(diameter=100.0),
            u=Anchored(Anchor.START, 0.0),
            v=Anchored(Anchor.START, 0.0),
        )
    )
    assert solid.section.area() == pytest.approx(math.pi * 2500.0 / 4)
    assert within_part(solid)


def test_decoupe_de_bord_entierement_dans_la_face_reste_telle_quelle() -> None:
    solid = only(edge_cut(shape=ShapeKind.ROUND, params=ShapeParams(diameter=100.0)))
    assert solid.section.area() == pytest.approx(math.pi * 2500.0)
    assert box_of(solid)[0][2] == 0.0 and box_of(solid)[1][2] == THICKNESS  # sans dépassement


def test_decoupe_de_bord_entierement_hors_de_la_face_refusee() -> None:
    with refused(OUTSIDE_PART):
        edge_cut(u=Anchored(Anchor.START, -200.0))


def test_decoupe_de_bord_borgne() -> None:
    solid = only(edge_cut(depth=5.0, u=Anchored(Anchor.START, 0.0)))
    assert box_of(solid)[0][2] == pytest.approx(13.0)
    assert box_of(solid)[1][2] == THICKNESS


def test_decoupe_de_bord_en_serie() -> None:
    solids = edge_cut(
        shape=ShapeKind.ROUND,
        params=ShapeParams(diameter=60.0),
        v=Anchored(Anchor.START, 0.0),
        u=Anchored(Anchor.START, 100.0),
        series=line(3, 100.0),
    )
    assert len(solids) == 3
    assert all(within_part(solid) for solid in solids)
    assert all(solid.section.area() == pytest.approx(math.pi * 900.0 / 2) for solid in solids)


def test_decoupe_de_bord_serie_dont_un_element_est_hors_de_la_face() -> None:
    solids = edge_cut(
        shape=ShapeKind.ROUND,
        params=ShapeParams(diameter=60.0),
        v=Anchored(Anchor.START, 0.0),
        u=Anchored(Anchor.START, 500.0),
        series=line(3, 100.0),
    )  # centres à 500, 600 (au coin) et 700 (hors de la face)
    assert [round(solid.section.area()) for solid in solids] == [
        round(math.pi * 900.0 / 2),
        round(math.pi * 900.0 / 4),
    ]


# --- rainure arrêtée -----------------------------------------------------------------------


def groove(**fields: Any) -> list[Extrusion]:
    depth = fields.pop("depth", 8.0)
    return cut(family=CutoutFamily.GROOVE, depth=depth, groove=GrooveParams(**fields))


def test_rainure_filante_par_defaut_ouverte_aux_deux_bouts() -> None:
    solid = only(groove())
    assert box_of(solid) == (
        (-OVERRUN_MM, 196.0, 10.0),
        (LENGTH + OVERRUN_MM, 204.0, THICKNESS + OVERRUN_MM),
    )
    assert solid.length == pytest.approx(8.0 + OVERRUN_MM)


def test_rainure_arretee_a_20_mm_des_bouts_droits() -> None:
    solid = only(groove(start_distance=20.0, end_distance=20.0))
    assert box_of(solid)[0][0] == 20.0 and box_of(solid)[1][0] == 580.0
    assert solid.section.area() == pytest.approx(560.0 * 8.0)
    assert not [e for e in solid.section.elements if isinstance(e, Arc)]


def test_rainure_arretee_bouts_ronds() -> None:
    solid = only(groove(start_distance=20.0, end_distance=20.0, round_ends=True))
    assert box_of(solid)[0][0] == 20.0 and box_of(solid)[1][0] == 580.0  # distance au bout du rond
    assert solid.section.area() == pytest.approx(552.0 * 8.0 + math.pi * 16.0)
    assert len([e for e in solid.section.elements if isinstance(e, Arc)]) == 4


def test_rainure_un_bout_arrete_l_autre_ouvert() -> None:
    solid = only(groove(start_distance=30.0, round_ends=True))
    assert box_of(solid)[0][0] == 30.0 and box_of(solid)[1][0] == LENGTH + OVERRUN_MM
    assert len([e for e in solid.section.elements if isinstance(e, Arc)]) == 2  # un bout rond


def test_rainure_filante_aux_bouts_ronds_reste_droite() -> None:
    assert not [e for e in only(groove(round_ends=True)).section.elements if isinstance(e, Arc)]


def test_rainure_le_long_de_v() -> None:
    solid = only(groove(along=SeriesDirection.V, start_distance=30.0, end_distance=0.0))
    assert box_of(solid)[0][:2] == (296.0, 30.0) and box_of(solid)[1][:2] == (
        304.0,
        WIDTH + OVERRUN_MM,
    )


def test_rainure_decalee_dans_la_largeur() -> None:
    solid = only(cut(family=CutoutFamily.GROOVE, depth=8.0, v=Anchored(Anchor.START, 50.0)))
    assert box_of(solid)[0][1] == 46.0 and box_of(solid)[1][1] == 54.0
    solid = only(
        cut(
            family=CutoutFamily.GROOVE,
            depth=8.0,
            u=Anchored(Anchor.END, 30.0),
            groove=GrooveParams(along=SeriesDirection.V),
        )
    )
    assert box_of(solid)[0][0] == 566.0 and box_of(solid)[1][0] == 574.0


def test_rainure_debouchante_si_profondeur_nulle() -> None:
    solid = only(groove(depth=0.0))
    assert solid.length == pytest.approx(THICKNESS + 2 * OVERRUN_MM)


def test_rainure_en_serie_de_rainures_paralleles() -> None:
    solids = cut(
        family=CutoutFamily.GROOVE,
        depth=8.0,
        v=Anchored(Anchor.START, 40.0),
        series=line(3, 30.0, SeriesDirection.V),
    )
    assert [box_of(solid)[0][1] for solid in solids] == [36.0, 66.0, 96.0]


def test_rainure_entraxe_au_moins_largeur_plus_2() -> None:
    with refused(SERIES_STEP):
        cut(family=CutoutFamily.GROOVE, depth=8.0, series=line(2, 9.0, SeriesDirection.V))
    assert (
        len(cut(family=CutoutFamily.GROOVE, depth=8.0, series=line(2, 10.0, SeriesDirection.V)))
        == 2
    )


def test_rainure_serie_le_long_de_la_rainure_refusee() -> None:
    with refused(SERIES_UNSUPPORTED):
        cut(family=CutoutFamily.GROOVE, depth=8.0, series=line(2, 100.0, SeriesDirection.U))


def test_rainure_distances_sans_longueur_ou_invalides() -> None:
    with refused(GROOVE_LENGTH):
        groove(start_distance=300.0, end_distance=300.0)
    with refused(GROOVE_LENGTH):
        groove(start_distance=700.0)
    assert box_of(only(groove(start_distance=300.0, end_distance=299.0)))[0][0] == 300.0
    with refused(DISTANCE_NEGATIVE):
        groove(start_distance=-1.0)
    with refused(OFFSET_TOO_LARGE):
        groove(end_distance=MAX_OFFSET_MM + 1.0)


def test_rainure_largeur_minimale_et_profondeur_maximale() -> None:
    with refused(SHAPE_TOO_SMALL):
        groove(width=0.9)
    assert groove(width=1.0)
    with refused(DEPTH_TOO_LARGE):
        groove(depth=18.01)


def test_rainure_hors_de_la_face_refusee() -> None:
    with refused(OUTSIDE_PART):
        cut(family=CutoutFamily.GROOVE, depth=8.0, v=Anchored(Anchor.START, -10.0))


def test_rainure_bouts_ronds_trop_courte_pour_les_deux_demi_cercles() -> None:
    with refused(RADIUS_TOO_LARGE):
        groove(start_distance=297.0, end_distance=297.0, width=8.0, round_ends=True)
