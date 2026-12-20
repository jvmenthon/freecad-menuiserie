# SPDX-License-Identifier: LGPL-2.1-or-later
"""Coulisses de tiroir : trous, axes, côtés, réglages et refus (audit des tests, lot 4)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.geometry import Box, Cylinder, JointError, PlacedBlock
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.slides import (
    HOLE_TOO_DEEP,
    TOO_LONG,
    TOO_LOW,
    TOO_SHORT,
    SlideParams,
)
from tests.unit.aides_assemblages import block, placed, rotation_y, rotation_z
from tests.unit.aides_biais import rotation_x

SLIDE = strategy_for(JointKind.DRAWER_SLIDE)
GAP = 12.7


def sides(
    gap: float = GAP, guest_length: float = 450.0, guest_thickness: float = 16.0
) -> tuple[PlacedBlock, PlacedBlock]:
    """Côté de caisson 500 x 300 x 19 et côté de tiroir ``guest_length`` x 150 x ``guest_thickness``
    au-dessus (z), séparés de ``gap`` : recouvrement de 450 x 150 mm."""
    host = block((500.0, 300.0, 19.0))
    return host, block((guest_length, 150.0, guest_thickness), (0.0, 50.0, 19.0 + gap))


def cylinders(solids: tuple[object, ...]) -> list[Cylinder]:
    assert all(isinstance(solid, Cylinder) for solid in solids)
    return [solid for solid in solids if isinstance(solid, Cylinder)]


def one_box(solids: tuple[object, ...]) -> Box:
    (body,) = solids
    assert isinstance(body, Box)
    return body


def assert_cylinder(
    hole: Cylinder, base: tuple[float, float, float], axis: str, radius: float, height: float
) -> None:
    assert (hole.base.x, hole.base.y, hole.base.z) == pytest.approx(base)
    assert (hole.axis.value, hole.radius, hole.height) == (axis, radius, height)


# --- Trous : positions, axes, diamètres, profondeurs --------------------------------------------


def test_trous_du_cote_du_caisson_et_avant_trous_du_tiroir() -> None:
    """Trois trous au pas de 32 (37, 197, 357), à mi-hauteur du recouvrement (y = 125) : Ø 5 x 12
    dans le caisson depuis sa face, avant-trous Ø 3 x 8 dans le tiroir (repère de l'invitée)."""
    host, guest = sides()
    plan = SLIDE.plan(host, guest, SlideParams())
    host_holes, guest_holes = cylinders(plan.host_cuts), cylinders(plan.guest_cuts)
    assert len(host_holes) == len(guest_holes) == 3
    for hole, x in zip(host_holes, (37.0, 197.0, 357.0), strict=True):
        assert_cylinder(hole, (x, 125.0, 19.0), "-Z", 2.5, 12.0)  # dans le côté, vers le bas
    for hole, x in zip(guest_holes, (37.0, 197.0, 357.0), strict=True):
        assert_cylinder(hole, (x, 75.0, 0.0), "+Z", 1.5, 8.0)  # depuis la face du côté du tiroir


def test_diametre_et_profondeur_des_trous_saisis() -> None:
    host, guest = sides()
    params = SlideParams(hole_diameter=6.0, hole_depth=10.0)
    plan = SLIDE.plan(host, guest, params)
    assert {(h.radius, h.height) for h in cylinders(plan.host_cuts)} == {(3.0, 10.0)}
    assert {(h.radius, h.height) for h in cylinders(plan.guest_cuts)} == {(1.5, 8.0)}  # pilote fixe


@pytest.mark.parametrize(
    ("count", "positions"),
    [
        (0, (37.0, 197.0, 357.0)),  # automatique : trois trous
        (2, (37.0, 389.0)),
        (3, (37.0, 197.0, 357.0)),
        (4, (37.0, 133.0, 229.0, 325.0)),
    ],
)
def test_nombre_de_trous(count: int, positions: tuple[float, ...]) -> None:
    host, guest = sides()
    values = SLIDE.resolve(host, guest, SlideParams(hole_count=count))
    assert values.hole_count == len(positions) and values.hole_positions == positions
    plan = SLIDE.plan(host, guest, SlideParams(hole_count=count))
    assert [h.base.x for h in cylinders(plan.host_cuts)] == list(positions)


def test_decalage_en_hauteur_deplace_les_trous_et_la_coulisse() -> None:
    host, guest = sides()
    plan = SLIDE.plan(host, guest, SlideParams(height_offset=10.0))
    assert {h.base.y for h in cylinders(plan.host_cuts)} == {135.0}
    assert {h.base.y for h in cylinders(plan.guest_cuts)} == {85.0}  # repère de l'invitée : -50
    body = one_box(plan.inserts)
    assert (body.lo(1), body.hi(1)) == pytest.approx((112.5, 157.5))


@pytest.mark.parametrize("offset", [52.5, -52.5])
def test_decalage_en_hauteur_jusqu_au_bord_du_recouvrement(offset: float) -> None:
    host, guest = sides()
    body = one_box(SLIDE.plan(host, guest, SlideParams(height_offset=offset)).inserts)
    assert (body.lo(1), body.hi(1)) == pytest.approx((50.0, 95.0) if offset < 0 else (155.0, 200.0))


@pytest.mark.parametrize("offset", [52.6, -52.6])
def test_decalage_en_hauteur_hors_du_recouvrement_refuse(offset: float) -> None:
    host, guest = sides()
    with pytest.raises(JointError, match=r"elle sort des côtés") as error:
        SLIDE.plan(host, guest, SlideParams(height_offset=offset))
    assert error.value.template == TOO_LOW
    assert error.value.params == {"height": "45", "overlap": "150"}


# --- Sens (reversed), retrait de l'avant ---------------------------------------------------------


def test_coulisse_inversee_compte_les_trous_depuis_le_bout_oppose() -> None:
    host, guest = sides()
    plan = SLIDE.plan(host, guest, SlideParams(reversed=True))
    assert [h.base.x for h in cylinders(plan.host_cuts)] == [413.0, 253.0, 93.0]
    body = one_box(plan.inserts)
    assert (body.lo(0), body.hi(0)) == (0.0, 450.0)


def test_retrait_de_l_avant_deplace_les_trous_et_raccourcit_la_coulisse() -> None:
    host, guest = sides()
    straight = SlideParams(front_setback=50.0)  # 450 - 50 : coulisse de 400
    values = SLIDE.resolve(host, guest, straight)
    assert values.length == 400.0
    plan = SLIDE.plan(host, guest, straight)
    body = one_box(plan.inserts)
    assert (body.lo(0), body.hi(0)) == (50.0, 450.0)
    assert [h.base.x for h in cylinders(plan.host_cuts)] == [87.0, 247.0, 407.0]
    back = SLIDE.plan(host, guest, SlideParams(front_setback=50.0, reversed=True))
    body = one_box(back.inserts)
    assert (body.lo(0), body.hi(0)) == (0.0, 400.0)
    assert [h.base.x for h in cylinders(back.host_cuts)] == [363.0, 203.0, 43.0]


# --- Invité en dessous, normales X et Y ---------------------------------------------------------


def test_invitee_en_dessous_du_cote_du_caisson() -> None:
    host = block((500.0, 300.0, 19.0), (0.0, 0.0, 0.0))
    guest = block((450.0, 150.0, 16.0), (0.0, 50.0, -GAP - 16.0))
    values = SLIDE.resolve(host, guest, SlideParams())
    assert values.direction.value == "-Z" and values.gap == pytest.approx(GAP)
    plan = SLIDE.plan(host, guest, SlideParams())
    for hole in cylinders(plan.host_cuts):
        assert_cylinder(hole, (hole.base.x, 125.0, 0.0), "+Z", 2.5, 12.0)  # depuis la face du bas
    for hole in cylinders(plan.guest_cuts):
        assert_cylinder(hole, (hole.base.x, 75.0, 16.0), "-Z", 1.5, 8.0)  # face haute du tiroir
    body = one_box(plan.inserts)
    assert (body.lo(2), body.hi(2)) == pytest.approx((-12.7, 0.0))  # collée au côté du caisson


def test_cotes_face_a_face_selon_y() -> None:
    """Côté de tiroir contre le chant (y = 300) du côté de caisson : la coulisse est de 15 mm de
    haut (le recouvrement en z n'est que de 15 mm)."""
    host = block((500.0, 300.0, 19.0))
    guest = placed((450.0, 150.0, 16.0), rotation_x(90.0), (0.0, 300.0 + GAP + 16.0, 2.0))
    params = SlideParams(slide_height=15.0)
    values = SLIDE.resolve(host, guest, params)
    assert values.direction.value == "+Y" and values.gap == pytest.approx(GAP)
    plan = SLIDE.plan(host, guest, params)
    for hole in cylinders(plan.host_cuts):
        assert_cylinder(hole, (hole.base.x, 300.0, 10.5), "-Y", 2.5, 12.0)
    assert [h.base.x for h in cylinders(plan.host_cuts)] == [37.0, 197.0, 357.0]
    body = one_box(plan.inserts)
    assert (body.lo(1), body.hi(1)) == pytest.approx((300.0, 312.7))
    assert (body.lo(2), body.hi(2)) == pytest.approx((3.0, 18.0))  # recouvrement 2..19


def test_cotes_face_a_face_selon_x() -> None:
    """Côté de tiroir au-delà du bout (x = 500) : la coulisse file selon Y, sur 300 mm."""
    host = block((500.0, 300.0, 19.0))
    guest = placed((19.0, 300.0, 16.0), rotation_y(-90.0), (500.0 + GAP + 16.0, 0.0, 0.0))
    params = SlideParams(slide_height=15.0)
    values = SLIDE.resolve(host, guest, params)
    assert values.direction.value == "+X" and values.length == 300.0
    plan = SLIDE.plan(host, guest, params)
    assert [h.base.y for h in cylinders(plan.host_cuts)] == [37.0, 133.0, 229.0]
    for hole in cylinders(plan.host_cuts):
        assert_cylinder(hole, (500.0, hole.base.y, 9.5), "-X", 2.5, 12.0)
    body = one_box(plan.inserts)
    assert (body.lo(0), body.hi(0)) == pytest.approx((500.0, 512.7))


# --- Refus ----------------------------------------------------------------------------------------


def test_recouvrement_de_moins_de_250_mm_refuse() -> None:
    host, guest = sides(guest_length=240.0)
    with pytest.raises(JointError, match=r"se recouvrent sur 240 mm : aucune coulisse") as error:
        SLIDE.plan(host, guest, SlideParams())
    assert error.value.template == TOO_SHORT
    host, guest = sides(guest_length=250.0)
    assert SLIDE.resolve(host, guest, SlideParams()).length == 250.0  # la plus courte du commerce


def test_longueur_saisie_trop_longue_pour_le_retrait() -> None:
    host, guest = sides()
    params = SlideParams(length=400.0, front_setback=100.0)
    with pytest.raises(JointError, match=r"Coulisse de 400 mm trop longue pour 450 mm") as error:
        SLIDE.plan(host, guest, params)
    assert error.value.template == TOO_LONG
    assert error.value.params == {"length": "400", "overlap": "450", "setback": "100"}


def test_retrait_trop_grand_pour_la_plus_petite_coulisse_refuse() -> None:
    host, guest = sides()
    with pytest.raises(JointError, match=r"se recouvrent sur 450 mm") as error:
        SLIDE.plan(host, guest, SlideParams(front_setback=201.0))  # 249 mm de place
    assert error.value.template == TOO_SHORT


def test_trou_trop_profond_dans_le_cote_du_caisson() -> None:
    host, guest = sides()
    SLIDE.plan(host, guest, SlideParams(hole_depth=16.0))  # 3 mm de matière restent
    with pytest.raises(
        JointError, match=r"Avant-trou de 17 mm trop profond pour un côté de 19"
    ) as e:
        SLIDE.plan(host, guest, SlideParams(hole_depth=17.0))
    assert e.value.template == HOLE_TOO_DEEP
    assert e.value.params == {"depth": "17", "thickness": "19", "bottom": "3"}


def test_avant_trou_trop_profond_dans_un_cote_de_tiroir_mince() -> None:
    host, guest = sides(guest_thickness=10.0)  # 8 mm de pilote : il faudrait 11 mm
    with pytest.raises(
        JointError, match=r"Avant-trou de 8 mm trop profond pour un côté de 10"
    ) as e:
        SLIDE.plan(host, guest, SlideParams())
    assert e.value.template == HOLE_TOO_DEEP
    SLIDE.plan(host, sides(guest_thickness=11.0)[1], SlideParams())  # 3 mm de matière restent


def test_cotes_pas_d_equerre_refuses() -> None:
    host, _ = sides()
    tilted = placed((450.0, 150.0, 16.0), rotation_z(20.0), (0.0, 50.0, 19.0 + GAP))
    with pytest.raises(JointError, match=r"équerre"):
        SLIDE.plan(host, tilted, SlideParams())
