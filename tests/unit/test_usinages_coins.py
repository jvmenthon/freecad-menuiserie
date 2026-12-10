# SPDX-License-Identifier: LGPL-2.1-or-later
"""Coins arrondis et pans coupés (suite de test_usinages_decoupes).
(spécification § 4.2, 5, 6, 10 ; lot U-b)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Arc, Extrusion
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    Face,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeKind,
    ShapeParams,
    Spacing,
    cutout_solids,
)
from freecad.menuiserie.core.machining._errors import (
    CORNER_NONE,
    CORNER_OVERLAP,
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


# --- coin ----------------------------------------------------------------------------------


def corner(**fields: Any) -> list[Extrusion]:
    return cut(family=CutoutFamily.CORNER, corner=CornerParams(**fields))


def test_coin_arrondi_de_20_mm_aux_quatre_coins_par_defaut() -> None:
    solids = corner()
    assert len(solids) == 4
    lows = {box_of(solid)[0][:2] for solid in solids}
    assert lows == {(0.0, 0.0), (580.0, 0.0), (0.0, 380.0), (580.0, 380.0)}
    assert all(within_part(solid) for solid in solids)
    assert volume(solids) == pytest.approx(4 * (400.0 - math.pi * 100.0) * THICKNESS)


def test_coin_arrondi_traversant_sans_depassement() -> None:
    solid = only(corner(corners=(Corner.START_START,)))
    assert box_of(solid) == ((0.0, 0.0, 0.0), (20.0, 20.0, THICKNESS))
    assert solid.length == THICKNESS


def test_coin_arrondi_laisse_l_arc_tangent_aux_deux_bords() -> None:
    (arc,) = [
        e for e in only(corner(corners=(Corner.END_END,))).section.elements if isinstance(e, Arc)
    ]
    assert arc.center == pytest.approx((580.0, 380.0)) and arc.rx == 20.0


def test_pan_coupe_a_deux_distances() -> None:
    solid = only(
        corner(
            kind=CornerKind.CHAMFER, distance_u=30.0, distance_v=10.0, corners=(Corner.END_START,)
        )
    )
    assert box_of(solid)[0][:2] == (570.0, 0.0) and box_of(solid)[1][:2] == (600.0, 10.0)
    assert solid.section.area() == pytest.approx(150.0)
    points = {p for e in solid.section.elements for p in (e.start, e.end)}
    assert {(round(x, 6), round(y, 6)) for x, y in points} == {
        (600.0, 0.0),
        (570.0, 0.0),
        (600.0, 10.0),
    }


@pytest.mark.parametrize("corner_", list(Corner))
def test_pan_coupe_a_chaque_coin_enleve_le_triangle_du_coin(corner_: Corner) -> None:
    solid = only(
        corner(kind=CornerKind.CHAMFER, distance_u=40.0, distance_v=40.0, corners=(corner_,))
    )
    low, high = box_of(solid)[0][:2], box_of(solid)[1][:2]
    assert (low[0] == 0.0) == (not corner_.at_u_end) and (high[0] == LENGTH) == corner_.at_u_end
    assert (low[1] == 0.0) == (not corner_.at_v_end) and (high[1] == WIDTH) == corner_.at_v_end
    assert solid.section.area() == pytest.approx(800.0)


def test_coin_ignore_la_profondeur_et_reste_traversant() -> None:
    solid = only(
        cut(
            family=CutoutFamily.CORNER,
            depth=5.0,
            corner=CornerParams(corners=(Corner.START_START,)),
        )
    )
    assert solid.length == THICKNESS
    assert (
        only(
            cut(
                family=CutoutFamily.CORNER,
                depth=500.0,
                corner=CornerParams(corners=(Corner.START_START,)),
            )
        ).length
        == THICKNESS
    )


def test_coin_choix_des_coins() -> None:
    assert len(corner(corners=(Corner.START_START, Corner.END_END))) == 2
    assert len(corner(corners=(Corner.START_START, Corner.START_START))) == 1  # sans doublon
    with refused(CORNER_NONE):
        corner(corners=())


def test_coin_deux_coins_voisins_qui_se_recoupent() -> None:
    with refused(CORNER_OVERLAP):
        corner(radius=201.0, corners=(Corner.START_START, Corner.START_END))  # côté de 400
    with refused(CORNER_OVERLAP):
        corner(radius=301.0, corners=(Corner.START_START, Corner.END_START))  # côté de 600
    assert len(corner(radius=300.0, corners=(Corner.START_START, Corner.END_START))) == 2


def test_coin_diagonaux_ne_se_recoupent_pas() -> None:
    assert len(corner(radius=390.0, corners=(Corner.START_START, Corner.END_END))) == 2


def test_coin_plus_grand_que_la_face_refuse() -> None:
    with refused(CORNER_OVERLAP):
        corner(radius=401.0, corners=(Corner.START_START,))
    with refused(CORNER_OVERLAP):
        corner(kind=CornerKind.CHAMFER, distance_u=601.0, corners=(Corner.START_START,))


def test_coin_cotes_minimales() -> None:
    with refused(SHAPE_TOO_SMALL):
        corner(radius=0.5)
    with refused(SHAPE_TOO_SMALL):
        corner(kind=CornerKind.CHAMFER, distance_v=0.0)
    assert len(corner(radius=1.0)) == 4


def test_coin_utilise_les_cotes_de_son_genre_seulement() -> None:
    assert len(corner(kind=CornerKind.CHAMFER, radius=0.0)) == 4  # le rayon est ignoré
    assert len(corner(kind=CornerKind.ROUND, distance_u=0.0, distance_v=0.0)) == 4


def test_coin_ne_se_repete_pas() -> None:
    with refused(SERIES_UNSUPPORTED):
        cut(family=CutoutFamily.CORNER, series=line(2, 100.0))


def test_coin_sur_une_piece_minuscule() -> None:
    tiny = PartSize(30.0, 30.0, 18.0)
    assert len(cut(tiny, family=CutoutFamily.CORNER, corner=CornerParams(radius=15.0))) == 4
    with refused(CORNER_OVERLAP):
        cut(tiny, family=CutoutFamily.CORNER, corner=CornerParams(radius=16.0))


# --- ensemble ------------------------------------------------------------------------------


@pytest.mark.parametrize("family", list(CutoutFamily))
def test_valeurs_par_defaut_de_chaque_famille_sont_calculables(family: CutoutFamily) -> None:
    solids = cut(family=family)
    assert solids and all(isinstance(solid, Extrusion) for solid in solids)


@pytest.mark.parametrize("family", [CutoutFamily.NOTCH, CutoutFamily.EDGE_CUT, CutoutFamily.CORNER])
@pytest.mark.parametrize("face", list(Face))
def test_familles_bornees_ne_sortent_jamais_de_la_boite_sur_chaque_face(
    family: CutoutFamily, face: Face
) -> None:
    solids = cut(
        family=family,
        face=face,
        shape=ShapeKind.ROUND,
        params=ShapeParams(diameter=100.0),
        u=Anchored(Anchor.START, 0.0),
        v=Anchored(Anchor.START, 0.0),
        corner=CornerParams(radius=5.0),  # les faces de bout n'ont que 18 mm de côté
    )
    assert solids and all(within_part(solid) for solid in solids)


def test_decoupe_est_une_valeur_immuable_et_hachable() -> None:
    first, second = Cutout(), Cutout()
    assert first == second and hash(first) == hash(second)
    assert len({solid for solid in cutout_solids(PLATE, first)}) == 1  # utilisable en cache


def test_calcul_deterministe() -> None:
    description = Cutout(family=CutoutFamily.GROOVE, depth=8.0)
    assert cutout_solids(PLATE, description) == cutout_solids(PLATE, description)
