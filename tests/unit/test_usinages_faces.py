# SPDX-License-Identifier: LGPL-2.1-or-later
"""Faces du repère local d'une pièce et cotes ancrées (spécification § 5, lot U-a)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.geometry import Axis, Vec3
from freecad.menuiserie.core.machining import (
    FACE_FRAMES,
    Anchor,
    Anchored,
    Face,
    MachiningError,
    PartSize,
    face_frame,
)
from tests.unit.aides_usinages import PLATE

# face → (axes u et v, étendue sur u et v, profondeur traversante, entrée dans la matière)
FACES = [
    (Face.X_POS, "YZ", (400.0, 18.0), 600.0, Axis.X_NEG),
    (Face.X_NEG, "YZ", (400.0, 18.0), 600.0, Axis.X_POS),
    (Face.Y_POS, "XZ", (600.0, 18.0), 400.0, Axis.Y_NEG),
    (Face.Y_NEG, "XZ", (600.0, 18.0), 400.0, Axis.Y_POS),
    (Face.Z_POS, "XY", (600.0, 400.0), 18.0, Axis.Z_NEG),
    (Face.Z_NEG, "XY", (600.0, 400.0), 18.0, Axis.Z_POS),
]


def test_les_six_codes_sont_ceux_du_repere_local() -> None:
    assert [face.value for face in Face] == ["X+", "X-", "Y+", "Y-", "Z+", "Z-"]
    assert set(FACE_FRAMES) == set(Face)


@pytest.mark.parametrize(("face", "axes", "extents", "through", "inward"), FACES)
def test_axes_etendue_profondeur_et_entree(
    face: Face, axes: str, extents: tuple[float, float], through: float, inward: Axis
) -> None:
    frame = face_frame(face)
    assert "XYZ"[frame.u] + "XYZ"[frame.v] == axes
    assert frame.extent(PLATE) == extents
    assert frame.through(PLATE) == through
    assert frame.inward is inward


@pytest.mark.parametrize(
    ("face", "origin"),
    [
        (Face.X_POS, Vec3(600.0, 100.0, 5.0)),
        (Face.X_NEG, Vec3(0.0, 100.0, 5.0)),
        (Face.Y_POS, Vec3(100.0, 400.0, 5.0)),
        (Face.Y_NEG, Vec3(100.0, 0.0, 5.0)),
        (Face.Z_POS, Vec3(100.0, 5.0, 18.0)),
        (Face.Z_NEG, Vec3(100.0, 5.0, 0.0)),
    ],
)
def test_point_sur_la_face(face: Face, origin: Vec3) -> None:
    assert face_frame(face).point(PLATE, 100.0, 5.0) == origin


def test_la_profondeur_entre_dans_la_matiere() -> None:
    top = face_frame(Face.Z_POS).point(PLATE, 10.0, 20.0, 4.0)
    bottom = face_frame(Face.Z_NEG).point(PLATE, 10.0, 20.0, 4.0)
    end = face_frame(Face.X_POS).point(PLATE, 10.0, 20.0, 100.0)
    assert (top.z, bottom.z, end.x) == (14.0, 4.0, 500.0)
    assert face_frame(Face.Z_POS).point(PLATE, 0.0, 0.0, -0.01).z == pytest.approx(18.01)


def test_u_et_v_gardent_le_sens_positif_des_axes_locaux() -> None:
    top, bottom = face_frame(Face.Z_POS), face_frame(Face.Z_NEG)
    assert (top.u, top.v) == (bottom.u, bottom.v)
    assert top.point(PLATE, 7.0, 9.0).x == bottom.point(PLATE, 7.0, 9.0).x == 7.0


@pytest.mark.parametrize(
    "size", [(0.0, 10.0, 10.0), (10.0, -1.0, 10.0), (10.0, 10.0, float("nan"))]
)
def test_cotes_de_piece_invalides(size: tuple[float, float, float]) -> None:
    with pytest.raises(MachiningError, match="cotes de la pièce"):
        PartSize(*size)


@pytest.mark.parametrize(
    ("anchor", "expected"),
    [
        (Anchored(Anchor.START, 10.0), 10.0),
        (Anchored(Anchor.END, 10.0), 590.0),
        (Anchored(Anchor.CENTER, 10.0), 310.0),
        (Anchored(Anchor.CENTER, -10.0), 290.0),
        (Anchored(Anchor.CENTER), 300.0),
        (Anchored(Anchor.END), 600.0),
    ],
)
def test_cote_ancree(anchor: Anchored, expected: float) -> None:
    assert anchor.resolve(600.0) == expected


def test_la_cote_en_fin_suit_l_allongement_de_la_piece() -> None:
    anchor = Anchored(Anchor.END, 50.0)
    assert anchor.resolve(600.0) == 550.0
    assert anchor.resolve(800.0) == 750.0
    assert Anchored(Anchor.CENTER).resolve(800.0) == 400.0


def test_valeurs_d_ancrage_stables() -> None:
    assert [anchor.value for anchor in Anchor] == ["start", "center", "end"]


def test_decalage_non_fini_refuse() -> None:
    with pytest.raises(MachiningError):
        Anchored(Anchor.START, float("inf"))
