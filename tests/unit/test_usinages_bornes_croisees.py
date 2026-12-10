# SPDX-License-Identifier: LGPL-2.1-or-later
"""Bornes de la spécification § 10 prises aux limites, en combinaison (revue testeur) : profondeur
égale à l'épaisseur, plus petite profondeur, diamètre minimal, grille de 1 000 éléments au plus
près des bornes, rotation démesurée."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.machining import (
    MAX_OFFSET_MM,
    MAX_SERIES_ELEMENTS,
    MIN_DIAMETER_MM,
    OVERRUN_MM,
    Anchor,
    Anchored,
    Cutout,
    Drilling,
    Face,
    HoleParams,
    MachiningError,
    PartSize,
    Series,
    SeriesKind,
    ShapeKind,
    ShapeParams,
    Spacing,
    cutout_solids,
    drilling_solids,
)
from tests.unit.aides_usinages import PLATE, cylinders, extrusions

RECTANGLE = ShapeParams(length=50.0, width=50.0)


def cut(depth: float, size: PartSize = PLATE) -> Cutout:
    """Lumière rectangulaire de 50 x 50 de profondeur ``depth`` sur ``size`` (validée)."""
    description = Cutout(shape=ShapeKind.RECTANGLE, params=RECTANGLE, depth=depth)
    cutout_solids(size, description)
    return description


@pytest.mark.parametrize("depth", [PLATE.thickness, 0.001, PLATE.thickness / 2])
def test_profondeur_de_la_decoupe_dans_les_bornes(depth: float) -> None:
    assert len(extrusions(cutout_solids(PLATE, cut(depth)))) == 1


@pytest.mark.parametrize("depth", [PLATE.thickness + 0.01, 1e9, -0.001])
def test_profondeur_de_la_decoupe_hors_des_bornes(depth: float) -> None:
    with pytest.raises(MachiningError):
        cut(depth)


def test_percage_borgne_de_la_profondeur_la_plus_petite() -> None:
    description = Drilling(params=HoleParams(diameter=8.0, depth=0.001))
    (hole,) = cylinders(drilling_solids(PLATE, description))
    assert hole.height == pytest.approx(0.001 + OVERRUN_MM, abs=1e-9)  # dépassement côté face


def test_diametre_minimal_perce_une_piece_minuscule() -> None:
    tiny = PartSize(10.0, 10.0, 1.0)
    description = Drilling(params=HoleParams(diameter=MIN_DIAMETER_MM))
    (hole,) = cylinders(drilling_solids(tiny, description))
    assert hole.radius == MIN_DIAMETER_MM / 2


def test_mille_percages_en_grille_au_pas_minimal() -> None:
    """25 x 40 trous de 3 mm au pas de 5 mm (entraxe minimal : diamètre + 2 mm), sur la face de
    bout comme sur la grande face : 1 000 cylindres, tous dans la pièce."""
    series = Series(SeriesKind.GRID, u=Spacing(40, 5.0), v=Spacing(25, 5.0))
    big = PartSize(1000.0, 1000.0, 50.0)
    start = Anchored(Anchor.START, 20.0)
    for face in (Face.Z_POS, Face.Z_NEG):
        description = Drilling(
            face=face, u=start, v=start, params=HoleParams(diameter=3.0), series=series
        )
        holes = cylinders(drilling_solids(big, description))
        assert len(holes) == MAX_SERIES_ELEMENTS
        assert len({(round(h.base.x, 6), round(h.base.y, 6)) for h in holes}) == 1000


def test_grille_de_mille_un_percages_refusee() -> None:
    with pytest.raises(MachiningError):
        Series(SeriesKind.GRID, u=Spacing(41, 5.0), v=Spacing(25, 5.0))


def test_serie_au_pas_et_au_decalage_maximaux_sans_depassement() -> None:
    """Pas et décalage à 10 000 mm sur une pièce énorme : calcul fini, pas de débordement."""
    huge = PartSize(1e6, 1e6, 18.0)
    series = Series(SeriesKind.LINE, u=Spacing(3, MAX_OFFSET_MM))
    description = Drilling(u=Anchored(Anchor.START, MAX_OFFSET_MM), series=series)
    holes = cylinders(drilling_solids(huge, description))
    assert [h.base.x for h in holes] == [10_000.0, 20_000.0, 30_000.0]
    assert all(math.isfinite(h.base.y) for h in holes)


@pytest.mark.parametrize("rotation", [0.0, 360.0, -720.0, 1e300])
def test_rotation_demesuree_de_la_forme_reste_finie(rotation: float) -> None:
    description = Cutout(
        shape=ShapeKind.RECTANGLE,
        params=ShapeParams(length=50.0, width=20.0, rotation=rotation),
    )
    (solid,) = extrusions(cutout_solids(PLATE, description))
    low, high = solid.section.bounds()
    assert all(math.isfinite(value) for value in (*low, *high))
