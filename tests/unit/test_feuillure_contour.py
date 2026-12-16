# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feuillure d'une pièce logée non rectangulaire : contour réel, pas l'encombrement (ADR 0087).

Recette de jv (2026-12-02) : une écharpe en diagonale, pièce convertie, posée contre une joue ;
la feuillure enlevait toute la boîte englobante de l'écharpe au lieu de sa seule trace.
"""

from __future__ import annotations

import math
import time
import types
from collections.abc import Iterator
from dataclasses import replace

import pytest

from freecad.menuiserie.core._polyhedron import Polyhedron
from freecad.menuiserie.core.geometry import (
    CUT_OVERRUN_MM,
    Box,
    JointError,
    PlacedBlock,
    RigidTransform,
    Vec3,
)
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints._outline import (
    MAX_OUTLINE_PIECES,
    MAX_OUTLINE_POINTS,
    clipped_to_outline,
    convex_pieces,
    widened,
)
from freecad.menuiserie.core.joints.rabbet import RabbetParams
from freecad.menuiserie.core.part_model import Dimensions
from tests.unit.aides_assemblages import block
from tests.unit.aides_freecad import simulated_freecad

RABBET = strategy_for(JointKind.RABBET)

# Écharpe : bande de 40 mm en diagonale dans une boîte de 400 x 300 (plan XY de la pièce).
BRACE = ((0.0, 0.0), (40.0, 0.0), (400.0, 260.0), (400.0, 300.0), (360.0, 300.0), (0.0, 40.0))
BRACE_AREA = 400.0 * 300.0 - 2 * (360.0 * 260.0 / 2)  # boîte moins deux triangles


def brace(z: float = 22.0, footprint: bool = True) -> PlacedBlock:
    """Écharpe de 18 mm d'épaisseur posée à plat sur la joue (contact par sa face, z = 22)."""
    placement = RigidTransform.identity()
    placement = RigidTransform(placement.rotation, Vec3(100.0, 0.0, z))
    loops = (BRACE,) if footprint else None
    return PlacedBlock(Dimensions(400.0, 300.0, 18.0), placement, loops)


def side() -> PlacedBlock:
    """Joue de 600 x 300 x 22."""
    return block((600.0, 300.0, 22.0))


def _volume(solids: tuple[object, ...]) -> float:
    assert all(isinstance(solid, Polyhedron) for solid in solids)
    return sum(solid.volume() for solid in solids if isinstance(solid, Polyhedron))


def test_feuillure_suit_le_contour_de_la_piece_posee_a_plat() -> None:
    plan = RABBET.plan(side(), brace(), RabbetParams())
    assert _volume(plan.host_cuts) == pytest.approx(BRACE_AREA * 11.0, rel=1e-6)
    assert _volume(plan.guest_additions) == pytest.approx(BRACE_AREA * 11.0, rel=1e-6)
    for solid in plan.host_cuts:
        assert isinstance(solid, Polyhedron)
        bounds = solid.bounds()
        assert bounds.lo(2) == pytest.approx(11.0) and bounds.hi(2) == pytest.approx(22.0)


def test_feuillure_jamais_filante_pour_une_piece_non_rectangulaire() -> None:
    """Filante, la feuillure enlèverait toute la bande de la joue ; elle reste sous la pièce."""
    values = RABBET.resolve(side(), brace(), RabbetParams(through=True))
    assert isinstance(values.cut, Polyhedron)
    assert values.cut.bounds() == Box(Vec3(100.0, 0.0, 11.0), Vec3(500.0, 300.0, 22.0))
    assert values.length == pytest.approx(400.0)
    assert values.depth == 11.0


def test_feuillure_par_chevauchement() -> None:
    plan = RABBET.plan(side(), brace(z=12.0), RabbetParams())
    assert _volume(plan.host_cuts) == pytest.approx(BRACE_AREA * 10.0, rel=1e-6)
    assert plan.guest_additions == ()


def test_piece_rectangulaire_inchangee() -> None:
    plan = RABBET.plan(side(), brace(footprint=False), RabbetParams())
    assert plan.host_cuts == (Box(Vec3(0.0, 0.0, 11.0), Vec3(600.0, 300.0, 22.0)),)


def test_contour_qui_ne_touche_pas_l_hote_refuse() -> None:
    """La boîte de l'écharpe touche la joue, sa trace non : rien à enlever."""
    host = block((50.0, 50.0, 22.0), (430.0, 0.0, 0.0))
    with pytest.raises(JointError, match="ne se touchent pas"):
        RABBET.plan(host, brace(), RabbetParams())


def test_contour_concave_decoupe_en_morceaux_convexes() -> None:
    l_shape = ((0.0, 0.0), (100.0, 0.0), (100.0, 20.0), (20.0, 20.0), (20.0, 100.0), (0.0, 100.0))
    pieces = convex_pieces(l_shape)
    assert pieces is not None
    box = Box(Vec3(0.0, 0.0, 0.0), Vec3(100.0, 100.0, 10.0))
    solids = clipped_to_outline(box, pieces, RigidTransform.identity())
    assert sum(solid.volume() for solid in solids) == pytest.approx((2000.0 + 1600.0) * 10.0)


def test_contour_sens_indirect_et_points_alignes() -> None:
    square = ((0.0, 0.0), (0.0, 10.0), (0.0, 20.0), (20.0, 20.0), (20.0, 0.0), (10.0, 0.0))
    pieces = convex_pieces(square)
    assert pieces is not None and len(pieces) == 1 and len(pieces[0]) == 4


@pytest.mark.parametrize(
    "loop",
    [
        ((0.0, 0.0), (1.0, 0.0)),  # dégénéré
        ((0.0, 0.0), (10.0, 10.0), (10.0, 0.0), (0.0, 10.0)),  # boucle croisée
        tuple((float(i), float(i % 2)) for i in range(MAX_OUTLINE_POINTS + 1)),  # trop détaillé
    ],
)
def test_contour_inexploitable(loop: tuple[tuple[float, float], ...]) -> None:
    assert convex_pieces(loop) is None


def test_feuillure_en_biais_suit_le_contour() -> None:
    """Écharpe convertie en biais (repère calé sur sa diagonale, bouts coupés d'équerre aux
    traverses) : la boîte, plus large que l'écharpe, ne doit plus être enlevée."""
    rotation = block((1.0, 1.0, 1.0), degrees_z=30.0).placement.rotation
    placement = RigidTransform(rotation, Vec3(500.0, 500.0, 12.0))
    sloped = ((0.0, 0.0), (440.0, 0.0), (500.0, 60.0), (60.0, 60.0))
    guest = PlacedBlock(Dimensions(500.0, 60.0, 18.0), placement, (sloped,))
    host = block((2000.0, 2000.0, 22.0))
    plan = RABBET.plan(host, guest, RabbetParams())
    overrun = CUT_OVERRUN_MM
    assert _volume(plan.host_cuts) == pytest.approx((440.0 * 60.0 + 60.0 * overrun) * 18.0)
    plain = RABBET.plan(host, replace(guest, footprint=None), RabbetParams())
    assert _volume(plain.host_cuts) == pytest.approx((500.0 + 2 * overrun) * 60.0 * 18.0)


def test_resolve_et_plan_coherents() -> None:
    """Revue : le panneau affiche l'encombrement de ce qui est usiné, pas la boîte de la pièce."""
    l_shape = ((0.0, 0.0), (400.0, 0.0), (400.0, 40.0), (40.0, 40.0), (40.0, 300.0), (0.0, 300.0))
    guest = replace(brace(), footprint=(l_shape,))
    plan = RABBET.plan(side(), guest, RabbetParams())
    values = RABBET.resolve(side(), guest, RabbetParams())
    assert len(plan.host_cuts) > 1
    assert values.cut == Box(Vec3(100.0, 0.0, 11.0), Vec3(500.0, 300.0, 22.0))
    assert _volume(plan.host_cuts) == pytest.approx((400.0 * 40.0 + 40.0 * 260.0) * 11.0)


def test_piece_logee_tournee_d_un_quart_de_tour() -> None:
    """Repère de l'invitée tourné de 90° autour de Z : la trace est posée dans le repère de
    l'hôte par la rotation exacte (bande de 40 mm le long de Y de l'hôte, x de 60 à 100)."""
    band = ((0.0, 0.0), (300.0, 0.0), (300.0, 40.0), (0.0, 40.0), (0.0, 20.0))
    rotation = block((1.0, 1.0, 1.0), degrees_z=90.0).placement.rotation
    guest = PlacedBlock(
        Dimensions(300.0, 80.0, 18.0),
        RigidTransform(rotation, Vec3(100.0, 0.0, 22.0)),
        (band,),
    )
    plan = RABBET.plan(side(), guest, RabbetParams())
    assert _volume(plan.host_cuts) == pytest.approx(300.0 * 40.0 * 11.0)
    bounds = _enclosing_box(plan.host_cuts)
    assert (bounds.lo(0), bounds.hi(0)) == pytest.approx((60.0, 100.0))
    assert (bounds.lo(1), bounds.hi(1)) == pytest.approx((0.0, 300.0))


def test_contact_par_un_chant_garde_l_encombrement() -> None:
    """Posée par un chant, la pièce logée reste vue comme sa boîte (ADR 0087, point 2)."""
    guest = PlacedBlock(
        Dimensions(400.0, 300.0, 18.0),
        RigidTransform(RigidTransform.identity().rotation, Vec3(100.0, 300.0, 0.0)),
        (BRACE,),
    )
    plan = RABBET.plan(side(), guest, RabbetParams())
    assert all(isinstance(cut, Box) for cut in plan.host_cuts)


def test_contour_a_trous_suit_la_boucle_exterieure() -> None:
    hole = ((180.0, 140.0), (220.0, 140.0), (220.0, 160.0), (180.0, 160.0))
    plan = RABBET.plan(side(), replace(brace(), footprint=(BRACE, hole)), RabbetParams())
    assert _volume(plan.host_cuts) == pytest.approx(BRACE_AREA * 11.0, rel=1e-6)


def test_widened_repousse_les_sommets_des_bouts() -> None:
    piece = ((0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (3.0, 5.0))
    box = Box(Vec3(0.0, 0.0, 0.0), Vec3(10.0, 5.0, 1.0))
    assert widened((piece,), box, 0, 0.5) == (((-0.5, 0.0), (10.5, 0.0), (10.5, 5.0), (3.0, 5.0)),)


def test_biais_piece_plus_epaisse_que_large_garde_sa_boite() -> None:
    rotation = block((1.0, 1.0, 1.0), degrees_z=30.0).placement.rotation
    guest = PlacedBlock(
        Dimensions(20.0, 20.0, 100.0),
        RigidTransform(rotation, Vec3(500.0, 500.0, 12.0)),
        (((0.0, 0.0), (20.0, 0.0), (0.0, 20.0)),),
    )
    plan = RABBET.plan(block((2000.0, 2000.0, 22.0)), guest, RabbetParams())
    assert len(plan.host_cuts) == 1


def test_biais_refus_prudent_sur_la_boite() -> None:
    """En biais, les refus portent sur la boîte de la pièce logée (ADR 0087) : une boîte qui
    couvre tout l'hôte est refusée même si la trace laisserait de la matière."""
    rotation = block((1.0, 1.0, 1.0), degrees_z=30.0).placement.rotation
    guest = PlacedBlock(
        Dimensions(600.0, 600.0, 60.0),
        RigidTransform(rotation, Vec3(0.0, -400.0, -20.0)),
        (((0.0, 0.0), (40.0, 0.0), (600.0, 560.0), (600.0, 600.0), (560.0, 600.0), (0.0, 40.0)),),
    )
    with pytest.raises(JointError, match="couperait en deux"):
        RABBET.plan(block((100.0, 100.0, 22.0)), guest, RabbetParams())


def _enclosing_box(solids: tuple[object, ...]) -> Box:
    boxes = [solid.bounds() for solid in solids if isinstance(solid, Polyhedron)]
    return Box.from_ranges(
        [(min(b.lo(i) for b in boxes), max(b.hi(i) for b in boxes)) for i in range(3)]
    )


def test_liens_de_faces_identiques_avec_et_sans_contour() -> None:
    with_outline = RABBET.face_links(side(), brace(), RabbetParams())
    without = RABBET.face_links(side(), brace(footprint=False), RabbetParams())
    assert with_outline and with_outline == without


def test_liens_de_faces_par_chevauchement_avec_contour() -> None:
    links = RABBET.face_links(side(), brace(z=12.0), RabbetParams())
    assert links == RABBET.face_links(side(), brace(z=12.0, footprint=False), RabbetParams())


@pytest.fixture
def plan_cache() -> Iterator[types.ModuleType]:
    mp = pytest.MonkeyPatch()
    with simulated_freecad(mp):
        from freecad.menuiserie.features.joints import plan_cache as module

        module.reset_plan_cache()
        yield module
    mp.undo()


def test_cache_distingue_deux_contours(plan_cache: types.ModuleType) -> None:
    guest = brace()
    other_loop = ((0.0, 0.0), (400.0, 0.0), (400.0, 300.0), (0.0, 300.0))
    other = replace(guest, footprint=(other_loop,))
    first = plan_cache.cached_plan(RABBET, side(), guest, RabbetParams())
    second = plan_cache.cached_plan(RABBET, side(), other, RabbetParams())
    assert first is not second
    assert plan_cache.plan_cache_size() == 2


def _sawtooth(count: int) -> tuple[tuple[float, float], ...]:
    """Dents de scie : ``count`` points, contour simple très concave."""
    width = float(count - 2)
    teeth = tuple((width - i, 10.0 + 10.0 * (i % 2)) for i in range(count - 3))
    return ((0.0, 0.0), (width, 0.0), *teeth, (0.0, 10.0))


def test_dents_de_scie_au_plafond_traitees_vite() -> None:
    loop = _sawtooth(MAX_OUTLINE_POINTS)
    assert len(loop) <= MAX_OUTLINE_POINTS
    start = time.perf_counter()
    pieces = convex_pieces(loop)
    assert time.perf_counter() - start < 1.0
    assert pieces is None or len(pieces) <= MAX_OUTLINE_PIECES


def test_dents_de_scie_de_400_points_replient_sur_la_boite() -> None:
    loop = _sawtooth(400)
    start = time.perf_counter()
    assert convex_pieces(loop) is None
    assert time.perf_counter() - start < 1.0


def test_plus_de_points_que_le_plafond_donne_none() -> None:
    loop = tuple(
        (
            50.0 * math.cos(2 * math.pi * i / (MAX_OUTLINE_POINTS + 1)),
            50.0 * math.sin(2 * math.pi * i / (MAX_OUTLINE_POINTS + 1)),
        )
        for i in range(MAX_OUTLINE_POINTS + 1)
    )
    assert convex_pieces(loop) is None


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_coordonnees_non_finies_refusees(bad: float) -> None:
    assert convex_pieces(((0.0, 0.0), (10.0, 0.0), (10.0, bad), (0.0, 10.0))) is None


def test_contour_en_listes_et_entiers_accepte_par_la_feuillure() -> None:
    """La pièce logée peut porter des listes ou des entiers : la clé du cache reste hachable."""
    loop = [[int(x), int(y)] for x, y in BRACE]
    guest = replace(brace(), footprint=(loop,))  # type: ignore[arg-type]
    plan = RABBET.plan(side(), guest, RabbetParams())
    assert _volume(plan.host_cuts) == pytest.approx(BRACE_AREA * 11.0, rel=1e-6)


def test_trop_de_morceaux_replie_sur_la_boite() -> None:
    teeth = tuple(
        pt
        for i in range(MAX_OUTLINE_PIECES + 2)
        for pt in ((10.0 * i + 5, 20.0), (10.0 * i + 10, 0.0))
    )
    loop = ((0.0, 0.0), *teeth[1:], (10.0 * (MAX_OUTLINE_PIECES + 2) + 5, 20.0), (0.0, 20.0))
    pieces = convex_pieces(loop)
    assert pieces is None or len(pieces) <= MAX_OUTLINE_PIECES
    guest = replace(brace(), footprint=(loop,))
    plan = RABBET.plan(side(), guest, RabbetParams())
    assert len(plan.host_cuts) <= MAX_OUTLINE_PIECES


def test_reinitialiser_le_cache_des_plans_vide_celui_des_contours(
    plan_cache: types.ModuleType,
) -> None:
    convex_pieces(BRACE)
    assert convex_pieces.cache_info().currsize > 0
    plan_cache.reset_plan_cache()
    assert convex_pieces.cache_info().currsize == 0
