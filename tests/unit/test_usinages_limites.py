# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cas limites des usinages (lot U-a) : valeurs invalides, faces X/Y, séries, arrondis."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    MAX_DIAMETER_MM,
    MAX_OFFSET_MM,
    OVERRUN_MM,
    Anchor,
    Anchored,
    Drilling,
    Face,
    HoleFamily,
    HoleParams,
    MachiningError,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    Spacing,
    drilling_solids,
    series_points,
    system32,
)
from tests.unit.aides_usinages import PLATE, centres, cones, cylinders

NAN = math.nan
INF = math.inf


@pytest.mark.parametrize("bad", [NAN, INF, -INF])
def test_valeurs_non_finies_refusees_partout(bad: float) -> None:
    with pytest.raises(MachiningError):
        Anchored(Anchor.START, bad)
    with pytest.raises(MachiningError):
        HoleParams(diameter=bad)
    with pytest.raises(MachiningError):
        HoleParams(counterbore_diameter=bad)
    with pytest.raises(MachiningError):
        HoleParams(countersink_angle=bad)
    with pytest.raises(MachiningError):
        Spacing(2, bad)
    with pytest.raises(MachiningError):
        Spacing(2, 20.0, margin_end=bad)
    with pytest.raises(MachiningError):
        PartSize(bad, 1.0, 1.0)


@pytest.mark.parametrize("sizes", [(0.0, 1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, 0.0)])
def test_cotes_de_piece_nulles_ou_negatives(sizes: tuple[float, float, float]) -> None:
    with pytest.raises(MachiningError):
        PartSize(*sizes)


def test_diametre_nul_ou_negatif_refuse() -> None:
    for diameter in (0.0, -5.0, 0.999):
        with pytest.raises(MachiningError):
            HoleParams(diameter=diameter)


def test_lamage_negatif_refuse() -> None:
    with pytest.raises(MachiningError):
        HoleParams(counterbore_depth=-1.0)
    with pytest.raises(MachiningError):
        HoleParams(countersink_diameter=-1.0)


@pytest.mark.parametrize("angle", [9.99, 170.01, 0.0, -90.0, 180.0])
def test_angle_de_fraisure_hors_bornes(angle: float) -> None:
    description = Drilling(
        family=HoleFamily.COUNTERSINK, params=HoleParams(8.0, 0.0, countersink_angle=angle)
    )
    with pytest.raises(MachiningError):
        drilling_solids(PLATE, description)


@pytest.mark.parametrize("angle", [10.0, 170.0])
def test_angle_de_fraisure_aux_bornes_dans_une_piece_epaisse(angle: float) -> None:
    thick = PartSize(600.0, 400.0, 200.0)
    description = Drilling(
        family=HoleFamily.COUNTERSINK,
        params=HoleParams(8.0, 0.0, countersink_diameter=10.0, countersink_angle=angle),
    )
    assert cones(drilling_solids(thick, description))


@pytest.mark.parametrize("face", [Face.X_POS, Face.X_NEG])
def test_faces_x_u_est_y_et_v_est_z(face: Face) -> None:
    description = Drilling(face=face, u=Anchored(Anchor.START, 50.0), v=Anchored(Anchor.START, 7.0))
    (hole,) = cylinders(drilling_solids(PLATE, description))
    assert (hole.base.y, hole.base.z) == (50.0, 7.0)


@pytest.mark.parametrize("face", [Face.Y_POS, Face.Y_NEG])
def test_faces_y_u_est_x_et_v_est_z(face: Face) -> None:
    description = Drilling(face=face, u=Anchored(Anchor.END, 50.0), v=Anchored(Anchor.END, 5.0))
    (hole,) = cylinders(drilling_solids(PLATE, description))
    assert (hole.base.x, hole.base.z) == (550.0, 13.0)


def test_debut_est_le_meme_bout_sur_une_face_et_sa_contre_face() -> None:
    middle = Anchored()
    for first, second, index_u in (
        (Face.Z_POS, Face.Z_NEG, 0),
        (Face.Y_POS, Face.Y_NEG, 0),
        (Face.X_POS, Face.X_NEG, 1),
    ):
        # Face de bout ou de chant : la ligne est au milieu de l'épaisseur (v = Z).
        across = Anchored(Anchor.START, 37.0) if first is Face.Z_POS else middle
        a = system32(first, 3, across=across)
        b = system32(second, 3, across=across)
        assert [c.base.component(index_u) for c in cylinders(drilling_solids(PLATE, a))] == [
            c.base.component(index_u) for c in cylinders(drilling_solids(PLATE, b))
        ]


def test_debouchant_suit_l_epaisseur_sur_une_face_de_bout() -> None:
    for length in (300.0, 1200.0):
        size = PartSize(length, 100.0, 20.0)
        (hole,) = cylinders(drilling_solids(size, Drilling(face=Face.X_POS)))
        assert hole.height == pytest.approx(length + 0.02)


def test_pointe_et_debouchant_pas_de_cone() -> None:
    solids = drilling_solids(PLATE, Drilling(params=HoleParams(8.0, 0.0, pointed=True)))
    assert not cones(solids)


def test_pointe_avec_profondeur_egale_a_l_epaisseur_refusee() -> None:
    with pytest.raises(MachiningError):
        drilling_solids(PLATE, Drilling(params=HoleParams(8.0, 18.0, pointed=True)))


def test_fraisure_plus_large_que_la_face_est_ecretee_sans_erreur() -> None:
    narrow = PartSize(600.0, 20.0, 40.0)
    description = Drilling(
        family=HoleFamily.COUNTERSINK,
        params=HoleParams(5.0, 0.0, countersink_diameter=60.0),
    )
    assert drilling_solids(narrow, description)


def test_lamage_plus_large_que_la_face_est_ecrete_sans_erreur() -> None:
    narrow = PartSize(600.0, 20.0, 40.0)
    description = Drilling(
        family=HoleFamily.COUNTERBORE, params=HoleParams(5.0, 0.0, counterbore_diameter=60.0)
    )
    assert len(drilling_solids(narrow, description)) == 2


def test_serie_en_partie_hors_matiere_garde_les_elements_dans_la_face() -> None:
    # 37 + 31 * 32 = 1029 > 600 : seuls les trous dont le disque recouvre la face restent.
    description = system32(Face.Z_POS, 40)
    xs = [x for x, _ in centres(drilling_solids(PLATE, description))]
    assert xs == [37.0 + 32.0 * k for k in range(len(xs))]
    assert max(xs) < 600.0 + 2.5
    assert len(xs) == 18


def test_serie_de_1000_elements_sur_une_grande_face() -> None:
    big = PartSize(100000.0, 100.0, 18.0)
    description = system32(Face.Z_POS, 1000)
    assert len(cylinders(drilling_solids(big, description))) == 1000


def test_grille_de_mille_elements_au_plus() -> None:
    big = PartSize(100000.0, 100000.0, 18.0)
    series = Series(SeriesKind.GRID, SeriesDirection.U, Spacing(40, 10.0), Spacing(25, 10.0))
    description = Drilling(
        u=Anchored(Anchor.START, 5.0), v=Anchored(Anchor.START, 5.0), series=series
    )
    assert len(drilling_solids(big, description)) == 1000
    with pytest.raises(MachiningError):
        Series(SeriesKind.GRID, SeriesDirection.U, Spacing(40, 10.0), Spacing(26, 10.0))


def test_ancrage_fin_avec_pas_s_eloigne_du_bout() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(3, 20.0))
    points = series_points(series, (Anchored(Anchor.END, 30.0), Anchored()), (200.0, 50.0), 8.0)
    assert [p[0] for p in points] == [170.0, 150.0, 130.0]


def test_ancrage_centre_avec_pas_pair_et_impair() -> None:
    for count, expected in ((2, [90.0, 110.0]), (3, [80.0, 100.0, 120.0])):
        series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(count, 20.0))
        points = series_points(series, (Anchored(), Anchored()), (200.0, 50.0), 8.0)
        assert [p[0] for p in points] == expected


def test_ancrage_centre_avec_decalage_deplace_toute_la_serie() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 20.0))
    points = series_points(series, (Anchored(Anchor.CENTER, 10.0), Anchored()), (200.0, 50.0), 8.0)
    assert [p[0] for p in points] == [100.0, 120.0]


def test_repartition_ignore_la_cote_ancree_et_respecte_les_marges() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(3, 0.0, 10.0, 30.0))
    points = series_points(series, (Anchored(Anchor.END, 999.0), Anchored()), (200.0, 50.0), 8.0)
    assert [p[0] for p in points] == [10.0, 90.0, 170.0]


def test_entraxe_juste_au_minimum_avec_arrondi_flottant() -> None:
    # Marges automatiques : 2 mm au bord et entre les trous, entraxe 8,1 + 2 = 10,1 calculé en
    # flottant (4 x 8,1 + 5 x 2 n'est pas exact).
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(4, 0.0, 0.0, 0.0))
    points = series_points(series, (Anchored(), Anchored()), (4 * 8.1 + 5 * 2.0, 50.0), 8.1)
    assert len(points) == 4
    # 0,1 + 0,2 + 0,3 : cumuls flottants classiques, entraxe exactement au minimum.
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(11, 0.0, 0.1, 0.2))
    extent = 0.1 + 0.2 + 10 * 10.0
    assert len(series_points(series, (Anchored(), Anchored()), (extent, 9.0), 8.0)) == 11


def test_entraxe_sous_le_minimum_refuse_meme_de_peu() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 9.99))
    with pytest.raises(MachiningError):
        series_points(series, (Anchored(), Anchored()), (200.0, 50.0), 8.0)


def test_repartition_avec_marges_depassant_la_face_refusee() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(3, 0.0, 150.0, 150.0))
    with pytest.raises(MachiningError):
        series_points(series, (Anchored(), Anchored()), (200.0, 50.0), 8.0)


def test_pas_enorme_refuse() -> None:
    with pytest.raises(MachiningError, match="10000 mm"):
        Spacing(1000, 1e308)


def test_piece_enorme_et_decalage_au_maximum() -> None:
    big = PartSize(1e9, 1e9, 1e6)
    (hole,) = cylinders(drilling_solids(big, Drilling(u=Anchored(Anchor.START, MAX_OFFSET_MM))))
    assert hole.base.x == MAX_OFFSET_MM


def test_decalage_ancre_au_dessus_du_maximum_refuse() -> None:
    for offset in (MAX_OFFSET_MM + 1, -MAX_OFFSET_MM - 1, 1e300):
        with pytest.raises(MachiningError, match="dépasser"):
            Anchored(Anchor.START, offset)
    Anchored(Anchor.END, -MAX_OFFSET_MM)


@pytest.mark.parametrize("field", ["step", "margin_start", "margin_end"])
def test_pas_et_marges_au_dessus_du_maximum_refuses(field: str) -> None:
    Spacing(2, **{field: MAX_OFFSET_MM})
    with pytest.raises(MachiningError, match="dépasser"):
        Spacing(2, **{field: MAX_OFFSET_MM + 0.5})


@pytest.mark.parametrize("count", [True, 2.0, 2.5, "3", None])
def test_nombre_d_elements_doit_etre_un_entier(count: object) -> None:
    with pytest.raises(MachiningError, match="au moins 1"):
        Spacing(count)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "params",
    [
        {"diameter": MAX_DIAMETER_MM + 0.1},
        {"counterbore_diameter": MAX_DIAMETER_MM + 0.1},
        {"countersink_diameter": MAX_DIAMETER_MM + 0.1},
    ],
)
def test_diametre_au_dessus_du_maximum_refuse(params: dict[str, Any]) -> None:
    with pytest.raises(MachiningError, match="ne peut pas dépasser"):
        HoleParams(**params)


def test_diametre_au_maximum_accepte() -> None:
    thick = PartSize(1000.0, 1000.0, 100.0)
    (hole,) = cylinders(drilling_solids(thick, Drilling(params=HoleParams(MAX_DIAMETER_MM))))
    assert hole.radius == MAX_DIAMETER_MM / 2


@pytest.mark.parametrize("family", [HoleFamily.COUNTERBORE, HoleFamily.COUNTERSINK])
def test_diametre_resolu_par_defaut_au_dessus_du_maximum_refuse(family: HoleFamily) -> None:
    thick = PartSize(1000.0, 1000.0, 100.0)
    description = Drilling(family=family, params=HoleParams(110.0, 0.0))
    with pytest.raises(MachiningError, match="ne peut pas dépasser"):
        drilling_solids(thick, description)


def test_diametre_de_lamage_ou_de_fraisure_negatif_message_dedie() -> None:
    with pytest.raises(MachiningError, match="positif ou nul"):
        HoleParams(counterbore_diameter=-1.0)
    with pytest.raises(MachiningError, match="positif ou nul"):
        HoleParams(countersink_diameter=-1.0)


def test_fraisure_a_peine_plus_large_que_le_trou_refusee() -> None:
    thick = PartSize(600.0, 400.0, 50.0)
    params = HoleParams(8.0, 0.0, countersink_diameter=8.05)
    with pytest.raises(MachiningError, match=r"au moins 0\.1 mm"):
        drilling_solids(thick, Drilling(family=HoleFamily.COUNTERSINK, params=params))
    ok = HoleParams(8.0, 0.0, countersink_diameter=8.1)
    assert cones(drilling_solids(thick, Drilling(family=HoleFamily.COUNTERSINK, params=ok)))


def test_angle_de_fraisure_verifie_avant_la_profondeur() -> None:
    description = Drilling(
        family=HoleFamily.COUNTERSINK, params=HoleParams(8.0, 100.0, countersink_angle=5.0)
    )
    with pytest.raises(MachiningError, match="angle"):
        drilling_solids(PLATE, description)


def test_serie_tout_hors_de_la_face_refusee_sur_une_face_de_bout() -> None:
    description = Drilling(face=Face.X_POS, u=Anchored(Anchor.START, -500.0))
    with pytest.raises(MachiningError):
        drilling_solids(PLATE, description)


def test_systeme_32_compte_invalide() -> None:
    for count in (0, -1, 1001):
        with pytest.raises(MachiningError):
            system32(Face.Z_POS, count)


def test_systeme_32_est_borgne_de_12_mm_et_de_5_mm() -> None:
    (hole,) = cylinders(drilling_solids(PLATE, system32(Face.Z_POS, 1)))
    assert hole.radius == 2.5
    assert hole.height == pytest.approx(12.01)


def test_systeme_32_dans_une_piece_plus_mince_que_12_mm_refuse() -> None:
    with pytest.raises(MachiningError):
        drilling_solids(PartSize(600.0, 400.0, 10.0), system32(Face.Z_POS, 2))


def test_fraisure_deborde_de_la_face_sans_changer_de_pente() -> None:
    (cone,) = cones(drilling_solids(PLATE, Drilling(family=HoleFamily.COUNTERSINK)))
    slope = (cone.base_radius - cone.top_radius) / cone.height
    assert slope == pytest.approx(1.0)  # 90 degres : 1 mm de rayon par mm de profondeur
    assert cone.base_radius == pytest.approx(8.0 + OVERRUN_MM)
