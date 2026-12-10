# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpes d'une pièce : lumière, encoche, découpe de bord, rainure arrêtée, coin
(spécification § 4.2, 5, 6, 10 ; lot U-b)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Arc, Extrusion
from freecad.menuiserie.core.geometry import Axis, Vec3
from freecad.menuiserie.core.machining import (
    OVERRUN_MM,
    Anchor,
    Anchored,
    Cutout,
    CutoutFamily,
    Face,
    NotchParams,
    NotchSide,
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
    DEPTH_NEGATIVE,
    DEPTH_TOO_LARGE,
    NOT_FINITE,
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


# --- lumière -------------------------------------------------------------------------------


def test_defauts_lumiere_rectangulaire_100_x_50_debouchante_au_centre() -> None:
    solid = only(cut())
    assert isinstance(solid, Extrusion)
    assert solid.direction == Vec3(0.0, 0.0, -1.0)  # vers la matière depuis la face Z+
    assert (solid.u_axis, solid.v_axis) == (Vec3(1.0, 0.0, 0.0), Vec3(0.0, 1.0, 0.0))
    assert box_of(solid) == ((250.0, 175.0, -OVERRUN_MM), (350.0, 225.0, THICKNESS + OVERRUN_MM))
    assert solid.volume() == pytest.approx(100.0 * 50.0 * (THICKNESS + 2 * OVERRUN_MM))


def test_lumiere_borgne_depasse_de_la_face_d_entree_seulement() -> None:
    solid = only(cut(depth=6.0))
    assert box_of(solid)[0][2] == pytest.approx(12.0)
    assert box_of(solid)[1][2] == pytest.approx(THICKNESS + OVERRUN_MM)
    assert solid.length == pytest.approx(6.0 + OVERRUN_MM)


def test_lumiere_de_la_profondeur_de_l_epaisseur_est_debouchante() -> None:
    solid = only(cut(depth=THICKNESS))
    assert solid.length == pytest.approx(THICKNESS + 2 * OVERRUN_MM)


def test_lumiere_plus_profonde_que_l_epaisseur_refusee() -> None:
    with refused(DEPTH_TOO_LARGE):
        cut(depth=18.5)


def test_profondeur_negative_ou_non_finie_refusee() -> None:
    with refused(DEPTH_NEGATIVE):
        Cutout(depth=-1.0)
    with refused(NOT_FINITE):
        Cutout(depth=math.nan)


def test_lumiere_ronde_traversante_passe_cable() -> None:
    solid = only(cut(shape=ShapeKind.ROUND, params=ShapeParams(diameter=60.0)))
    assert solid.volume() == pytest.approx(math.pi * 900.0 * (THICKNESS + 2 * OVERRUN_MM))
    assert len([e for e in solid.section.elements if isinstance(e, Arc)]) == 2


def test_lumiere_oblongue_aux_angles_arrondis_poignee() -> None:
    params = ShapeParams(length=120.0, width=30.0)
    solid = only(cut(shape=ShapeKind.OBLONG, params=params, v=Anchored(Anchor.START, 80.0)))
    assert box_of(solid)[0][:2] == (240.0, 65.0) and box_of(solid)[1][:2] == (360.0, 95.0)


def test_lumiere_tournee_et_ancree_par_un_coin() -> None:
    params = ShapeParams(
        length=100.0, width=40.0, anchor=ShapeAnchor.CORNER_START_START, rotation=90.0
    )
    solid = only(cut(params=params, u=Anchored(Anchor.START, 50.0), v=Anchored(Anchor.START, 50.0)))
    low, high = box_of(solid)
    assert low[:2] == pytest.approx((10.0, 50.0)) and high[:2] == pytest.approx((50.0, 150.0))


def test_lumiere_en_partie_hors_de_la_face_n_est_pas_bornee() -> None:
    solid = only(cut(u=Anchored(Anchor.START, 0.0)))
    assert box_of(solid)[0][0] == -50.0  # le contour dépasse : c'est une lumière, pas bornée
    assert not within_part(solid)


@pytest.mark.parametrize("offset", [-50.0, -80.0, 650.0, 700.0])
def test_lumiere_entierement_hors_de_la_face_refusee(offset: float) -> None:
    with refused(OUTSIDE_PART):
        cut(u=Anchored(Anchor.START, offset))


def test_lumiere_sur_chaque_face_va_dans_la_matiere() -> None:
    expected = {
        Face.X_POS: (Axis.X_NEG, LENGTH),
        Face.X_NEG: (Axis.X_POS, LENGTH),
        Face.Y_POS: (Axis.Y_NEG, WIDTH),
        Face.Y_NEG: (Axis.Y_POS, WIDTH),
        Face.Z_POS: (Axis.Z_NEG, THICKNESS),
        Face.Z_NEG: (Axis.Z_POS, THICKNESS),
    }
    for face, (inward, through) in expected.items():
        solid = only(cut(face=face, shape=ShapeKind.ROUND, params=ShapeParams(diameter=10.0)))
        assert solid.direction == inward.unit()
        assert solid.length == pytest.approx(through + 2 * OVERRUN_MM)
        low, high = box_of(solid)
        assert low[inward.index] == pytest.approx(-OVERRUN_MM)
        assert high[inward.index] == pytest.approx(through + OVERRUN_MM)


def test_lumiere_sur_une_face_de_bout_u_est_y_et_v_est_z() -> None:
    solid = only(cut(face=Face.X_POS, shape=ShapeKind.ROUND, params=ShapeParams(diameter=10.0)))
    assert box_of(solid)[0][1:] == (195.0, 4.0) and box_of(solid)[1][1:] == (205.0, 14.0)


# --- séries (lumières) ---------------------------------------------------------------------


def test_serie_en_ligne_de_lumieres() -> None:
    params = ShapeParams(diameter=20.0)
    solids = cut(
        shape=ShapeKind.ROUND, params=params, u=Anchored(Anchor.START, 50.0), series=line(4, 60.0)
    )
    assert [box_of(solid)[0][0] + 10.0 for solid in solids] == [50.0, 110.0, 170.0, 230.0]
    assert all(solid.section is solids[0].section for solid in solids)  # un seul contour calculé


def test_serie_en_grille_de_lumieres_aeration() -> None:
    series = Series(SeriesKind.GRID, u=Spacing(3, 110.0), v=Spacing(2, 60.0))
    solids = cut(u=Anchored(Anchor.START, 100.0), v=Anchored(Anchor.START, 100.0), series=series)
    assert len(solids) == 6
    # L'entraxe se mesure sur l'encombrement : 100 de long sur u, 50 de large sur v.
    assert {box_of(solid)[0][0] for solid in solids} == {50.0, 160.0, 270.0}


def test_serie_entraxe_sur_l_encombrement_de_chaque_axe() -> None:
    close = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 101.0))
    with refused(SERIES_STEP):
        cut(series=close)  # 100 de long + 2 mm de matière = 102
    assert len(cut(series=Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 102.0)))) == 2
    across = line(2, 51.0, SeriesDirection.V)
    with refused(SERIES_STEP):
        cut(series=across)  # 50 de large + 2 mm
    assert len(cut(series=line(2, 52.0, SeriesDirection.V))) == 2


def test_serie_tourner_la_lumiere_change_son_encombrement() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 60.0))
    with refused(SERIES_STEP):
        cut(params=ShapeParams(rotation=0.0), series=series)
    assert len(cut(params=ShapeParams(rotation=90.0), series=series)) == 2  # 50 de large


def test_serie_de_mille_lumieres() -> None:
    series = Series(SeriesKind.GRID, u=Spacing(40, 14.0), v=Spacing(25, 14.0))
    params = ShapeParams(diameter=10.0)
    solids = cut(
        shape=ShapeKind.ROUND,
        params=params,
        u=Anchored(Anchor.START, 10.0),
        v=Anchored(Anchor.START, 10.0),
        series=series,
    )
    assert len(solids) == 1000


def test_serie_dont_certains_elements_sortent_garde_ceux_qui_touchent_la_face() -> None:
    params = ShapeParams(diameter=20.0)
    series = line(4, 300.0)
    solids = cut(shape=ShapeKind.ROUND, params=params, u=Anchored(Anchor.START, 0.0), series=series)
    assert [round(box_of(solid)[0][0] + 10.0) for solid in solids] == [0, 300, 600]


def test_serie_entierement_hors_de_la_face_refusee() -> None:
    with refused(OUTSIDE_PART):
        cut(u=Anchored(Anchor.START, 1000.0), series=line(3, 200.0))


# --- encoche -------------------------------------------------------------------------------


def notch(side: NotchSide = NotchSide.START_START, **fields: Any) -> list[Extrusion]:
    length = fields.pop("length", 50.0)
    width = fields.pop("width", 50.0)
    radius = fields.pop("radius", 0.0)
    params = NotchParams(length, width, radius, side)
    return cut(family=CutoutFamily.NOTCH, notch=params, **fields)


def test_encoche_au_coin_par_defaut_debouchante_et_dans_la_boite() -> None:
    solid = only(notch())
    assert box_of(solid) == ((0.0, 0.0, 0.0), (50.0, 50.0, THICKNESS))  # face contre face
    assert solid.volume() == pytest.approx(50.0 * 50.0 * THICKNESS)


@pytest.mark.parametrize(
    ("side", "low", "high"),
    [
        (NotchSide.START_START, (0.0, 0.0), (80.0, 30.0)),
        (NotchSide.END_START, (520.0, 0.0), (600.0, 30.0)),
        (NotchSide.START_END, (0.0, 370.0), (80.0, 400.0)),
        (NotchSide.END_END, (520.0, 370.0), (600.0, 400.0)),
    ],
)
def test_encoche_a_chaque_coin(
    side: NotchSide, low: tuple[float, float], high: tuple[float, float]
) -> None:
    solid = only(notch(side, length=80.0, width=30.0))
    assert box_of(solid)[0][:2] == low and box_of(solid)[1][:2] == high


@pytest.mark.parametrize(
    ("side", "low", "high"),
    [
        (NotchSide.V_START, (275.0, 0.0), (325.0, 30.0)),
        (NotchSide.V_END, (275.0, 370.0), (325.0, 400.0)),
        (NotchSide.U_START, (0.0, 170.0), (50.0, 230.0)),
        (NotchSide.U_END, (550.0, 170.0), (600.0, 230.0)),
    ],
)
def test_encoche_au_milieu_d_un_bord(
    side: NotchSide, low: tuple[float, float], high: tuple[float, float]
) -> None:
    length, width = (50.0, 60.0) if side.u_end is not None else (50.0, 30.0)
    solid = only(notch(side, length=length, width=width))
    assert box_of(solid)[0][:2] == low and box_of(solid)[1][:2] == high


def test_encoche_sur_un_bord_se_place_par_la_cote_ancree() -> None:
    solid = only(notch(NotchSide.V_START, u=Anchored(Anchor.START, 100.0)))
    assert box_of(solid)[0][0] == 75.0 and box_of(solid)[1][0] == 125.0
    solid = only(notch(NotchSide.U_END, v=Anchored(Anchor.END, 100.0)))
    assert box_of(solid)[0][1] == 275.0 and box_of(solid)[1][1] == 325.0


def test_encoche_au_coin_ignore_la_cote_ancree() -> None:
    assert box_of(only(notch(u=Anchored(Anchor.END, 5.0))))[0] == (0.0, 0.0, 0.0)


def test_encoche_rayon_d_angle_interieur_au_coin() -> None:
    solid = only(notch(radius=10.0))
    assert solid.section.area() == pytest.approx(2500.0 - (4 - math.pi) / 4 * 100.0)
    assert len([e for e in solid.section.elements if isinstance(e, Arc)]) == 1


def test_encoche_rayon_d_angle_interieur_sur_un_bord_arrondit_les_deux_fonds() -> None:
    solid = only(notch(NotchSide.V_START, width=30.0, radius=10.0))
    assert solid.section.area() == pytest.approx(1500.0 - 2 * (4 - math.pi) / 4 * 100.0)
    assert len([e for e in solid.section.elements if isinstance(e, Arc)]) == 2


def test_encoche_rayon_trop_grand_ou_trop_petit() -> None:
    with refused(RADIUS_TOO_LARGE):
        notch(radius=51.0)
    with refused(SHAPE_TOO_SMALL):
        notch(length=0.5)
    with refused(SHAPE_TOO_SMALL):
        notch(width=0.0)


def test_encoche_plus_grande_que_la_face_est_bornee_a_la_boite() -> None:
    solid = only(notch(length=700.0, width=30.0))
    assert box_of(solid) == ((0.0, 0.0, 0.0), (LENGTH, 30.0, THICKNESS))


def test_encoche_sur_un_bord_qui_depasse_un_coin_est_bornee() -> None:
    solid = only(notch(NotchSide.V_START, u=Anchored(Anchor.START, 10.0)))
    assert box_of(solid)[0][0] == 0.0 and box_of(solid)[1][0] == 35.0
    assert solid.section.area() == pytest.approx(35.0 * 50.0)


def test_encoche_entierement_hors_de_la_face_refusee() -> None:
    with refused(OUTSIDE_PART):
        notch(NotchSide.V_START, u=Anchored(Anchor.START, -100.0))


def test_encoche_borgne() -> None:
    solid = only(notch(depth=6.0))
    assert box_of(solid)[0][2] == pytest.approx(12.0)
    assert box_of(solid)[1][2] == THICKNESS  # pas de dépassement : borne de la brute
    assert solid.length == pytest.approx(6.0)


@pytest.mark.parametrize("side", list(NotchSide))
def test_encoche_ne_sort_jamais_de_la_boite_de_la_brute(side: NotchSide) -> None:
    for width in (30.0, 700.0):
        assert all(
            within_part(solid) for solid in notch(side, length=80.0, width=width, radius=5.0)
        )


def test_encoche_en_serie_le_long_de_son_bord() -> None:
    solids = notch(NotchSide.V_START, u=Anchored(Anchor.START, 100.0), series=line(3, 100.0))
    assert [box_of(solid)[0][0] for solid in solids] == [75.0, 175.0, 275.0]
    along_v = notch(
        NotchSide.U_START, v=Anchored(Anchor.START, 50.0), series=line(2, 120.0, SeriesDirection.V)
    )
    assert [box_of(solid)[0][1] for solid in along_v] == [25.0, 145.0]


def test_encoche_en_serie_hors_de_son_bord_refusee() -> None:
    with refused(SERIES_UNSUPPORTED):
        notch(NotchSide.V_START, series=line(2, 100.0, SeriesDirection.V))
    with refused(SERIES_UNSUPPORTED):
        notch(NotchSide.START_START, series=line(2, 100.0))
    with refused(SERIES_UNSUPPORTED):
        notch(
            NotchSide.V_START,
            series=Series(SeriesKind.GRID, u=Spacing(2, 100.0), v=Spacing(2, 100.0)),
        )


def test_encoche_sur_une_face_de_chant() -> None:
    solid = only(
        cut(
            face=Face.Y_NEG,
            family=CutoutFamily.NOTCH,
            notch=NotchParams(40.0, 10.0, 0.0, NotchSide.START_START),
        )
    )
    assert box_of(solid)[0] == (0.0, 0.0, 0.0)  # face Y- : u = X, v = Z, entre en +Y
    assert box_of(solid)[1] == (40.0, WIDTH, 10.0)
