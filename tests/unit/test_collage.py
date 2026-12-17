# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collage (lot GL, ADR 0085 décision 7) : plan vide, faisable si les pièces se touchent par une
face d'au moins ``MIN_CONTACT_AREA_MM2``, entre pièces d'équerre comme en biais."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.contact import contact_area, relation
from freecad.menuiserie.core.geometry import JointError, PlacedBlock
from freecad.menuiserie.core.interference import InterferenceSettings
from freecad.menuiserie.core.joints import JointKind, JointPlan, strategy_for
from freecad.menuiserie.core.joints._base import SEPARATED, mm_text
from freecad.menuiserie.core.joints.glue import (
    CONTACT_TOO_SMALL,
    GLUE_OVERLAPPING,
    GlueParams,
    GlueValues,
)
from freecad.menuiserie.core.tolerances import MIN_CONTACT_AREA_MM2
from tests.unit.aides_assemblages import block, rail, stile
from tests.unit.aides_biais import stile_block, tilted_rail

GLUE = strategy_for(JointKind.GLUE)
PARAMS = GlueParams()


def board_on(z: float, offset: tuple[float, float] = (0.0, 0.0)) -> PlacedBlock:
    """Planche 200 x 100 x 18 posée à la hauteur ``z`` sur la planche de base (0, 0, 0)."""
    return block((200.0, 100.0, 18.0), (offset[0], offset[1], z))


BASE = block((200.0, 100.0, 18.0))


def refusal(host: PlacedBlock, guest: PlacedBlock) -> JointError:
    with pytest.raises(JointError) as error:
        GLUE.plan(host, guest, PARAMS)
    return error.value


def test_le_plan_du_collage_est_vide() -> None:
    plan = GLUE.plan(BASE, board_on(18.0), PARAMS)
    assert plan == JointPlan()
    assert not any(
        (
            plan.host_cuts,
            plan.host_additions,
            plan.guest_cuts,
            plan.guest_additions,
            plan.guest_trims,
            plan.inserts,
            plan.guest_bevels,
        )
    )


def test_la_surface_de_contact_est_celle_de_la_face_commune() -> None:
    assert GLUE.resolve(BASE, board_on(18.0), PARAMS) == GlueValues(200.0 * 100.0)
    shifted = board_on(18.0, (150.0, 20.0))  # 50 mm x 80 mm en commun
    assert GLUE.resolve(BASE, shifted, PARAMS) == GlueValues(50.0 * 80.0)


def test_chant_contre_joue_est_faisable() -> None:
    """Bout de la traverse contre le chant du montant (cadre de référence)."""
    assert GLUE.plan(stile(), rail(), PARAMS) == JointPlan()


def test_les_roles_sont_symetriques() -> None:
    first = GLUE.resolve(BASE, board_on(18.0), PARAMS)
    assert GLUE.resolve(board_on(18.0), BASE, PARAMS) == first


def test_pieces_ecartees_refusees() -> None:
    assert refusal(BASE, board_on(20.0)).template == SEPARATED


def test_ecart_juste_sous_la_tolerance_est_un_contact() -> None:
    assert GLUE.plan(BASE, board_on(18.005), PARAMS) == JointPlan()


def test_pieces_qui_ne_se_touchent_que_par_une_arete_refusees() -> None:
    corner = board_on(18.0, (200.0, 0.0))
    assert refusal(BASE, corner).template == SEPARATED


def test_chevauchement_refuse_avec_un_message_clair() -> None:
    error = refusal(BASE, board_on(10.0))
    assert error.template == GLUE_OVERLAPPING


def test_surface_trop_petite_refusee() -> None:
    """Contact de 9,9 mm x 10 mm = 99 mm² : juste sous le seuil ; 10 mm x 10 mm : au seuil."""
    just_below = block((200.0, 100.0, 18.0), (190.1, 90.0, 18.0))
    error = refusal(BASE, just_below)
    assert error.template == CONTACT_TOO_SMALL
    assert error.params["minimum"] == "100"
    at_threshold = block((200.0, 100.0, 18.0), (190.0, 90.0, 18.0))
    assert GLUE.resolve(BASE, at_threshold, PARAMS).area == pytest.approx(MIN_CONTACT_AREA_MM2)


def test_collage_en_biais() -> None:
    """Traverse en biais, pointe contre la face du montant : faisable, plan vide."""
    host, guest = stile_block(), tilted_rail(10.0, "pointe")
    assert GLUE.plan(host, guest, PARAMS) == JointPlan()
    assert GLUE.resolve(host, guest, PARAMS).area >= MIN_CONTACT_AREA_MM2


def test_collage_en_biais_trop_ecarte_refuse() -> None:
    far = block((280.0, 60.0, 22.0), (60.0, 500.0, 0.0), 100.0)
    with pytest.raises(JointError):
        GLUE.plan(stile_block(), far, PARAMS)


def test_les_liens_de_faces_sont_ceux_du_contact() -> None:
    (link,) = GLUE.face_links(stile(), rail(), PARAMS)
    assert link.host_face.index == 1
    assert GLUE.face_links(BASE, board_on(30.0), PARAMS) == ()


def test_un_seul_seuil_de_surface_pour_le_collage_et_la_verification() -> None:
    assert GlueParams().min_contact_area_mm2 == MIN_CONTACT_AREA_MM2
    assert InterferenceSettings().min_contact_area_mm2 == MIN_CONTACT_AREA_MM2


@pytest.mark.parametrize(
    ("minimum", "faisable"), [(50.0, True), (98.9, True), (99.5, False), (150.0, False)]
)
def test_le_seuil_de_surface_est_un_parametre(minimum: float, faisable: bool) -> None:
    """Contact de 9,9 mm x 10 mm = 99 mm² : faisable si le seuil réglé est inférieur à 99 mm²."""
    guest = block((200.0, 100.0, 18.0), (190.1, 90.0, 18.0))
    params = GlueParams(min_contact_area_mm2=minimum)
    if faisable:
        assert GLUE.plan(BASE, guest, params) == JointPlan()
        return
    with pytest.raises(JointError) as error:
        GLUE.plan(BASE, guest, params)
    assert error.value.template == CONTACT_TOO_SMALL
    assert error.value.params["minimum"] == mm_text(minimum)


def test_surface_nulle_acceptee_si_le_seuil_est_nul() -> None:
    """Seuil à 0 (réglage permis) : les pièces doivent toujours se toucher."""
    params = GlueParams(min_contact_area_mm2=0.0)
    assert GLUE.plan(BASE, board_on(18.0), params) == JointPlan()
    assert refusal_with(params, board_on(20.0)).template == SEPARATED


def refusal_with(params: GlueParams, guest: PlacedBlock) -> JointError:
    with pytest.raises(JointError) as error:
        GLUE.plan(BASE, guest, params)
    return error.value


def test_surface_de_contact_d_equerre_et_en_biais() -> None:
    """``contact_area`` est la seule mesure de la surface, pour le Collage et la vérification."""
    guest = board_on(18.0, (150.0, 20.0))  # 50 mm x 80 mm en commun
    assert contact_area(relation(BASE, guest), guest) == pytest.approx(4000.0)  # type: ignore[arg-type]
    host, tilted = stile_block(), tilted_rail(10.0, "pointe")
    assert contact_area(relation(host, tilted), tilted) == GLUE.resolve(host, tilted, PARAMS).area  # type: ignore[arg-type]
