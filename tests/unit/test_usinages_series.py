# SPDX-License-Identifier: LGPL-2.1-or-later
"""Séries d'un perçage : ligne, grille, système 32 et bornes (spécification § 4.4, 10)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.machining import (
    MAX_SERIES_ELEMENTS,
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
from tests.unit.aides_usinages import PLATE, centres, cylinders

START_37 = Anchored(Anchor.START, 37.0)
HOLE_5 = HoleParams(5.0, 12.0)


def line(count: int, step: float = 32.0, anchor: Anchored = START_37, **margins: float) -> Drilling:
    """Ligne de trous Ø 5 le long de u, à 37 mm du bord de largeur."""
    spacing = Spacing(count, step, **margins)
    series = Series(SeriesKind.LINE, SeriesDirection.U, spacing)
    return Drilling(u=anchor, v=START_37, params=HOLE_5, series=series)


def xs(description: Drilling) -> list[float]:
    return [x for x, _ in centres(drilling_solids(PLATE, description))]


def test_un_seul_element_sans_serie() -> None:
    assert centres(drilling_solids(PLATE, Drilling())) == [(300.0, 200.0)]


def test_ligne_au_pas_depuis_le_debut() -> None:
    assert xs(line(4)) == [37.0, 69.0, 101.0, 133.0]


def test_ligne_au_pas_depuis_la_fin_s_eloigne_du_bout() -> None:
    assert xs(line(3, anchor=Anchored(Anchor.END, 37.0))) == [563.0, 531.0, 499.0]


def test_ligne_au_pas_centree_sur_le_centre() -> None:
    assert xs(line(3, 50.0, Anchored(Anchor.CENTER))) == [250.0, 300.0, 350.0]
    assert xs(line(2, 50.0, Anchored(Anchor.CENTER, 10.0))) == [285.0, 335.0]


def test_ligne_repartie_entre_deux_marges() -> None:
    positions = xs(line(5, 0.0, margin_start=50.0, margin_end=100.0))
    assert positions == pytest.approx([50.0, 162.5, 275.0, 387.5, 500.0])


def test_ligne_repartie_sans_marge_laisse_la_meme_matiere_au_bord() -> None:
    # Retour de jv du 2026-12-10 : avec un pas et des marges à 0, les trous extrêmes étaient
    # centrés sur les bouts de la pièce, donc coupés. 600 = 5 x 5 + 6 x 95,8333…
    positions = xs(line(5, 0.0))
    gap = (600.0 - 5 * 5.0) / 6
    expected = [gap + 2.5 + index * (5.0 + gap) for index in range(5)]
    assert positions == pytest.approx(expected)
    assert positions[0] - 2.5 == pytest.approx(600.0 - positions[-1] - 2.5)


def test_ligne_repartie_une_seule_marge_donnee() -> None:
    positions = xs(line(3, 0.0, margin_start=50.0))
    # dernier trou : même matière au bord qu'entre deux trous
    step = positions[1] - positions[0]
    assert positions[0] == pytest.approx(50.0)
    assert 600.0 - positions[-1] - 2.5 == pytest.approx(step - 5.0)


def test_ligne_le_long_de_v() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.V, v=Spacing(3, 40.0))
    description = Drilling(u=START_37, v=Anchored(Anchor.END, 20.0), params=HOLE_5, series=series)
    assert centres(drilling_solids(PLATE, description)) == [
        (37.0, 380.0),
        (37.0, 340.0),
        (37.0, 300.0),
    ]


def test_la_ligne_ignore_le_reglage_de_l_autre_axe() -> None:
    series = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(2, 50.0), Spacing(9, 50.0))
    assert len(drilling_solids(PLATE, Drilling(params=HOLE_5, series=series))) == 2


def test_grille_lignes_par_colonnes() -> None:
    series = Series(SeriesKind.GRID, u=Spacing(3, 50.0), v=Spacing(2, 0.0, 60.0, 60.0))
    description = Drilling(u=Anchored(Anchor.START, 100.0), params=HOLE_5, series=series)
    assert centres(drilling_solids(PLATE, description)) == [
        (100.0, 60.0),
        (150.0, 60.0),
        (200.0, 60.0),
        (100.0, 340.0),
        (150.0, 340.0),
        (200.0, 340.0),
    ]


def test_systeme_32_preset() -> None:
    description = system32(Face.Z_POS, 5)
    assert (description.family, description.face) == (HoleFamily.HOLE, Face.Z_POS)
    assert (description.params.diameter, description.params.depth) == (5.0, 12.0)
    assert centres(drilling_solids(PLATE, description)) == [
        (37.0, 37.0),
        (69.0, 37.0),
        (101.0, 37.0),
        (133.0, 37.0),
        (165.0, 37.0),
    ]


def test_systeme_32_depuis_le_chant_de_fin_le_long_de_v() -> None:
    description = system32(Face.X_POS, 3, along=SeriesDirection.V, start=Anchor.END)
    # face X+ : u = Y, v = Z ; le long de Z (70 mm) le troisième trou (z = -31) est entièrement
    # hors de la face : écarté, le deuxième (z = 1) est en partie hors : gardé
    assert description.v == Anchored(Anchor.END, 37.0)
    plate = PartSize(600.0, 400.0, 70.0)
    solids = cylinders(drilling_solids(plate, description))
    assert [round(c.base.z, 6) for c in solids] == [33.0, 1.0]
    assert {c.base.y for c in solids} == {37.0}


def test_systeme_32_cote_de_la_ligne_choisie() -> None:
    description = system32(Face.Z_NEG, 2, across=Anchored(Anchor.END, 50.0))
    assert centres(drilling_solids(PLATE, description)) == [(37.0, 350.0), (69.0, 350.0)]


def test_serie_mille_elements_au_plus() -> None:
    big = PartSize(2000.0, 2000.0, 18.0)
    series = Series(SeriesKind.GRID, u=Spacing(40, 10.0), v=Spacing(25, 10.0))
    solids = drilling_solids(big, Drilling(u=START_37, v=START_37, params=HOLE_5, series=series))
    assert MAX_SERIES_ELEMENTS == len(solids) == 1000


def test_serie_de_mille_et_un_elements_refusee() -> None:
    with pytest.raises(MachiningError, match="et 1000 au plus"):
        Spacing(1001)
    with pytest.raises(MachiningError, match=r"1000 éléments au plus \(1025 demandés\)"):
        Series(SeriesKind.GRID, u=Spacing(41), v=Spacing(25))


def test_un_axe_inutilise_ne_compte_pas_dans_le_plafond() -> None:
    assert Series(SeriesKind.LINE, SeriesDirection.U, Spacing(40), Spacing(40)).counts == (40, 1)


@pytest.mark.parametrize("count", [0, -1])
def test_nombre_d_elements_au_moins_1(count: int) -> None:
    with pytest.raises(MachiningError, match="au moins 1 élément"):
        Spacing(count)


@pytest.mark.parametrize("values", [{"step": -1.0}, {"margin_start": -1.0}, {"margin_end": -1.0}])
def test_pas_et_marges_negatifs_refuses(values: dict[str, float]) -> None:
    with pytest.raises(MachiningError, match="négatifs"):
        Spacing(2, **values)


def test_entraxe_au_moins_diametre_plus_2_mm() -> None:
    hole_8 = HoleParams(8.0)

    def series(step: float) -> Series:
        return Series(SeriesKind.LINE, u=Spacing(2, step))

    with pytest.raises(MachiningError, match=r"\(9 mm\) doit être d'au moins 10 mm"):
        drilling_solids(PLATE, Drilling(params=hole_8, series=series(9.0)))
    assert len(drilling_solids(PLATE, Drilling(params=hole_8, series=series(10.0)))) == 2


def test_l_entraxe_compte_le_plus_grand_diametre_du_lamage() -> None:
    series = Series(SeriesKind.LINE, u=Spacing(2, 17.0))
    description = Drilling(HoleFamily.COUNTERBORE, params=HoleParams(8.0), series=series)
    with pytest.raises(MachiningError, match="au moins 18 mm"):
        drilling_solids(PLATE, description)


def test_l_entraxe_repartie_trop_serre_refuse() -> None:
    spacing = Spacing(10, 0.0, 100.0, 100.0)  # 400 / 9 = 44,4 entre deux trous : accepté
    series = Series(SeriesKind.LINE, u=spacing)
    assert len(drilling_solids(PLATE, Drilling(params=HOLE_5, series=series))) == 10
    tight = Series(SeriesKind.LINE, u=Spacing(10, 0.0, 280.0, 280.0))  # 40 / 9 = 4,4 < 7
    with pytest.raises(MachiningError, match="entraxe"):
        drilling_solids(PLATE, Drilling(params=HOLE_5, series=tight))


def test_elements_hors_de_la_face_ecartes_et_serie_toute_hors_refusee() -> None:
    start = Anchored(Anchor.START, 590.0)
    kept = line(4, anchor=start)
    assert xs(kept) == [590.0]  # 622, 654... sont entièrement hors de la face
    with pytest.raises(MachiningError, match="entièrement hors de la pièce"):
        drilling_solids(PLATE, line(4, anchor=Anchored(Anchor.START, 700.0)))


def test_series_points_donne_les_centres_dans_la_face() -> None:
    series = Series(SeriesKind.GRID, u=Spacing(2, 20.0), v=Spacing(2, 20.0))
    anchors = (Anchored(Anchor.START, 10.0), Anchored(Anchor.END, 10.0))
    assert series_points(series, anchors, (600.0, 400.0), 5.0) == (
        (10.0, 390.0),
        (30.0, 390.0),
        (10.0, 370.0),
        (30.0, 370.0),
    )
