# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblages sur une pièce qui porte un usinage (demande de jv du 2026-12-18).

Chaque type d'assemblage du registre (``MONTAGES``, les treize) est posé sur une pièce percée, dans
les deux ordres : perçage puis assemblage, assemblage puis perçage. Les deux pièces gardent le
volume attendu (celui de l'assemblage, moins le trou), une seule forme valide, et le perçage reste
dans ``Machinings``.
Suivent : perçage de la pièce invitée, assemblage posé sur la pièce usinée elle-même,
suppressions, annulation et réouverture du fichier.
"""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.integration.types_assemblages import (
    HALF_LAP,
    MONTAGES,
    TONGUE_GROOVE,
    Montage,
    Scenario,
    assemble,
    blanks,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

HOLE_RADIUS = 4.0  # perçage par défaut : Ø 8 débouchant, au centre de la face Z+
HALF_LAP_DEPTH = 11.0  # le centre de la traverse hôte du mi-bois est dans l'entaille


# Types dont les deux pièces ne sont pas percées chacune : l'assemblage n'a qu'une pièce, dont le
# perçage de l'invitée est celui de l'hôte.
ONE_PIECE = {
    kind: "une seule pièce : pas d'invitée distincte à percer"
    for kind, scenario in MONTAGES.items()
    if scenario.single
}
BOTH_PIECES = [scenario for kind, scenario in MONTAGES.items() if kind not in ONE_PIECE]


def test_exclusion_des_pieces_seules() -> None:
    assert set(ONE_PIECE) == {JointKind.FOOT, JointKind.SHELF_PINS}


def _hole(scenario: Scenario, piece: str = "host") -> float:
    """Volume du trou par défaut dans la pièce ``piece`` du montage : sur toute l'épaisseur,
    sauf au centre de la croix à mi-bois, où il reste la moitié de la matière."""
    size = scenario.host[0] if piece == "host" or scenario.guest is None else scenario.guest[0]
    depth = size[2] - (HALF_LAP_DEPTH if scenario is HALF_LAP else 0.0)
    return math.pi * HOLE_RADIUS**2 * depth


def _check(montage: Montage, host_hole: float = 0.0, guest_hole: float = 0.0) -> None:
    """Volumes de l'assemblage moins les trous ; pièces usinées valides, d'un seul solide."""
    scenario = montage.scenario
    guest_hole = host_hole if scenario.single else guest_hole  # la même pièce
    expected = (scenario.host_volume - host_hole, scenario.guest_volume - guest_hole)
    assert montage.volumes() == pytest.approx(expected, rel=1e-6)
    for blank in (montage.host, montage.guest):
        machined = api.machined_part_of(blank)
        assert machined.isValid() and len(machined.Shape.Solids) == 1
        assert machined.Placement == blank.Placement
    assert montage.joint.isValid()


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=lambda s: s.name)
def test_percage_puis_assemblage(document: Any, scenario: Scenario) -> None:
    host, guest = blanks(document, scenario)
    drilling = api.make_drilling(host)
    montage = assemble(scenario, host, guest)
    _check(montage, _hole(scenario))
    assert list(api.machined_part_of(host).Machinings) == [drilling]


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=lambda s: s.name)
def test_assemblage_puis_percage(document: Any, scenario: Scenario) -> None:
    montage = assemble(scenario, *blanks(document, scenario))
    drilling = api.make_drilling(montage.host)
    document.recompute()
    _check(montage, _hole(scenario))
    assert list(api.machined_part_of(montage.host).Machinings) == [drilling]


@pytest.mark.parametrize("scenario", BOTH_PIECES, ids=lambda s: s.name)
def test_les_deux_pieces_percees(document: Any, scenario: Scenario) -> None:
    host, guest = blanks(document, scenario)
    api.make_drilling(host)
    api.make_drilling(guest)
    montage = assemble(scenario, host, guest)
    _check(montage, _hole(scenario), _hole(scenario, "guest"))
    for blank in (host, guest):
        assert len(api.machined_part_of(blank).Machinings) == 1


def test_assemblage_pose_sur_la_piece_usinee(document: Any) -> None:
    """L'utilisateur choisit la pièce usinée (ce qu'il voit) plutôt que sa brute."""
    host, guest = blanks(document, TONGUE_GROOVE)
    api.make_drilling(host)
    joint = api.make_tongue_groove(api.machined_part_of(host), guest)
    _check(Montage(TONGUE_GROOVE, host, guest, joint), _hole(TONGUE_GROOVE))


def test_suppressions_de_l_usinage_puis_de_l_assemblage(document: Any) -> None:
    montage = assemble(TONGUE_GROOVE, *blanks(document, TONGUE_GROOVE))
    drilling = api.make_drilling(montage.host)
    api.remove_machining(drilling)
    _check(montage)  # l'assemblage reste entier
    assert api.machined_part_of(montage.host) is not None  # la rainure la garde
    drilling = api.make_drilling(montage.host)
    document.removeObject(montage.joint.Name)
    document.recompute()
    machined = api.machined_part_of(montage.host)
    assert list(machined.Machinings) == [drilling]
    size = TONGUE_GROOVE.host[0]
    plain = size[0] * size[1] * size[2] - _hole(TONGUE_GROOVE)
    assert machined.Shape.Volume == pytest.approx(plain, rel=1e-6)


def test_annuler_le_percage_garde_l_assemblage(document: Any) -> None:
    document.UndoMode = 1
    montage = assemble(TONGUE_GROOVE, *blanks(document, TONGUE_GROOVE))
    api.make_drilling(montage.host)
    document.undo()
    document.recompute()
    _check(montage)
    assert not list(api.machined_part_of(montage.host).Machinings)


def test_reouverture_garde_assemblage_et_percage(
    document: Any, rouvrir: Callable[[Any], Any]
) -> None:
    host, guest = blanks(document, TONGUE_GROOVE)
    api.make_drilling(host)
    assemble(TONGUE_GROOVE, host, guest)
    names = host.Name, guest.Name
    reopened = rouvrir(document)
    reopened.recompute()
    host, guest = (reopened.getObject(name) for name in names)
    machined = api.machined_part_of(host)
    joints = [obj for obj in reopened.Objects if obj.TypeId == "Part::FeaturePython"]
    assert len(machined.Machinings) == 1 and joints
    expected = TONGUE_GROOVE.host_volume - _hole(TONGUE_GROOVE)
    assert machined.Shape.Volume == pytest.approx(expected, rel=1e-6)
    guest_volume = api.machined_part_of(guest).Shape.Volume
    assert guest_volume == pytest.approx(TONGUE_GROOVE.guest_volume, rel=1e-6)
    App.closeDocument(reopened.Name)
