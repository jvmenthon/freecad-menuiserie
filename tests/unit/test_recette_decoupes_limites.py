# SPDX-License-Identifier: LGPL-2.1-or-later
"""Recette de la PR #300 (issue #292) : valeurs limites de la spec « Découpes et perçages »
(§ 5 ter contour, § U-i empreinte) et lecture locale des pixels (``LocalPixels``), cas non
couverts ailleurs."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ContourCut,
    ContourPoint,
    Face,
    MachiningError,
    PartSize,
    check_contour,
)
from freecad.menuiserie.core.machining._errors import (
    CONTOUR_INVALID,
    DEPTH_NEGATIVE,
    POINTS_COUNT,
    RADIUS_TOO_SMALL,
)
from freecad.menuiserie.core.machining._footprint import (
    MAX_GAP_MM,
    MAX_THROUGH_PARTS,
    Footprint,
    check_through_count,
)
from freecad.menuiserie.core.machining._local_pixels import LocalPixels
from tests.unit.aides_usinages import refused

SIZE = PartSize(200.0, 100.0, 18.0)


def _at(u: float, v: float, radius: float = 0.0) -> ContourPoint:
    start = Anchor.START
    return ContourPoint(Anchored(start, u), Anchored(start, v), radius)


def _circle(count: int) -> ContourCut:
    """Polygone convexe de ``count`` sommets inscrit dans la face."""
    points = tuple(
        _at(
            100.0 + 90.0 * math.cos(2 * math.pi * k / count),
            50.0 + 45.0 * math.sin(2 * math.pi * k / count),
        )
        for k in range(count)
    )
    return ContourCut(points)


# --- Contour ------------------------------------------------------------------------------------


@pytest.mark.parametrize("count", [3, 4, 64])
def test_contour_nombre_de_points_permis(count: int) -> None:
    assert len(_circle(count).points) == count
    check_contour(_circle(count), SIZE)


@pytest.mark.parametrize("count", [0, 1, 2, 65])
def test_contour_nombre_de_points_refuse(count: int) -> None:
    points = tuple(_at(float(k), float(k % 7)) for k in range(count))
    with refused(POINTS_COUNT):
        ContourCut(points)


@pytest.mark.parametrize("face", [Face.X_POS, Face.X_NEG, Face.Y_POS, Face.Y_NEG])
def test_contour_refuse_les_petites_faces(face: Face) -> None:
    with pytest.raises(MachiningError):
        ContourCut(face=face)


def test_contour_face_inferieure_permise() -> None:
    check_contour(ContourCut(face=Face.Z_NEG), SIZE)


def test_contour_tolerance_d_un_micron_sur_le_bord() -> None:
    inside = ContourCut((_at(0, 0), _at(200.0 + 1e-7, 0), _at(100, 100)))
    check_contour(inside, SIZE)
    outside = ContourCut((_at(0, 0), _at(200.0 + 1e-3, 0), _at(100, 100)))
    with pytest.raises(MachiningError):
        check_contour(outside, SIZE)


def test_contour_points_alignes_ou_confondus_refuses() -> None:
    with pytest.raises(MachiningError):
        check_contour(ContourCut((_at(0, 0), _at(50, 0), _at(100, 0))), SIZE)
    with pytest.raises(MachiningError):
        check_contour(ContourCut((_at(0, 0), _at(0, 0), _at(100, 50))), SIZE)


def test_contour_en_papillon_refuse_avec_son_message() -> None:
    bowtie = ContourCut((_at(0, 0), _at(100, 100), _at(100, 0), _at(0, 100)))
    with refused(CONTOUR_INVALID):
        check_contour(bowtie, SIZE)


@pytest.mark.parametrize("radius", [-5.0, 0.05, 0.0999])
def test_contour_rayon_trop_petit_ou_negatif(radius: float) -> None:
    with refused(RADIUS_TOO_SMALL):
        _at(0, 0, radius)


@pytest.mark.parametrize("radius", [math.nan, math.inf, -math.inf])
def test_contour_rayon_non_fini(radius: float) -> None:
    with pytest.raises(MachiningError):
        _at(0, 0, radius)


def test_contour_cote_non_finie_refusee() -> None:
    with pytest.raises(MachiningError):
        check_contour(ContourCut((_at(0, 0), _at(math.nan, 0), _at(100, 100))), SIZE)


@pytest.mark.parametrize("size", [(0, 1, 1), (-1, 1, 1), (1, math.nan, 1), (1, 1, math.inf)])
def test_cotes_de_piece_invalides(size: tuple[float, float, float]) -> None:
    with pytest.raises(MachiningError):
        PartSize(*size)


# --- Empreinte ----------------------------------------------------------------------------------


@pytest.mark.parametrize("gap", [0.0, 0.5, MAX_GAP_MM])
def test_empreinte_jeu_permis(gap: float) -> None:
    assert Footprint(gap=gap).gap == gap


@pytest.mark.parametrize("gap", [-0.001, MAX_GAP_MM + 0.001, math.nan, math.inf])
def test_empreinte_jeu_refuse(gap: float) -> None:
    with pytest.raises(MachiningError):
        Footprint(gap=gap)


@pytest.mark.parametrize("depth", [-0.001, -1e9, math.nan, -math.inf])
def test_empreinte_profondeur_refusee(depth: float) -> None:
    with pytest.raises(MachiningError):
        Footprint(depth=depth)


def test_empreinte_profondeur_negative_a_son_message() -> None:
    with refused(DEPTH_NEGATIVE):
        Footprint(depth=-1.0)


def test_empreinte_tres_profonde_permise() -> None:
    assert Footprint(depth=1e9).depth == 1e9


@pytest.mark.parametrize("count", [1, 2, MAX_THROUGH_PARTS])
def test_empreinte_nombre_de_pieces_permis(count: int) -> None:
    check_through_count(count)


@pytest.mark.parametrize("count", [-1, 0, MAX_THROUGH_PARTS + 1])
def test_empreinte_nombre_de_pieces_refuse(count: int) -> None:
    with pytest.raises(MachiningError):
        check_through_count(count)


# --- Lecture locale des pixels ------------------------------------------------------------------


class _Plane:
    """Face vue de face : ``mm_per_px`` mm par pixel, v vers le haut."""

    def __init__(self, mm_per_px: float = 0.5) -> None:
        self.scale = mm_per_px

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel[0] * self.scale, pixel[1] * self.scale


class _Edge:
    """Face vue de chant : tous les pixels donnent le même point."""

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return 10.0, pixel[1] * 0.0


class _Blind:
    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return None


class _Nan:
    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return math.nan, math.nan


def test_pixels_locaux_ecart_exact() -> None:
    local = LocalPixels(_Plane(0.5), (100.0, 200.0))
    assert local.at == (50.0, 100.0)
    offset = local.offset((53.0, 98.0))
    assert offset == pytest.approx((6.0, -4.0))
    assert local.distance((53.0, 98.0)) == pytest.approx(math.hypot(6.0, 4.0))
    assert local.within((53.0, 98.0), 6.0, 4.0)
    assert not local.within((53.0, 98.0), 5.9, 4.0)


@pytest.mark.parametrize("mm_per_px", [1e-6, 1e-3, 1.0, 1e3, 1e6])
def test_pixels_locaux_justes_a_tout_zoom(mm_per_px: float) -> None:
    local = LocalPixels(_Plane(mm_per_px), (10.0, 10.0))
    at = local.at
    assert at is not None
    probe = (at[0] + 5 * mm_per_px, at[1] - 3 * mm_per_px)
    assert local.offset(probe) == pytest.approx((5.0, -3.0), rel=1e-6)


@pytest.mark.parametrize("screen", [_Edge(), _Blind(), _Nan()])
def test_pixels_locaux_sans_lecture(screen: object) -> None:
    local = LocalPixels(screen, (5.0, 5.0))  # type: ignore[arg-type]
    assert local.offset((0.0, 0.0)) is None
    assert local.distance((0.0, 0.0)) == math.inf
    assert not local.within((0.0, 0.0), 1e9, 1e9)


def test_pixels_locaux_pas_de_lecture_sur_le_curseur_seul() -> None:
    class _Half:
        def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
            return None if pixel[1] > 5.0 else (pixel[0], pixel[1])

    local = LocalPixels(_Half(), (0.0, 5.0))
    assert local.at is not None
    assert local.offset((0.0, 0.0)) is None
