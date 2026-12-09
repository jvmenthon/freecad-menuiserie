# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpes d'une pièce (lot U-b) avec FreeCAD réel : le contour plan extrudé (segments et arcs
exacts) donne un solide valide, de volume exact, qui s'enlève proprement d'une planche ; les
usinages bornés laissent intact un tenon qui dépasse de la brute."""

from __future__ import annotations

import math
from typing import Any

import pytest

pytestmark = pytest.mark.integration

Part = pytest.importorskip("Part")
solids = pytest.importorskip("freecad.menuiserie.features.solids")
geometry = pytest.importorskip("freecad.menuiserie.core.geometry")
machining = pytest.importorskip("freecad.menuiserie.core.machining")

LENGTH, WIDTH, THICKNESS = 600.0, 400.0, 18.0
PLATE = machining.PartSize(LENGTH, WIDTH, THICKNESS)
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS


def tools(**fields: Any) -> tuple[Any, ...]:
    """Solides à retirer de la planche pour ``Cutout(**fields)``."""
    return tuple(machining.cutout_solids(PLATE, machining.Cutout(**fields)))


def removed(**fields: Any) -> float:
    """Volume réellement enlevé à la planche par ``Cutout(**fields)`` (planche seule)."""
    board = Part.makeBox(LENGTH, WIDTH, THICKNESS)
    shape = solids.machined_shape(board, [], list(tools(**fields)))
    assert shape.isValid() and len(shape.Solids) == 1
    return float(board.Volume - shape.Volume)


def test_contour_extrude_donne_un_solide_valide_de_bon_volume() -> None:
    (tool,) = tools(shape=machining.ShapeKind.ROUND, params=machining.ShapeParams(diameter=60.0))
    shape = solids.solid_shape(tool)
    assert shape.isValid() and len(shape.Solids) == 1
    assert shape.Volume == pytest.approx(math.pi * 900.0 * (THICKNESS + 0.02), rel=1e-6)
    box = shape.BoundBox
    assert (box.ZMin, box.ZMax) == (pytest.approx(-0.01), pytest.approx(THICKNESS + 0.01))


def test_lumiere_ronde_traversante() -> None:
    volume = removed(shape=machining.ShapeKind.ROUND, params=machining.ShapeParams(diameter=60.0))
    assert volume == pytest.approx(math.pi * 900.0 * THICKNESS, rel=1e-6)


def test_lumiere_oblongue_borgne_tournee() -> None:
    params = machining.ShapeParams(length=120.0, width=30.0, rotation=30.0)
    volume = removed(shape=machining.ShapeKind.OBLONG, params=params, depth=6.0)
    assert volume == pytest.approx((90.0 * 30.0 + math.pi * 225.0) * 6.0, rel=1e-6)


def test_lumiere_triangulaire_et_polygonale() -> None:
    triangle = machining.ShapeParams(length=80.0, width=60.0, apex_offset=20.0)
    assert removed(shape=machining.ShapeKind.TRIANGLE, params=triangle) == pytest.approx(
        2400.0 * THICKNESS, rel=1e-6
    )
    hexagon = machining.ShapeParams(sides=6, diameter=40.0)
    assert removed(shape=machining.ShapeKind.POLYGON, params=hexagon) == pytest.approx(
        3 * math.sqrt(3) / 2 * 400.0 * THICKNESS, rel=1e-6
    )


def test_lumiere_en_segment_de_disque_et_en_secteur() -> None:
    arc = machining.ShapeParams(chord=100.0, sagitta=25.0)
    radius = (2500.0 + 625.0) / 50.0
    angle = 2 * math.atan2(50.0, radius - 25.0)
    area = radius**2 / 2 * (angle - math.sin(angle))
    assert removed(shape=machining.ShapeKind.ARC, params=arc) == pytest.approx(
        area * THICKNESS, rel=1e-6
    )
    sector = machining.ShapeParams(radius=50.0, angle=270.0)  # secteur concave
    assert removed(shape=machining.ShapeKind.SECTOR, params=sector) == pytest.approx(
        math.pi * 2500.0 * 0.75 * THICKNESS, rel=1e-6
    )


def test_lumiere_en_polygone_par_points_avec_un_sommet_arrondi() -> None:
    points = tuple(
        machining.Vertex(*point)
        for point in ((0.0, 0.0), (80.0, 0.0), (80.0, 30.0, 10.0), (0.0, 30.0))
    )
    params = machining.ShapeParams(points=points)
    expected = 2400.0 - (4 - math.pi) / 4 * 100.0
    assert removed(shape=machining.ShapeKind.POINTS, params=params) == pytest.approx(
        expected * THICKNESS, rel=1e-6
    )


def test_serie_de_lumieres_en_grille() -> None:
    spacing = machining.Spacing
    series = machining.Series(
        machining.SeriesKind.GRID, machining.SeriesDirection.U, spacing(3, 40.0), spacing(2, 40.0)
    )
    params = machining.ShapeParams(diameter=20.0)
    volume = removed(shape=machining.ShapeKind.ROUND, params=params, series=series)
    assert volume == pytest.approx(6 * math.pi * 100.0 * THICKNESS, rel=1e-6)


def test_encoche_au_coin_avec_rayon_d_angle_interieur() -> None:
    notch = machining.NotchParams(80.0, 30.0, 10.0, machining.NotchSide.END_END)
    volume = removed(family=machining.CutoutFamily.NOTCH, notch=notch)
    assert volume == pytest.approx((2400.0 - (4 - math.pi) / 4 * 100.0) * THICKNESS, rel=1e-6)


def test_rainure_arretee_aux_bouts_ronds() -> None:
    groove = machining.GrooveParams(8.0, 20.0, 20.0, True)
    volume = removed(family=machining.CutoutFamily.GROOVE, groove=groove, depth=8.0)
    assert volume == pytest.approx((552.0 * 8.0 + math.pi * 16.0) * 8.0, rel=1e-6)


def test_rainure_filante_debouche_aux_deux_bouts() -> None:
    volume = removed(family=machining.CutoutFamily.GROOVE, depth=8.0)
    assert volume == pytest.approx(LENGTH * 8.0 * 8.0, rel=1e-6)


def test_coins_arrondis_et_pans_coupes() -> None:
    rounded = removed(family=machining.CutoutFamily.CORNER)  # 4 coins, rayon 20
    assert rounded == pytest.approx(4 * (400.0 - math.pi * 100.0) * THICKNESS, rel=1e-6)
    chamfer = machining.CornerParams(machining.CornerKind.CHAMFER, distance_u=30.0, distance_v=10.0)
    assert removed(family=machining.CutoutFamily.CORNER, corner=chamfer) == pytest.approx(
        4 * 150.0 * THICKNESS, rel=1e-6
    )


def test_decoupe_de_bord_en_demi_rond() -> None:
    params = machining.ShapeParams(diameter=100.0)
    volume = removed(
        family=machining.CutoutFamily.EDGE_CUT,
        shape=machining.ShapeKind.ROUND,
        params=params,
        u=machining.Anchored(machining.Anchor.START, 0.0),
    )
    assert volume == pytest.approx(math.pi * 2500.0 / 2 * THICKNESS, rel=1e-6)


def test_decoupe_de_bord_ne_coupe_pas_le_tenon_qui_depasse() -> None:
    """Un tenon rapporté au bout de la planche reste entier : l'usinage est borné à la brute.

    Le tenon (y de 240 à 280) déborde du demi-rond (y de 150 à 250) : il tient par sa partie
    en face de la matière, et sa partie en face du creux ne doit pas être entamée."""
    tenon = geometry.Box(
        geometry.Vec3(LENGTH, 240.0, 4.0), geometry.Vec3(LENGTH + 40.0, 280.0, 14.0)
    )
    params = machining.ShapeParams(diameter=100.0)
    cuts = tools(
        family=machining.CutoutFamily.EDGE_CUT,
        shape=machining.ShapeKind.ROUND,
        params=params,
        u=machining.Anchored(machining.Anchor.END, 0.0),
    )  # demi-rond centré sur le bout de la planche
    board = Part.makeBox(LENGTH, WIDTH, THICKNESS)
    shape = solids.machined_shape(board, [tenon], list(cuts))
    assert shape.isValid() and len(shape.Solids) == 1
    tenon_volume = 40.0 * 40.0 * 10.0
    expected = BOARD_VOLUME - math.pi * 2500.0 / 2 * THICKNESS + tenon_volume
    assert shape.Volume == pytest.approx(expected, rel=1e-6)
    assert shape.common(solids.solid_shape(tenon)).Volume == pytest.approx(tenon_volume, rel=1e-6)


def test_encoche_ne_coupe_pas_un_tenon_en_bout() -> None:
    """Encoche ouverte sur le bout (x de 520 à 600, y de 0 à 30) et tenon (y de 20 à 60) qui la
    déborde : le tenon est gardé entier."""
    tenon = geometry.Box(geometry.Vec3(LENGTH, 20.0, 4.0), geometry.Vec3(LENGTH + 40.0, 60.0, 14.0))
    notch = machining.NotchParams(80.0, 30.0, 0.0, machining.NotchSide.END_START)
    cuts = tools(family=machining.CutoutFamily.NOTCH, notch=notch)
    board = Part.makeBox(LENGTH, WIDTH, THICKNESS)
    shape = solids.machined_shape(board, [tenon], list(cuts))
    assert shape.isValid() and len(shape.Solids) == 1
    expected = BOARD_VOLUME - 80.0 * 30.0 * THICKNESS + 40.0 * 40.0 * 10.0
    assert shape.Volume == pytest.approx(expected, rel=1e-6)
