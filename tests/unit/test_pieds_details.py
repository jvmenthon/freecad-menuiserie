# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pieds de caisson : positions, panneau retourné ou tourné, bornes (audit des tests, lot 4)."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Cylinder, JointError, PlacedBlock
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.feet import NOT_HORIZONTAL, TOO_SMALL, FootParams
from freecad.menuiserie.core.tolerances import TILT_TOLERANCE
from tests.unit.aides_assemblages import block, placed, rotation_z
from tests.unit.aides_biais import product, rotation_x

FOOT = strategy_for(JointKind.FOOT)
WOOD = FootParams(foot_material="wood")
SIZE = (600.0, 500.0, 19.0)
CORNERS = [(50.0, 50.0), (50.0, 450.0), (550.0, 50.0), (550.0, 450.0)]


def cylinders(solids: tuple[object, ...]) -> list[Cylinder]:
    assert all(isinstance(solid, Cylinder) for solid in solids)
    return [solid for solid in solids if isinstance(solid, Cylinder)]


def centers(panel: PlacedBlock, params: FootParams | None = None) -> list[tuple[float, float]]:
    return sorted(FOOT.resolve(panel, panel, params or FootParams()).centers)


def test_pieds_aux_quatre_coins_en_x_et_en_y() -> None:
    assert centers(block(SIZE)) == CORNERS


def test_positions_en_grille_de_trois_colonnes_sur_trois_rangs() -> None:
    grid = centers(block(SIZE), FootParams(columns=3, rows=3))
    assert grid == [(x, y) for x in (50.0, 300.0, 550.0) for y in (50.0, 250.0, 450.0)]


def test_un_seul_pied_au_milieu() -> None:
    assert centers(block(SIZE), FootParams(columns=1, rows=1)) == [(300.0, 250.0)]


def test_une_colonne_deux_rangs() -> None:
    assert centers(block(SIZE), FootParams(columns=1)) == [(300.0, 50.0), (300.0, 450.0)]
    assert centers(block(SIZE), FootParams(rows=1)) == [(50.0, 250.0), (550.0, 250.0)]


def test_distance_au_bord_saisie() -> None:
    values = FOOT.resolve(block(SIZE), block(SIZE), FootParams(edge_distance=100.0))
    assert values.edge_distance == 100.0
    assert sorted(values.centers) == [
        (100.0, 100.0),
        (100.0, 400.0),
        (500.0, 100.0),
        (500.0, 400.0),
    ]


@pytest.mark.parametrize("edge", [250.0, 251.0, 400.0])
def test_distance_au_bord_trop_grande_refusee(edge: float) -> None:
    """Au-delà de la moitié du petit côté, deux pieds se confondent ou sortent du panneau."""
    panel = block(SIZE)
    with pytest.raises(JointError, match=r"Le panneau est trop petit pour 2 x 2 pieds") as error:
        FOOT.plan(panel, panel, FootParams(edge_distance=edge))
    assert error.value.template == TOO_SMALL


def test_embase_qui_deborde_du_panneau_refusee() -> None:
    panel = block(SIZE)
    with pytest.raises(JointError, match=r"embase 50 mm à 20 mm des bords") as error:
        FOOT.plan(panel, panel, FootParams(edge_distance=20.0))  # 20 mm < rayon de l'embase
    assert error.value.template == TOO_SMALL
    assert error.value.params["edge"] == "20"


def test_pieds_trop_nombreux_se_chevauchent() -> None:
    panel = block(SIZE)
    with pytest.raises(JointError, match=r"Le panneau est trop petit pour 12 x 2 pieds"):
        FOOT.plan(panel, panel, FootParams(columns=12))
    FOOT.plan(panel, panel, FootParams(columns=11))  # 50 mm exactement entre deux embases


# --- Panneau retourné ou tourné ---------------------------------------------------------------


def flipped() -> PlacedBlock:
    """Panneau retourné (tourné de 180° autour de X) : son dessous est la face +Z locale."""
    return placed(SIZE, rotation_x(180.0), (0.0, 500.0, 19.0))


def test_panneau_retourne_le_dessous_est_la_face_z_positive() -> None:
    panel = flipped()
    plan = FOOT.plan(panel, panel, WOOD)
    bases = cylinders(plan.inserts)[::2]  # une embase puis une tige par pied
    stems = cylinders(plan.host_cuts)
    assert len(stems) == 4
    for base, stem in zip(bases, stems, strict=True):
        assert (base.axis.value, base.base.z, base.height) == ("+Z", 19.0, 15.0)  # sous la face
        assert (stem.axis.value, stem.base.z, stem.height) == ("-Z", 19.0, 12.0)  # dans le panneau
    assert sorted((s.base.x, s.base.y) for s in stems) == CORNERS


def test_panneau_non_retourne_le_dessous_est_la_face_z_negative() -> None:
    panel = block(SIZE)
    plan = FOOT.plan(panel, panel, WOOD)
    for base in cylinders(plan.inserts)[::2]:
        assert (base.axis.value, base.base.z) == ("-Z", 0.0)
    for stem in cylinders(plan.host_cuts):
        assert (stem.axis.value, stem.base.z) == ("+Z", 0.0)


@pytest.mark.parametrize("degrees", [90.0, 180.0, 37.0])
def test_panneau_tourne_autour_de_z_garde_les_pieds_dans_son_repere(degrees: float) -> None:
    """Les centres sont donnés dans le repère de la pièce : une rotation autour de Z n'y change
    rien (le panneau reste couché)."""
    panel = placed(SIZE, rotation_z(degrees), (100.0, 200.0, 0.0))
    assert centers(panel) == CORNERS
    plan = FOOT.plan(panel, panel, WOOD)
    assert {(s.axis.value, s.base.z) for s in cylinders(plan.host_cuts)} == {("+Z", 0.0)}


def test_panneau_retourne_et_tourne_de_90_degres() -> None:
    rotation = product(rotation_z(90.0), rotation_x(180.0))
    panel = placed(SIZE, rotation, (500.0, 0.0, 19.0))
    plan = FOOT.plan(panel, panel, WOOD)
    assert {(s.axis.value, s.base.z) for s in cylinders(plan.host_cuts)} == {("-Z", 19.0)}
    assert sorted((s.base.x, s.base.y) for s in cylinders(plan.host_cuts)) == CORNERS


# --- Tolérance d'inclinaison --------------------------------------------------------------------


def tilted(degrees: float) -> PlacedBlock:
    return placed(SIZE, rotation_x(degrees), (0.0, 0.0, 0.0))


def test_inclinaison_sous_la_tolerance_acceptee() -> None:
    # |1 - cos(a)| <= TILT_TOLERANCE  <=>  a <= acos(1 - 1e-3) ~ 2,56 degrés
    limit = math.degrees(math.acos(1.0 - TILT_TOLERANCE))
    assert limit == pytest.approx(2.56, abs=0.01)
    panel = tilted(limit - 0.05)
    assert FOOT.resolve(panel, panel, FootParams()).count == 4


def test_inclinaison_au_dela_de_la_tolerance_refusee() -> None:
    limit = math.degrees(math.acos(1.0 - TILT_TOLERANCE))
    panel = tilted(limit + 0.05)
    with pytest.raises(JointError, match=r"Les pieds se posent sous un panneau couché") as error:
        FOOT.resolve(panel, panel, FootParams())
    assert error.value.template == NOT_HORIZONTAL


def test_panneau_dresse_refuse_avec_son_message() -> None:
    panel = placed(SIZE, rotation_x(90.0), (0.0, 0.0, 0.0))
    with pytest.raises(JointError, match=r"face du dessous doit être celle de son épaisseur"):
        FOOT.plan(panel, panel, FootParams())


# --- Refus : messages et paramètres --------------------------------------------------------------


def test_tige_trop_profonde_et_tige_trop_large_dits_en_clair() -> None:
    panel = block(SIZE)
    with pytest.raises(JointError, match=r"Logement de tige de 18 mm trop profond pour un panneau"):
        FOOT.plan(panel, panel, FootParams(hole_depth=18.0, foot_material="wood"))
    FOOT.plan(panel, panel, FootParams(hole_depth=16.0, foot_material="wood"))  # 3 mm restent
    with pytest.raises(JointError, match=r"La tige \(60 mm\) doit être plus fine que l'embase"):
        FOOT.plan(panel, panel, FootParams(stem_diameter=60.0, foot_material="wood"))


def test_pieds_en_plastique_ne_controlent_ni_tige_ni_profondeur() -> None:
    panel = block(SIZE)
    plan = FOOT.plan(panel, panel, FootParams(hole_depth=18.0, stem_diameter=60.0))
    assert not plan.host_cuts and len(plan.inserts) == 4
