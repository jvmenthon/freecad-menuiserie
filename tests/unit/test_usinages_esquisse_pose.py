# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pose de l'esquisse « Sur cette pièce » (ADR 0089, #320) : transformation esquisse → repère local
de la pièce sur les six faces, rotation, ancrages début, centre et fin, passage sans saut de
« Comme dessinée » à « Sur cette pièce » (``fit_to_face``), valeurs persistées de la pose."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import (
    PROPERTY_CHOICES,
    PROPERTY_DEFAULTS,
    Anchor,
    Anchored,
    Face,
    MachiningError,
    SketchCut,
    description_from_values,
    sketch_span,
    values_from_description,
)
from freecad.menuiserie.core.machining.sketch_pose import (
    SketchPlacement,
    fit_to_face,
    sketch_pose,
)
from tests.unit.aides_usinages import PLATE

OVERRUN = 0.01
PART = SketchPlacement.PART


def close(a: Vec3, b: tuple[float, ...]) -> None:
    assert (a.x, a.y, a.z) == pytest.approx(b, abs=1e-9)


def part_cut(face: Face = Face.Z_POS, **fields: object) -> SketchCut:
    return SketchCut(face, placement=PART, **fields)  # type: ignore[arg-type]


# --- description et valeurs persistées ---------------------------------------------------------


def test_pose_par_defaut_comme_dessinee_et_centree() -> None:
    cut = SketchCut()
    assert cut.placement is SketchPlacement.DRAWN
    assert (cut.u, cut.v, cut.rotation) == (Anchored(), Anchored(), 0.0)
    assert Anchored().reference is Anchor.CENTER


def test_valeurs_persistees_de_la_pose_jamais_renommees() -> None:
    assert PROPERTY_CHOICES["SketchPlacement"] == ["drawn", "part"]
    assert PROPERTY_DEFAULTS["SketchPlacement"] == "drawn"  # migration depuis la version 6


def test_aller_retour_des_valeurs_en_mode_part() -> None:
    cut = part_cut(
        Face.X_POS,
        depth=4.0,
        u=Anchored(Anchor.END, 25.0),
        v=Anchored(Anchor.START, 3.0),
        rotation=30.0,
    )
    values = values_from_description(cut)
    assert values["SketchPlacement"] == "part" and values["ShapeRotation"] == 30.0
    assert (values["UReference"], values["UOffset"]) == ("end", 25.0)
    assert (values["VReference"], values["VOffset"]) == ("start", 3.0)
    assert description_from_values({**PROPERTY_DEFAULTS, **values}) == cut


def test_un_usinage_de_la_version_6_se_lit_comme_dessine() -> None:
    values = {**PROPERTY_DEFAULTS, "Family": "sketch", "Face": "Z-"}
    assert description_from_values(values) == SketchCut(Face.Z_NEG)


@pytest.mark.parametrize("rotation", [math.inf, math.nan])
def test_rotation_refusee_si_non_finie(rotation: float) -> None:
    with pytest.raises(MachiningError):
        SketchCut(rotation=rotation)


# --- les six faces ------------------------------------------------------------------------------

# face -> (origine au centre, axe X de l'esquisse, axe Y, axe Z) dans le repère local de la pièce
# (600 x 400 x 18) : X de l'esquisse sur u, Y sur v, Z = X ^ Y.
CENTERED = {
    Face.X_POS: ((600.0 + OVERRUN, 200.0, 9.0), (0, 1, 0), (0, 0, 1), (1, 0, 0)),
    Face.X_NEG: ((-OVERRUN, 200.0, 9.0), (0, 1, 0), (0, 0, 1), (1, 0, 0)),
    Face.Y_POS: ((300.0, 400.0 + OVERRUN, 9.0), (1, 0, 0), (0, 0, 1), (0, -1, 0)),
    Face.Y_NEG: ((300.0, -OVERRUN, 9.0), (1, 0, 0), (0, 0, 1), (0, -1, 0)),
    Face.Z_POS: ((300.0, 200.0, 18.0 + OVERRUN), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
    Face.Z_NEG: ((300.0, 200.0, -OVERRUN), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
}


@pytest.mark.parametrize("face", list(Face))
def test_origine_au_centre_et_axes_sur_u_et_v_de_chaque_face(face: Face) -> None:
    origin, x_axis, y_axis, z_axis = CENTERED[face]
    pose = sketch_pose(PLATE, part_cut(face))
    close(pose.origin, origin)
    close(pose.x_axis, x_axis)
    close(pose.y_axis, y_axis)
    close(pose.z_axis, z_axis)


@pytest.mark.parametrize("face", list(Face))
def test_le_plan_de_depart_est_celui_de_l_extrusion(face: Face) -> None:
    span = sketch_span(PLATE, part_cut(face))
    pose = sketch_pose(PLATE, part_cut(face))
    assert pose.origin.component(span.axis) == pytest.approx(span.plane)
    assert pose.apply(12.0, -7.0).component(span.axis) == pytest.approx(span.plane)


def test_un_point_de_l_esquisse_est_pose_sur_la_face() -> None:
    pose = sketch_pose(PLATE, part_cut(Face.Z_POS))
    close(pose.apply(10.0, -5.0), (310.0, 195.0, 18.0 + OVERRUN))
    pose = sketch_pose(PLATE, part_cut(Face.X_POS))
    close(pose.apply(10.0, -5.0), (600.0 + OVERRUN, 210.0, 4.0))  # X sur la largeur, Y sur z


def test_la_pose_ne_depend_pas_du_plan_de_l_esquisse_mais_de_la_taille_de_la_piece() -> None:
    short = sketch_pose(PLATE, part_cut())
    long = sketch_pose(type(PLATE)(1000.0, 400.0, 18.0), part_cut())
    close(short.origin, (300.0, 200.0, 18.0 + OVERRUN))
    close(long.origin, (500.0, 200.0, 18.0 + OVERRUN))  # reste centrée quand la pièce s'allonge


# --- ancrages et décalages ------------------------------------------------------------------------


def test_ancrage_debut_centre_et_fin_avec_decalage() -> None:
    start = sketch_pose(PLATE, part_cut(u=Anchored(Anchor.START, 40.0), v=Anchored(Anchor.START)))
    close(start.origin, (40.0, 0.0, 18.0 + OVERRUN))
    end = sketch_pose(PLATE, part_cut(u=Anchored(Anchor.END, 40.0), v=Anchored(Anchor.END, 10.0)))
    close(end.origin, (560.0, 390.0, 18.0 + OVERRUN))  # décalage vers l'intérieur
    centre = sketch_pose(PLATE, part_cut(u=Anchored(Anchor.CENTER, -25.0)))
    close(centre.origin, (275.0, 200.0, 18.0 + OVERRUN))


@pytest.mark.parametrize("length", [600.0, 800.0, 1000.0])
def test_fin_garde_la_meme_distance_au_bout_quand_la_piece_s_allonge(length: float) -> None:
    pose = sketch_pose(type(PLATE)(length, 400.0, 18.0), part_cut(u=Anchored(Anchor.END, 50.0)))
    assert pose.origin.x == pytest.approx(length - 50.0)


# --- rotation -----------------------------------------------------------------------------------


def test_rotation_tourne_le_dessin_autour_de_son_origine_dans_la_face() -> None:
    pose = sketch_pose(PLATE, part_cut(rotation=90.0))
    close(pose.x_axis, (0, 1, 0))
    close(pose.y_axis, (-1, 0, 0))
    close(pose.z_axis, (0, 0, 1))
    close(pose.apply(10.0, 0.0), (300.0, 210.0, 18.0 + OVERRUN))


def test_rotation_sur_une_face_laterale_tourne_dans_le_plan_u_v() -> None:
    pose = sketch_pose(PLATE, part_cut(Face.Y_POS, rotation=90.0))  # u = X, v = Z
    close(pose.x_axis, (0, 0, 1))
    close(pose.y_axis, (-1, 0, 0))


@pytest.mark.parametrize("face", list(Face))
@pytest.mark.parametrize("rotation", [0.0, 37.0, 90.0, 180.0, -120.0])
def test_la_pose_est_une_rotation_propre(face: Face, rotation: float) -> None:
    pose = sketch_pose(PLATE, part_cut(face, rotation=rotation))
    axes = (pose.x_axis, pose.y_axis, pose.z_axis)
    for index, axis in enumerate(axes):
        assert math.sqrt(axis.x**2 + axis.y**2 + axis.z**2) == pytest.approx(1.0)
        other = axes[(index + 1) % 3]
        assert axis.x * other.x + axis.y * other.y + axis.z * other.z == pytest.approx(0.0)
    cross = Vec3(
        pose.x_axis.y * pose.y_axis.z - pose.x_axis.z * pose.y_axis.y,
        pose.x_axis.z * pose.y_axis.x - pose.x_axis.x * pose.y_axis.z,
        pose.x_axis.x * pose.y_axis.y - pose.x_axis.y * pose.y_axis.x,
    )
    close(cross, (pose.z_axis.x, pose.z_axis.y, pose.z_axis.z))  # jamais de miroir


@pytest.mark.parametrize("face", list(Face))
def test_les_douze_reels_donnent_la_matrice_de_la_pose(face: Face) -> None:
    pose = sketch_pose(PLATE, part_cut(face, rotation=25.0, u=Anchored(Anchor.START, 11.0)))
    rows = pose.rows()
    assert len(rows) == 12
    for x, y in ((0.0, 0.0), (3.0, 0.0), (0.0, 4.0), (5.0, -6.0)):
        moved = tuple(rows[4 * r] * x + rows[4 * r + 1] * y + rows[4 * r + 3] for r in range(3))
        close(pose.apply(x, y), moved)


# --- passage sans saut : fit_to_face ------------------------------------------------------------


@pytest.mark.parametrize("face", list(Face))
@pytest.mark.parametrize("rotation", [0.0, 30.0, 90.0, 180.0, -45.0])
def test_la_position_deduite_reproduit_la_pose(face: Face, rotation: float) -> None:
    pose = sketch_pose(
        PLATE,
        part_cut(
            face,
            u=Anchored(Anchor.START, 120.0),
            v=Anchored(Anchor.START, 7.0),
            rotation=rotation,
        ),
    )
    fit = fit_to_face(PLATE, face, pose.origin, pose.x_axis, pose.y_axis)
    assert fit.u == Anchored(Anchor.START, 120.0) and fit.v == Anchored(Anchor.START, 7.0)
    assert fit.rotation == pytest.approx(rotation)
    assert not fit.mirrored
    again = sketch_pose(PLATE, part_cut(face, u=fit.u, v=fit.v, rotation=fit.rotation))
    for x, y in ((0.0, 0.0), (10.0, 0.0), (0.0, 10.0), (-3.0, 8.0)):
        expected = pose.apply(x, y)
        close(again.apply(x, y), (expected.x, expected.y, expected.z))


def test_esquisse_posee_comme_dessinee_sur_le_parement() -> None:
    fit = fit_to_face(PLATE, Face.Z_POS, Vec3(100.0, 50.0, 18.0), Vec3(1, 0, 0), Vec3(0, 1, 0))
    assert (fit.u, fit.v, fit.rotation, fit.mirrored) == (
        Anchored(Anchor.START, 100.0),
        Anchored(Anchor.START, 50.0),
        0.0,
        False,
    )


def test_esquisse_tournee_donne_sa_rotation_normalisee() -> None:
    angle = math.radians(270.0)
    x_axis = Vec3(math.cos(angle), math.sin(angle), 0.0)
    y_axis = Vec3(-math.sin(angle), math.cos(angle), 0.0)
    fit = fit_to_face(PLATE, Face.Z_POS, Vec3(0.0, 0.0, 18.0), x_axis, y_axis)
    assert fit.rotation == pytest.approx(-90.0)


def test_esquisse_vue_de_l_autre_cote_est_en_miroir() -> None:
    """Retournée autour de X (Y vers le bas, normale vers -Z) : sur Z+ son dessin est en miroir ;
    l'origine et le sens de X sont gardés."""
    fit = fit_to_face(PLATE, Face.Z_POS, Vec3(10.0, 20.0, 0.0), Vec3(1, 0, 0), Vec3(0, -1, 0))
    assert fit.mirrored and fit.rotation == 0.0
    assert (fit.u.offset, fit.v.offset) == (10.0, 20.0)


def test_axe_x_perpendiculaire_a_la_face_donne_une_rotation_nulle() -> None:
    fit = fit_to_face(PLATE, Face.Z_POS, Vec3(0.0, 0.0, 0.0), Vec3(0, 0, 1), Vec3(0, 1, 0))
    assert fit.rotation == 0.0


def test_origine_trop_loin_de_la_face_est_refusee() -> None:
    with pytest.raises(MachiningError):
        fit_to_face(PLATE, Face.Z_POS, Vec3(50_000.0, 0.0, 0.0), Vec3(1, 0, 0), Vec3(0, 1, 0))
