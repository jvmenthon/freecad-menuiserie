# SPDX-License-Identifier: LGPL-2.1-or-later
"""Copie proposée à l'ouverture de « Répéter » (jv, 2026-12-04) : tant qu'aucune butée n'est
choisie, une copie parallèle à l'original, à 800 mm (réglable), sur l'axe de son épaisseur."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.repeat import (
    DEFAULT_COPY_DISTANCE_MM,
    RepeatAxis,
    RepeatParams,
    SpacingMode,
    opening_line,
    parallel_axis,
    resolve_grid,
)

X, Y, Z = RepeatAxis.X, RepeatAxis.Y, RepeatAxis.Z


@pytest.mark.parametrize(
    ("extents", "axis"),
    [
        ({X: 300.0, Y: 40.0, Z: 22.0}, Z),  # barreau à plat : copie au-dessus
        ({X: 18.0, Y: 500.0, Z: 720.0}, X),  # côté de caisson debout : l'autre côté
        ({X: 600.0, Y: 19.0, Z: 400.0}, Y),
        ({X: 20.0, Y: 20.0, Z: 300.0}, X),  # égalité : X d'abord
        ({X: 50.0, Y: 20.0, Z: 20.0}, Y),  # égalité : Y avant Z
        ({}, X),
        ({X: 18.0, Y: 18.0, Z: 0.0}, Z),  # cote nulle : la plus petite
        ({Z: 10.0}, Z),
    ],
)
def test_axe_de_l_epaisseur(extents: dict[RepeatAxis, float], axis: RepeatAxis) -> None:
    assert parallel_axis(extents) is axis


def test_distance_par_defaut() -> None:
    assert DEFAULT_COPY_DISTANCE_MM == 800.0


@pytest.mark.parametrize(("extent", "distance"), [(22.0, 800.0), (18.0, 450.5), (900.0, 800.0)])
def test_une_copie_a_la_distance_reglee(extent: float, distance: float) -> None:
    """2 éléments sur une longueur, épaisseur déduite : le pas calculé est la distance."""
    line = opening_line(Z, extent, distance)
    assert (line.axis, line.count, line.step, line.span) == (Z, 2, distance, distance + extent)
    params = RepeatParams(spacing=SpacingMode.COUNT_ON_SPAN, grid=(line,))
    grid = resolve_grid(params, {Z: extent})
    ((axis,),) = (grid.axes,)
    assert axis.cells == 2
    assert axis.step == pytest.approx(distance)
    # même pas en « nombre et pas » : changer de mode garde la copie en place
    same = resolve_grid(RepeatParams(spacing=SpacingMode.COUNT_AND_STEP, grid=(line,)), {Z: extent})
    assert same.axes[0].step == pytest.approx(distance)


@pytest.mark.parametrize("distance", [0.0, -5.0])
def test_distance_invalide_refusee(distance: float) -> None:
    line = opening_line(Z, 22.0, distance)
    with pytest.raises(ValueError):
        resolve_grid(RepeatParams(spacing=SpacingMode.COUNT_ON_SPAN, grid=(line,)), {Z: 22.0})
