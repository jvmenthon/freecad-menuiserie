# SPDX-License-Identifier: LGPL-2.1-or-later
"""Jeux, longueurs, décalages et bornes des paramètres d'assemblage (audit des tests, lot 1)."""

from __future__ import annotations

import dataclasses
import math
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Box, JointError, PlacedBlock, Prism
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._spacing import EDGE_TOO_FAR
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.rabbet import RabbetParams
from freecad.menuiserie.core.joints.slots import SlotParams
from freecad.menuiserie.core.joints.slots._params import OFFSET_TOO_LARGE, TOO_THIN
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from freecad.menuiserie.core.templates.carcass import dowel_params
from tests.unit.aides_assemblages import block, board, box, only_box, only_cylinders, rail, stile

TENON = strategy_for(JointKind.MORTISE_TENON)
TONGUE = strategy_for(JointKind.TONGUE_GROOVE)
RABBET = strategy_for(JointKind.RABBET)
DOWELS = strategy_for(JointKind.DOWELS)
LOOSE_TENON = strategy_for(JointKind.LOOSE_TENON)
BISCUIT = strategy_for(JointKind.BISCUIT)


def assert_box(
    actual: Box, low: tuple[float, float, float], high: tuple[float, float, float]
) -> None:
    """Boîte égale à ``low`` - ``high`` à l'arrondi flottant près."""
    for axis in range(3):
        assert actual.lo(axis) == pytest.approx(low[axis], abs=1e-9)
        assert actual.hi(axis) == pytest.approx(high[axis], abs=1e-9)


# --- Tenon-mortaise : jeu de fond de mortaise ------------------------------------------------


@pytest.mark.parametrize(
    ("clearance", "mortise_floor"), [(0.0, 20.0), (2.0, 18.0), (5.0, 15.0)], ids=["0", "2", "5"]
)
def test_jeu_de_mortaise_enfonce_le_fond_de_la_mortaise(
    clearance: float, mortise_floor: float
) -> None:
    plan = TENON.plan(stile(), rail(), MortiseTenonParams(mortise_clearance=clearance))
    assert only_box(plan.host_cuts) == box((10, mortise_floor, 7.5), (50, 60, 14.5))
    assert only_box(plan.guest_additions) == box((-40, 10, 7.5), (0, 50, 14.5))  # tenon inchangé


def test_jeu_de_mortaise_n_allonge_pas_le_tenon_automatique() -> None:
    values = TENON.resolve(stile(), rail(), MortiseTenonParams(mortise_clearance=5.0))
    assert (values.length, values.housing_depth) == (40.0, 45.0)


@pytest.mark.parametrize(
    ("length", "clearance", "floor"),
    [(55.0, 5.0, 0.0), (58.0, 2.0, 0.0), (60.0, 0.0, 0.0), (54.0, 5.0, 1.0)],
)
def test_longueur_plus_jeu_jusqu_a_la_profondeur_de_l_hote(
    length: float, clearance: float, floor: float
) -> None:
    """Longueur + jeu égale à la profondeur (60 mm) : la mortaise débouche ; en dessous, un
    fond de ``floor`` mm reste."""
    params = MortiseTenonParams(tenon_length=length, mortise_clearance=clearance)
    assert only_box(TENON.plan(stile(), rail(), params).host_cuts) == box(
        (10, floor, 7.5), (50, 60, 14.5)
    )


@pytest.mark.parametrize(("length", "clearance"), [(56.0, 5.0), (59.0, 2.0), (61.0, 0.0)])
def test_longueur_plus_jeu_au_dela_de_la_profondeur_refuse(length: float, clearance: float) -> None:
    params = MortiseTenonParams(tenon_length=length, mortise_clearance=clearance)
    with pytest.raises(JointError, match=r"Logement trop profond : .* pour une pièce de 60 mm"):
        TENON.plan(stile(), rail(), params)


def test_decalage_d_epaisseur_du_tenon_decale_tenon_et_mortaise() -> None:
    plan = TENON.plan(stile(), rail(), MortiseTenonParams(thickness_offset=2.0))
    assert_box(only_box(plan.guest_additions), (-40, 10, 9.5), (0, 50, 16.5))
    assert_box(only_box(plan.host_cuts), (10, 18, 9.5), (50, 60, 16.5))


# --- Rainure-languette : jeu de rainure, longueur et décalage de la languette ---------------


@pytest.mark.parametrize(
    ("clearance", "groove_floor"), [(0.0, 90.0), (1.0, 89.0), (3.0, 87.0)], ids=["0", "1", "3"]
)
def test_jeu_de_rainure_enfonce_le_fond_de_la_rainure(
    clearance: float, groove_floor: float
) -> None:
    plan = TONGUE.plan(board(), board(100.0), TongueGrooveParams(groove_clearance=clearance))
    assert only_box(plan.host_cuts) == box((0, groove_floor, 7.5), (1000, 100, 14.5))
    assert only_box(plan.guest_additions) == box((0, -10, 7.5), (1000, 0, 14.5))


def test_longueur_de_languette_saisie() -> None:
    params = TongueGrooveParams(tongue_length=15.0)
    plan = TONGUE.plan(board(), board(100.0), params)
    assert only_box(plan.guest_additions) == box((0, -15, 7.5), (1000, 0, 14.5))
    assert only_box(plan.host_cuts) == box((0, 84, 7.5), (1000, 100, 14.5))
    assert TONGUE.resolve(board(), board(100.0), params).housing_depth == 16.0


@pytest.mark.parametrize(
    ("length", "clearance", "floor"), [(97.0, 3.0, 0.0), (99.0, 1.0, 0.0), (90.0, 3.0, 7.0)]
)
def test_languette_et_jeu_jusqu_a_la_profondeur_de_l_hote(
    length: float, clearance: float, floor: float
) -> None:
    params = TongueGrooveParams(tongue_length=length, groove_clearance=clearance)
    plan = TONGUE.plan(board(), board(100.0), params)
    assert only_box(plan.host_cuts) == box((0, floor, 7.5), (1000, 100, 14.5))


@pytest.mark.parametrize(("length", "clearance"), [(98.0, 3.0), (100.0, 1.0), (101.0, 0.0)])
def test_languette_et_jeu_au_dela_de_la_profondeur_refuses(length: float, clearance: float) -> None:
    params = TongueGrooveParams(tongue_length=length, groove_clearance=clearance)
    with pytest.raises(JointError, match=r"Logement trop profond : .* pour une pièce de 100 mm"):
        TONGUE.plan(board(), board(100.0), params)


@pytest.mark.parametrize(("offset", "low"), [(2.0, 9.5), (-2.0, 5.5), (7.4, 14.9)])
def test_decalage_d_epaisseur_de_la_languette(offset: float, low: float) -> None:
    """La languette (7 mm) et la rainure se décalent ensemble dans l'épaisseur (22 mm)."""
    plan = TONGUE.plan(board(), board(100.0), TongueGrooveParams(thickness_offset=offset))
    assert_box(only_box(plan.host_cuts), (0, 89, low), (1000, 100, low + 7))
    assert_box(only_box(plan.guest_additions), (0, -10, low), (1000, 0, low + 7))


@pytest.mark.parametrize("offset", [7.5, -7.5])
def test_decalage_qui_ne_laisse_pas_de_paroi_refuse(offset: float) -> None:
    with pytest.raises(JointError, match="ne laisse pas de paroi de matière"):
        TONGUE.plan(board(), board(100.0), TongueGrooveParams(thickness_offset=offset))


@pytest.mark.parametrize("offset", [8.0, -8.0])
def test_decalage_qui_sort_du_contact_refuse(offset: float) -> None:
    with pytest.raises(JointError, match=r"La section \(1000 x 7 mm, .*\) sort de la surface"):
        TONGUE.plan(board(), board(100.0), TongueGrooveParams(thickness_offset=offset))


# --- Feuillure : profondeur ------------------------------------------------------------------


def side_and_foot() -> tuple[PlacedBlock, PlacedBlock]:
    """Joue de 18 mm et fond de 6 mm posé sur sa face, à fleur du chant arrière."""
    return block((600.0, 300.0, 18.0)), block((600.0, 6.0, 400.0), (0.0, 294.0, 18.0))


@pytest.mark.parametrize(("depth", "floor"), [(0.01, 17.99), (17.99, 0.01)])
def test_profondeur_de_feuillure_aux_bornes_acceptee(depth: float, floor: float) -> None:
    side, back = side_and_foot()
    plan = RABBET.plan(side, back, RabbetParams(depth=depth))
    assert_box(only_box(plan.host_cuts), (0, 294, floor), (600, 300, 18))
    assert_box(only_box(plan.guest_additions), (0, 0, -depth), (600, 6, 0))


@pytest.mark.parametrize("depth", [18.0, 19.0])
def test_profondeur_de_feuillure_egale_a_l_hote_refusee(depth: float) -> None:
    side, back = side_and_foot()
    with pytest.raises(JointError, match=r"profondeur de .* mm dans une pièce de 18 mm"):
        RABBET.plan(side, back, RabbetParams(depth=depth))


@pytest.mark.parametrize("depth", [-0.01, float("nan"), float("inf"), 20_000.1, True, "5"])
def test_profondeur_de_feuillure_invalide(depth: object) -> None:
    with pytest.raises(JointError, match="invalide : depth = "):
        RabbetParams(depth=depth)  # type: ignore[arg-type]


# --- Tourillons : jeu de fond, profondeur dans l'hôte, distance au bord ----------------------


def dowel_boards() -> tuple[PlacedBlock, PlacedBlock]:
    size = (300.0, 100.0, 18.0)
    return block(size), block(size, (0.0, 100.0, 0.0))


@pytest.mark.parametrize(("clearance", "hole"), [(0.0, 17.5), (1.0, 18.5), (5.0, 22.5)])
def test_jeu_de_fond_des_tourillons(clearance: float, hole: float) -> None:
    """Perçage = profondeur (17,5 mm, moitié des 35 mm) + jeu, dans l'hôte et l'invitée."""
    plan = DOWELS.plan(*dowel_boards(), DowelParams(hole_clearance=clearance))
    assert [h.height for h in only_cylinders(plan.host_cuts)] == [hole] * 4
    assert [h.height for h in only_cylinders(plan.guest_cuts)] == [hole] * 4
    assert [h.height for h in only_cylinders(plan.inserts)] == [
        35.0
    ] * 4  # le tourillon ne change pas


def test_jeu_de_fond_maximal_tolere_et_au_dela() -> None:
    long_dowel = {"dowel_length": 35.0}  # sinon la longueur automatique raccourcit avec le jeu
    DOWELS.plan(*dowel_boards(), DowelParams(hole_clearance=79.5, **long_dowel))  # 3 mm de fond
    with pytest.raises(JointError, match="Perçage de 97,5 mm trop profond pour une pièce de 100"):
        DOWELS.plan(*dowel_boards(), DowelParams(hole_clearance=80.0, **long_dowel))


def test_longueur_automatique_raccourcie_par_un_grand_jeu_de_fond() -> None:
    values = DOWELS.resolve(*dowel_boards(), DowelParams(hole_clearance=80.0))
    assert (values.dowel_length, values.host_depth) == (30.0, 15.0)  # raccourci par 5 mm


def test_profondeur_dans_l_hote_saisie() -> None:
    params = DowelParams(dowel_length=40.0, host_depth=12.0)
    plan = DOWELS.plan(*dowel_boards(), params)
    assert [h.height for h in only_cylinders(plan.host_cuts)] == [13.0] * 4
    assert [h.height for h in only_cylinders(plan.guest_cuts)] == [29.0] * 4  # 40 - 12 + 1
    values = DOWELS.resolve(*dowel_boards(), params)
    assert (values.host_depth, values.guest_depth) == (12.0, 28.0)


@pytest.mark.parametrize("depth", [35.0, 36.0, 20_000.0])
def test_profondeur_dans_l_hote_au_moins_egale_au_tourillon_refusee(depth: float) -> None:
    with pytest.raises(JointError, match=r"doit être plus courte que les tourillons \(35 mm\)"):
        DOWELS.plan(*dowel_boards(), DowelParams(host_depth=depth))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("hole_clearance", -0.1),
        ("hole_clearance", 20_000.1),
        ("hole_clearance", float("nan")),
        ("host_depth", -1.0),
        ("host_depth", float("inf")),
        ("host_depth", 20_000.1),
        ("edge_distance", -0.1),
        ("edge_distance", 20_000.1),
        ("edge_distance", True),
        ("dowel_length", -5.0),
        ("thickness_offset", 20_000.1),
        ("thickness_offset", float("nan")),
    ],
)
def test_parametres_de_tourillons_hors_bornes(field: str, value: object) -> None:
    kwargs: dict[str, Any] = {field: value}
    with pytest.raises(JointError, match=f"invalide : {field} = ") as error:
        DowelParams(**kwargs)
    assert error.value.params["field"] == field


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("hole_clearance", 0.0),
        ("hole_clearance", 20_000.0),
        ("host_depth", 0.0),
        ("edge_distance", 20_000.0),
        ("thickness_offset", -20_000.0),
    ],
)
def test_parametres_de_tourillons_aux_bornes(field: str, value: float) -> None:
    assert getattr(DowelParams(**{field: value}), field) == value


def test_distance_au_bord_de_tourillons_saisie() -> None:
    values = DOWELS.resolve(*dowel_boards(), DowelParams(edge_distance=60.0))
    assert (values.count, values.positions) == (3, (60.0, 150.0, 240.0))
    with pytest.raises(JointError, match="ne tiennent pas sur un contact de 300 mm"):
        DOWELS.plan(*dowel_boards(), DowelParams(edge_distance=3.0))


@pytest.mark.parametrize("edge", [148.0, 150.0, 150.01])
def test_distance_au_bord_saisie_respectee_par_un_tourillon_au_milieu(edge: float) -> None:
    """La distance saisie est un minimum : un tourillon seul, au milieu (150 mm des deux bords),
    la respecte (tolérance de contact de 0,01 mm comprise)."""
    values = DOWELS.resolve(*dowel_boards(), DowelParams(edge_distance=edge))
    assert (values.count, values.positions) == (1, (150.0,))
    assert BISCUIT.resolve(*dowel_boards(), SlotParams(edge_distance=edge)).positions == (150.0,)


def test_distance_automatique_des_tourillons_recopiee_reste_acceptee() -> None:
    """Contact de 30 mm, Ø 10 : la distance automatique (2 Ø = 20 mm) est bornée à la moitié du
    contact ; recopiée dans le champ (« Auto » décoché), elle est acceptée telle quelle."""
    size = (30.0, 100.0, 22.0)
    boards = block(size), block(size, (0.0, 100.0, 0.0))
    auto = DOWELS.resolve(*boards, DowelParams(diameter=10.0))
    assert (auto.edge_distance, auto.positions) == (15.0, (15.0,))
    typed = DOWELS.resolve(*boards, DowelParams(diameter=10.0, edge_distance=auto.edge_distance))
    assert typed == auto


def test_tourillons_du_caisson_trop_etroit_pour_rester_devant_le_fond_refuses() -> None:
    """Gabarit de caisson, 18 mm et fond de 17 mm : distance au bord 25 mm (fond + Ø) pour que le
    tourillon reste devant la feuillure du fond. Sur un caisson de 40 mm de profondeur, le
    tourillon seul au milieu (16 à 24 mm) entamerait la feuillure (dès 23 mm) : refusé. Avant, il
    était posé sans rien dire."""
    params = dowel_params(18.0, 17.0)
    assert params.edge_distance == 25.0
    narrow = (40.0, 100.0, 18.0)
    with pytest.raises(JointError) as error:
        DOWELS.plan(block(narrow), block(narrow, (0.0, 100.0, 0.0)), params)
    assert error.value.template == EDGE_TOO_FAR
    assert error.value.params == {"edge": "25", "width": "40", "maximum": "20"}
    deep = (400.0, 100.0, 18.0)
    assert DOWELS.plan(block(deep), block(deep, (0.0, 100.0, 0.0)), params).inserts


@pytest.mark.parametrize(
    ("strategy", "params"),
    [
        (DOWELS, DowelParams(edge_distance=200.0)),
        (DOWELS, DowelParams(edge_distance=150.011)),
        (LOOSE_TENON, SlotParams(edge_distance=200.0)),
        (BISCUIT, SlotParams(edge_distance=150.011)),
    ],
    ids=["tourillons-200", "tourillons-150,011", "faux-tenons-200", "biscuits-150,011"],
)
def test_distance_au_bord_saisie_impossible_refusee_avec_le_maximum(
    strategy: Any, params: Any
) -> None:
    """Avant : un seul tourillon au milieu, à 150 mm du bord, sans rien dire (audit, 2026-12-21)."""
    edge = f"{params.edge_distance:g}".replace(".", ",")
    with pytest.raises(JointError, match=f"Distance au bord de {edge} mm trop grande") as error:
        strategy.plan(*dowel_boards(), params)
    assert error.value.template == EDGE_TOO_FAR
    assert error.value.params == {"edge": edge, "width": "300", "maximum": "150"}
    with pytest.raises(JointError):
        strategy.resolve(*dowel_boards(), params)


def test_distance_au_bord_automatique_jamais_refusee_sur_un_contact_etroit() -> None:
    """Distance automatique (0) sur 60 mm : pas de refus de distance, un faux tenon au milieu."""
    size = (60.0, 100.0, 22.0)
    values = LOOSE_TENON.resolve(block(size), block(size, (0.0, 100.0, 0.0)), SlotParams())
    assert values.positions == (30.0,)


# --- Faux tenons et biscuits : paramètres complets --------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("thickness", float("inf")),
        ("along", float("inf")),
        ("total_depth", float("nan")),
        ("hole_clearance", float("inf")),
        ("thickness", True),
        ("hole_clearance", False),
        ("along", "8"),
        ("total_depth", "40"),
        ("edge_distance", -1.0),
        ("edge_distance", float("nan")),
        ("max_spacing", float("inf")),
        ("max_spacing", 9.99),
        ("max_spacing", 1000.01),
        ("thickness_offset", 20_000.1),
        ("thickness_offset", -20_000.1),
        ("thickness_offset", math.inf),
        ("thickness_offset", True),
        ("size", "99x99"),
        ("size", 5),
        ("size", ""),
        ("custom_size", "oui"),
        ("custom_size", 1),
    ],
)
def test_parametres_de_mortaises_plates_invalides(field: str, value: object) -> None:
    kwargs: dict[str, Any] = {field: value}
    with pytest.raises(JointError, match=f"invalide : {field} = ") as error:
        SlotParams(**kwargs)
    assert error.value.params["field"] == field


def test_taille_inconnue_dit_les_choix() -> None:
    with pytest.raises(JointError, match=r"choix attendu parmi auto, 4x20, 5x30"):
        SlotParams(size="99x99")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("edge_distance", 20_000.0),
        ("thickness_offset", -20_000.0),
        ("thickness_offset", 20_000.0),
        ("max_spacing", 10.0),
        ("max_spacing", 1000.0),
        ("size", "10x50"),
        ("size", "20"),
        ("hole_clearance", 0.0),
    ],
)
def test_parametres_de_mortaises_plates_aux_bornes(field: str, value: object) -> None:
    kwargs: dict[str, Any] = {field: value}
    assert getattr(SlotParams(**kwargs), field) == value


def mortise_extent(plan_solids: tuple[object, ...]) -> tuple[float, float]:
    """Étendue en z (épaisseur des pièces) de la première mortaise."""
    prism = plan_solids[0]
    assert isinstance(prism, Prism)
    zs = [point.component(2) for point in prism.points]
    zs += [z + prism.extrusion.component(2) for z in zs]
    return min(zs), max(zs)


@pytest.mark.parametrize("offset", [2.0, -2.0])
def test_decalage_d_epaisseur_decale_la_mortaise_de_2_mm(offset: float) -> None:
    size = (300.0, 100.0, 22.0)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    centered = LOOSE_TENON.plan(host, guest, SlotParams())
    moved = LOOSE_TENON.plan(host, guest, SlotParams(thickness_offset=offset))
    for name in ("host_cuts", "guest_cuts", "inserts"):
        before = mortise_extent(getattr(centered, name))
        after = mortise_extent(getattr(moved, name))
        assert after == pytest.approx((before[0] + offset, before[1] + offset))
    assert mortise_extent(centered.host_cuts) == pytest.approx((8.0, 14.0))


@pytest.mark.parametrize("offset", [6.011, 6.5, 9.0, -9.0])
def test_decalage_d_epaisseur_qui_sort_du_contact_refuse_avec_le_maximum(offset: float) -> None:
    """La mortaise de 6 mm tiendrait centrée dans 22 mm : le refus parle du décalage et donne
    le maximum, 22 / 2 - 6 / 2 - 2 = 6 mm (avant : « Pièces trop minces », audit 2026-12-21)."""
    size = (300.0, 100.0, 22.0)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    shown = f"{abs(offset):g}".replace(".", ",")
    with pytest.raises(JointError, match=f"Décalage de {shown} mm trop grand") as error:
        LOOSE_TENON.plan(host, guest, SlotParams(thickness_offset=offset))
    assert error.value.template == OFFSET_TOO_LARGE
    assert error.value.params == {
        "offset": shown,
        "thickness": "6",
        "contact_thickness": "22",
        "wall": "2",
        "maximum": "6",
    }


def test_decalage_d_epaisseur_maximal_accepte() -> None:
    size = (300.0, 100.0, 22.0)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    plan = LOOSE_TENON.plan(host, guest, SlotParams(thickness_offset=6.0))
    assert mortise_extent(plan.host_cuts) == pytest.approx((14.0, 20.0))  # 2 mm de paroi
    assert LOOSE_TENON.plan(host, guest, SlotParams(thickness_offset=-6.01)).host_cuts


def test_decalage_d_epaisseur_des_biscuits_refuse_avec_le_maximum() -> None:
    """Fente de 4 mm dans 22 mm : 22 / 2 - 4 / 2 - 2 = 7 mm au plus."""
    size = (300.0, 100.0, 22.0)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    assert BISCUIT.plan(host, guest, SlotParams(thickness_offset=7.0)).host_cuts
    with pytest.raises(JointError) as error:
        BISCUIT.plan(host, guest, SlotParams(thickness_offset=7.5))
    assert error.value.template == OFFSET_TOO_LARGE
    assert error.value.params["maximum"] == "7"


def test_decalage_maximal_jamais_negatif_a_la_tolerance_pres() -> None:
    """Paroi centrée de 1,995 mm (mortaise de 6 mm dans 9,99 mm), dans la tolérance de 0,01 mm :
    centrée, la mortaise est acceptée ; décalée, le maximum affiché est 0 et non -0,005."""
    size = (300.0, 100.0, 9.99)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    params = SlotParams(custom_size=True, thickness=6.0, along=20.0, total_depth=40.0)
    assert LOOSE_TENON.plan(host, guest, params).host_cuts
    with pytest.raises(JointError) as error:
        LOOSE_TENON.plan(host, guest, dataclasses.replace(params, thickness_offset=0.02))
    assert error.value.template == OFFSET_TOO_LARGE
    assert error.value.params["maximum"] == "0"


def test_mortaise_trop_epaisse_meme_centree_reste_trop_mince() -> None:
    """Sans décalage possible (mortaise de 20 mm dans 22 mm), l'ancien refus reste."""
    size = (300.0, 100.0, 22.0)
    host, guest = block(size), block(size, (0.0, 100.0, 0.0))
    params = SlotParams(custom_size=True, thickness=20.0, along=20.0, total_depth=40.0)
    with pytest.raises(JointError) as error:
        LOOSE_TENON.plan(host, guest, params)
    assert error.value.template == TOO_THIN
