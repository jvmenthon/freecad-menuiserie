# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feuillure, mi-bois, onglet, queue d'aronde et tourillons entre pièces en biais dans FreeCAD
(ADR 0034, lot S) : pièces usinées valides, un seul solide, volumes conformes au plan de ``core``
appliqué par des booléennes aux boîtes brutes (cohérence du document avec ``core`` ; les volumes
du plan lui-même sont vérifiés par les tests unitaires de biais)."""

from __future__ import annotations

import importlib
import math
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import PlacedBlock
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.dovetail import DovetailParams
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.half_lap import HalfLapParams
from freecad.menuiserie.core.joints.miter import MiterParams
from freecad.menuiserie.core.joints.rabbet import RabbetParams
from tests.etat_objets import objet_casse, objet_invalide, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.test_assemblage_biais import placement_of
from tests.integration.types_assemblages import wood
from tests.unit.aides_assemblages import block, placed, rotation_z
from tests.unit.aides_biais import (
    product,
    rotation_x,
    rotation_y,
    stile_block,
    tilted_rail,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = importlib.import_module("freecad.menuiserie.api")
solids = importlib.import_module("freecad.menuiserie.features.solids")


def size_of(piece: PlacedBlock) -> tuple[float, float, float]:
    box = piece.dimensions
    return (box.length, box.width, box.thickness)


def blank_shape(piece: PlacedBlock) -> Any:
    """Boîte brute de ``piece`` dans son repère local."""
    return Part.makeBox(*size_of(piece))


def expected_volumes(
    plan: Any, host_block: PlacedBlock, guest_block: PlacedBlock
) -> tuple[Any, Any]:
    """Volumes que donne le plan de ``core`` appliqué par des booléennes aux boîtes brutes : les
    enlèvements qui débordent de la matière (surépaisseur de coupe, queues, plan qui sort de
    l'hôte) n'ôtent que ce qui est dans la pièce, ce que ne donne pas la somme de leurs volumes."""
    host = blank_shape(host_block)
    for solid in plan.host_cuts:
        host = host.cut(solids.solid_shape(solid))
    guest = blank_shape(guest_block)
    for solid in plan.guest_trims:
        guest = guest.cut(solids.solid_shape(solid))
    for solid in plan.guest_additions:
        guest = guest.fuse(solids.solid_shape(solid))
    for solid in plan.guest_cuts:
        guest = guest.cut(solids.solid_shape(solid))
    return host.Volume, guest.Volume


def check(
    document: Any,
    kind: JointKind,
    params: Any,
    host_block: PlacedBlock,
    guest_block: PlacedBlock,
    make: Any,
) -> None:
    host = wood(document, "H", size_of(host_block), placement_of(host_block))
    guest = wood(document, "I", size_of(guest_block), placement_of(guest_block))
    document.recompute()
    joint = make(host, guest)
    document.recompute()
    assert not objet_casse(joint), raison_casse(joint)
    plan = strategy_for(kind).plan(host_block, guest_block, params)
    host_volume, guest_volume = expected_volumes(plan, host_block, guest_block)
    host_shape = api.machined_part_of(host).Shape
    guest_shape = api.machined_part_of(guest).Shape
    assert len(host_shape.Solids) == len(guest_shape.Solids) == 1
    assert host_shape.isValid() and guest_shape.isValid()
    assert host_shape.Volume == pytest.approx(host_volume, rel=1e-6)
    assert guest_shape.Volume == pytest.approx(guest_volume, rel=1e-6)
    # Le plan n'est pas vide : chaque assemblage de ce fichier creuse ou coupe l'hôte.
    assert host_volume < math.prod(size_of(host_block))
    assert stale_or_invalid(document) == []


def test_feuillure_en_biais(document: Any) -> None:
    host = placed((600.0, 60.0, 22.0), rotation_z(0.0), (0.0, 0.0, 0.0))
    guest = placed((50.0, 20.0, 22.0), rotation_z(30.0), (300.0, 10.0, 0.0))
    check(document, JointKind.RABBET, RabbetParams(), host, guest, api.make_rabbet)


def test_mi_bois_en_biais(document: Any) -> None:
    host = placed((300.0, 40.0, 20.0), rotation_z(0.0), (0.0, 0.0, 0.0))
    angle = math.radians(30.0)
    base = (
        150.0 - (150.0 * math.cos(angle) - 20.0 * math.sin(angle)),
        20.0 - (150.0 * math.sin(angle) + 20.0 * math.cos(angle)),
        0.0,
    )
    guest = placed((300.0, 40.0, 20.0), rotation_z(30.0), base)
    check(document, JointKind.HALF_LAP, HalfLapParams(), host, guest, api.make_half_lap)


@pytest.mark.parametrize("degrees", [60.0, 120.0])
def test_onglet_en_biais(document: Any, degrees: float) -> None:
    angle = math.radians(degrees)
    base = (
        -100.0 * math.cos(angle) + 40.0 * math.sin(angle),
        -100.0 * math.sin(angle) - 40.0 * math.cos(angle),
        0.0,
    )
    host = placed((500.0, 40.0, 20.0), rotation_z(0.0), (-100.0, 0.0, 0.0))
    guest = placed((500.0, 40.0, 20.0), rotation_z(degrees), base)
    check(document, JointKind.MITER, MiterParams(), host, guest, api.make_miter)


@pytest.mark.parametrize("degrees", [10.0, 30.0])
def test_queue_d_aronde_en_biais(document: Any, degrees: float) -> None:
    size = (400.0, 150.0, 18.0)
    guest = placed(size, product(rotation_x(degrees), rotation_y(-90.0)), (18.0, 0.0, 18.0))
    check(document, JointKind.DOVETAIL, DovetailParams(), block(size), guest, api.make_dovetail)


def test_tourillons_en_biais_volumes_conformes_au_plan(document: Any) -> None:
    check(
        document,
        JointKind.DOWELS,
        DowelParams(),
        stile_block(),
        tilted_rail(10.0),
        api.make_dowels,
    )


def test_feuillure_en_biais_qui_coupe_l_hote_en_deux_est_refusee(document: Any) -> None:
    # Mêmes pièces que ``test_la_feuillure_en_biais_refuse_une_piece_qui_coupe_l_hote_en_deux``
    # (``core``) : le plan est refusé avec ``NO_MATERIAL_LEFT``.
    host_block = stile_block()
    guest_block = placed((300.0, 20.0, 22.0), rotation_z(30.0), (230.0, -50.0, 0.0))
    host = wood(document, "H", size_of(host_block), placement_of(host_block))
    guest = wood(document, "I", size_of(guest_block), placement_of(guest_block))
    document.recompute()
    # Pas de ``ValueError`` : l'assemblage est créé puis défait au recalcul (ADR 0077, R2 de
    # la spécification), jamais une forme en deux morceaux.
    joint = api.make_rabbet(host, guest)
    document.recompute()
    assert objet_casse(joint)
    assert "part en part" in raison_casse(joint)
    machined = api.machined_part_of(host)
    assert not objet_invalide(machined)
    # Pas de forme précédente à garder (assemblage défait dès sa création) : la pièce usinée garde
    # la forme brute de l'hôte, un solide valide (ADR 0077), jamais vide ni en deux morceaux.
    assert not machined.Shape.isNull()
    assert machined.Shape.isValid()
    assert len(machined.Shape.Solids) == 1
    assert machined.Shape.Volume == pytest.approx(math.prod(size_of(host_block)), abs=1e-3)
