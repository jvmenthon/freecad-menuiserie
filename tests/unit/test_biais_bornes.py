# SPDX-License-Identifier: LGPL-2.1-or-later
"""Borne d'obliquité de 70 degrés et refus d'équerre des assemblages en biais (audit, lot 2)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core._oblique_contact import TOO_OBLIQUE
from freecad.menuiserie.core.geometry import JointError, PlacedBlock
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._base import SQUARE_ONLY
from freecad.menuiserie.core.joints._dovetail_oblique import TAIL_WITHOUT_MATERIAL
from freecad.menuiserie.core.joints._dowels_oblique import OFF_HOST_FACE_TILTED
from freecad.menuiserie.core.joints._miter_oblique import MITER_TOO_OBLIQUE
from freecad.menuiserie.core.joints.dovetail import DovetailParams
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.half_lap import HALF_LAP_TOO_OBLIQUE, HalfLapParams
from freecad.menuiserie.core.joints.miter import MiterParams
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.slots import SlotParams
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from tests.unit.aides_assemblages import block, placed, rotation_y, rotation_z
from tests.unit.aides_biais import (
    miter_frame,
    product,
    rotation_x,
    stile_block,
    tilted_rail,
)

TENON = strategy_for(JointKind.MORTISE_TENON)
TONGUE = strategy_for(JointKind.TONGUE_GROOVE)
DOWELS = strategy_for(JointKind.DOWELS)
DOVETAIL = strategy_for(JointKind.DOVETAIL)
HALF_LAP = strategy_for(JointKind.HALF_LAP)
MITER = strategy_for(JointKind.MITER)
LOOSE_TENON = strategy_for(JointKind.LOOSE_TENON)
BISCUIT = strategy_for(JointKind.BISCUIT)

TOO_OBLIQUE_TEXT = r"font un angle de 71\.0° ; l'atelier accepte au plus 70° pour un assemblage"
SIZE = (400.0, 150.0, 18.0)


def dovetail_leaning(degrees: float) -> tuple[PlacedBlock, PlacedBlock]:
    """Planche à plat et planche debout penchée de ``degrees``, son bout à cheval sur la face.
    Ces pièces se chevauchent à tout angle : elles ne servent qu'à vérifier que la borne
    d'obliquité est contrôlée avant la géométrie."""
    drop = 75.0 * math.sin(math.radians(degrees))
    guest = placed(SIZE, product(rotation_x(degrees), rotation_y(-90.0)), (18.0, 0.0, 18.0 - drop))
    return block(SIZE), guest


# --- Tenon-mortaise, rainure-languette : borne de l'angle de contact --------------------------


@pytest.mark.parametrize("sign", [1.0, -1.0], ids=["+", "-"])
@pytest.mark.parametrize(
    ("strategy", "params"),
    [(TENON, MortiseTenonParams()), (TONGUE, TongueGrooveParams())],
    ids=["tenon-mortaise", "rainure-languette"],
)
def test_70_degres_acceptes_et_71_refuses(strategy: Any, params: Any, sign: float) -> None:
    host = stile_block()
    plan = strategy.plan(host, tilted_rail(70.0 * sign), params)
    assert len(plan.guest_bevels) == 1
    assert plan.guest_bevels[0].saw_angles()[0] == pytest.approx(70.0, abs=1e-6)
    with pytest.raises(JointError, match=TOO_OBLIQUE_TEXT) as error:
        strategy.plan(host, tilted_rail(71.0 * sign), params)
    assert error.value.template == TOO_OBLIQUE
    assert error.value.params == {"angle": "71.0", "maximum": "70"}


def test_borne_de_70_degres_sur_resolve_comme_sur_plan() -> None:
    with pytest.raises(JointError, match=TOO_OBLIQUE_TEXT):
        TENON.resolve(stile_block(), tilted_rail(71.0), MortiseTenonParams())


# --- Tourillons -------------------------------------------------------------------------------


def test_tourillons_en_biais_refuses_a_71_degres() -> None:
    with pytest.raises(JointError, match=TOO_OBLIQUE_TEXT) as error:
        DOWELS.plan(stile_block(), tilted_rail(71.0), DowelParams())
    assert error.value.template == TOO_OBLIQUE


@pytest.mark.parametrize("degrees", [69.0, 70.0])
def test_tourillons_a_69_et_70_degres_refuses_parce_qu_ils_sortent_de_la_face(
    degrees: float,
) -> None:
    """Pas de refus d'obliquité sous 71° : c'est la place des tourillons qui manque. Le refus
    donne l'angle (audit des tests des assemblages, 2026-12-21)."""
    with pytest.raises(JointError, match="Un tourillon sortirait de la face") as error:
        DOWELS.plan(stile_block(), tilted_rail(degrees), DowelParams())
    assert error.value.template == OFF_HOST_FACE_TILTED
    assert error.value.params == {"angle": f"{degrees:.1f}"}


def test_tourillons_acceptes_jusqu_a_60_degres() -> None:
    host, guest = stile_block(), tilted_rail(60.0)
    plan = DOWELS.plan(host, guest, DowelParams())
    assert len(plan.inserts) == DOWELS.resolve(host, guest, DowelParams()).count == 2


# --- Onglet : écart à l'équerre de 70 degrés au plus -------------------------------------------


@pytest.mark.parametrize("degrees", [20.0, 160.0])
def test_onglet_a_70_degres_de_l_equerre_accepte(degrees: float) -> None:
    host, guest = miter_frame(degrees)
    values = MITER.resolve(host, guest, MiterParams())
    assert values.host_angle == pytest.approx(values.guest_angle, abs=0.01)
    assert len(MITER.plan(host, guest, MiterParams()).host_cuts) == 1


@pytest.mark.parametrize("degrees", [19.0, 161.0])
def test_onglet_a_71_degres_de_l_equerre_refuse(degrees: float) -> None:
    host, guest = miter_frame(degrees)
    with pytest.raises(JointError, match=r"s'écarte de 71\.0° de l'équerre ; 70° au plus") as error:
        MITER.plan(host, guest, MiterParams())
    assert error.value.template == MITER_TOO_OBLIQUE
    assert error.value.params == {"angle": "71.0", "maximum": "70"}


# --- Queue d'aronde -----------------------------------------------------------------------------


def test_aronde_a_71_degres_refusee_avec_l_angle_et_la_borne() -> None:
    host, guest = dovetail_leaning(71.0)
    with pytest.raises(JointError, match=TOO_OBLIQUE_TEXT) as error:
        DOVETAIL.plan(host, guest, DovetailParams())
    assert error.value.template == TOO_OBLIQUE


def dovetail_corner(degrees: float) -> tuple[PlacedBlock, PlacedBlock]:
    """Planche à plat et planche debout qui penche de ``degrees``, bout posé sur la face."""
    guest = placed(SIZE, product(rotation_x(degrees), rotation_y(-90.0)), (18.0, 0.0, 18.0))
    return block(SIZE), guest


def test_aronde_en_biais_acceptee_jusqu_a_la_limite_de_matiere() -> None:
    host, guest = dovetail_corner(54.0)
    assert DOVETAIL.plan(host, guest, DovetailParams()).host_cuts


def test_aronde_en_biais_sans_matiere_refusee_avec_l_angle() -> None:
    """Dans du 18 mm, les queues n'ont plus de matière vers 55°, bien avant la borne de 70° :
    le refus donne l'angle (audit des tests des assemblages, 2026-12-21)."""
    host, guest = dovetail_corner(55.0)
    with pytest.raises(JointError, match=r"pièces à 55\.0° de l'équerre.*redressez") as error:
        DOVETAIL.plan(host, guest, DovetailParams())
    assert error.value.template == TAIL_WITHOUT_MATERIAL
    assert error.value.params == {"angle": "55.0"}


# --- Mi-bois ------------------------------------------------------------------------------------


CENTRE = (500.0, 300.0, 10.0)  # centre commun des deux barres croisées
BAR = (300.0, 40.0, 20.0)


def centred_bar(degrees: float) -> PlacedBlock:
    """Barre ``BAR`` tournée de ``degrees`` autour de Z, centrée sur ``CENTRE`` : le
    recouvrement ne dépend que de l'angle, jamais de l'origine de la pièce."""
    angle = math.radians(degrees)
    half_x, half_y, half_z = (size / 2 for size in BAR)
    base = (
        CENTRE[0] - (half_x * math.cos(angle) - half_y * math.sin(angle)),
        CENTRE[1] - (half_x * math.sin(angle) + half_y * math.cos(angle)),
        CENTRE[2] - half_z,
    )
    return placed(BAR, rotation_z(degrees), base)


HALF_LAP_TEXT = r"Mi-bois : les deux pièces se croisent à 71\.0° de l'équerre ; 70° au plus\."


@pytest.mark.parametrize("host_degrees", [0.0, 37.0])
@pytest.mark.parametrize("between", [20.0, 30.0, 45.0, 90.0, 135.0, 160.0, -20.0, -30.0, 200.0])
def test_mi_bois_croise_jusqu_a_70_degres_de_l_equerre_accepte(
    host_degrees: float, between: float
) -> None:
    host, guest = centred_bar(host_degrees), centred_bar(host_degrees + between)
    values = HALF_LAP.resolve(host, guest, HalfLapParams())
    assert (values.depth, values.guest_depth) == (10.0, 10.0)


@pytest.mark.parametrize("host_degrees", [0.0, 37.0])
@pytest.mark.parametrize("between", [19.0, -19.0, 161.0, 199.0, 341.0])
def test_mi_bois_croise_a_71_degres_de_l_equerre_refuse(
    host_degrees: float, between: float
) -> None:
    """Spécification S1 : au-delà de 70° d'écart à l'équerre, refus (avant : accepté, sans
    borne d'angle) ; le sens de rotation et l'orientation de l'hôte n'y changent rien."""
    host, guest = centred_bar(host_degrees), centred_bar(host_degrees + between)
    for action in (HALF_LAP.plan, HALF_LAP.resolve):
        with pytest.raises(JointError, match=HALF_LAP_TEXT) as error:
            action(host, guest, HalfLapParams())
        assert error.value.template == HALF_LAP_TOO_OBLIQUE
        assert error.value.params == {"angle": "71.0", "maximum": "70"}


# --- Faux tenons et biscuits : pièces d'équerre seulement -------------------------------------


@pytest.mark.parametrize("strategy", [LOOSE_TENON, BISCUIT], ids=["faux-tenons", "biscuits"])
@pytest.mark.parametrize("degrees", [5.0, 20.0, 70.0])
def test_mortaises_plates_refusees_en_biais(strategy: Any, degrees: float) -> None:
    host, guest = stile_block(), tilted_rail(degrees)
    for action in (strategy.plan, strategy.resolve):
        with pytest.raises(
            JointError, match=r"demande des pièces d'équerre ; entre pièces en biais"
        ) as error:
            action(host, guest, SlotParams())
        assert error.value.template == SQUARE_ONLY
