# SPDX-License-Identifier: LGPL-2.1-or-later
"""Liens de faces déclarés par chaque assemblage (ADR 0074, lot RA-c) : faces désignées par leur
sens dans le repère de chaque pièce brute, jamais par un nom d'élément."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.geometry import Axis, PlacedBlock
from freecad.menuiserie.core.joints import JointKind, LocalLink, coplanar_links, strategy_for
from freecad.menuiserie.core.joints.dovetail import DovetailParams
from freecad.menuiserie.core.joints.dowels import DowelParams
from freecad.menuiserie.core.joints.feet import FootParams
from freecad.menuiserie.core.joints.half_lap import HalfLapParams
from freecad.menuiserie.core.joints.hinges import HingeParams
from freecad.menuiserie.core.joints.miter import MiterParams
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.rabbet import RabbetParams
from freecad.menuiserie.core.joints.shelf_pins import ShelfPinsParams
from freecad.menuiserie.core.joints.slides import SlideParams
from freecad.menuiserie.core.joints.slots import SlotParams
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from tests.unit.aides_assemblages import block, dovetail_corner, miter_corner, rail, stile

Y_POS, X_NEG = Axis.Y_POS, Axis.X_NEG


def links(
    kind: JointKind, host: PlacedBlock, guest: PlacedBlock, params: object
) -> tuple[LocalLink, ...]:
    return strategy_for(kind).face_links(host, guest, params)


CONTACT_KINDS = [
    (JointKind.MORTISE_TENON, MortiseTenonParams()),
    (JointKind.TONGUE_GROOVE, TongueGrooveParams()),
    (JointKind.RABBET, RabbetParams()),
    (JointKind.DOWELS, DowelParams()),
    (JointKind.HALF_LAP, HalfLapParams()),
    (JointKind.DOVETAIL, DovetailParams()),
    (JointKind.LOOSE_TENON, SlotParams()),
    (JointKind.BISCUIT, SlotParams()),
]


@pytest.mark.parametrize(("kind", "params"), CONTACT_KINDS)
def test_contact_relie_la_face_de_l_invitee_a_celle_de_l_hote(
    kind: JointKind, params: object
) -> None:
    """Bout de la traverse contre le chant du montant : la face +Y de l'hôte et le bout -X de
    l'invitée (tournée de 90°) gardent leur écart (nul)."""
    assert links(kind, stile(), rail(), params) == (LocalLink(Y_POS, X_NEG),)


def test_contact_face_contre_face() -> None:
    host, guest = dovetail_corner()
    (link,) = links(JointKind.DOVETAIL, host, guest, DovetailParams())
    assert link.host_face is Axis.Z_POS
    assert link.guest_face.index == 0  # le bout de l'invitée
    assert link.gap == 0.0
    assert not link.optional


def test_superposition_relie_le_bout_a_la_face_d_entree_de_l_hote() -> None:
    """Traverse dessinée hors tout, 10 mm dans le montant (ADR 0016) : son bout ~ la face +Y de
    l'hôte, d'où elle vient, avec la profondeur gardée."""
    (link,) = links(JointKind.MORTISE_TENON, stile(), rail(y=50.0), MortiseTenonParams())
    assert (link.host_face, link.guest_face) == (Y_POS, X_NEG)
    assert link.gap == pytest.approx(-10.0)


def test_pieces_ecartees_ou_en_biais_sans_lien() -> None:
    apart = rail(y=80.0)
    skew = block((280.0, 60.0, 22.0), (60.0, 60.0, 0.0), 30.0)
    for guest in (apart, skew):
        assert links(JointKind.MORTISE_TENON, stile(), guest, MortiseTenonParams()) == ()
        assert links(JointKind.MITER, stile(), guest, MiterParams()) == ()


def test_onglet_faces_exterieures_a_fleur() -> None:
    host, guest = miter_corner()
    found = links(JointKind.MITER, host, guest, MiterParams())
    # bout de l'hôte (x = 0) à fleur de la face extérieure de l'invitée, et inversement
    assert found == (LocalLink(Axis.X_NEG, Axis.Y_POS), LocalLink(Axis.Y_NEG, Axis.X_NEG))


def test_onglet_au_contact_donne_le_contact() -> None:
    assert links(JointKind.MITER, stile(), rail(), MiterParams()) == (LocalLink(Y_POS, X_NEG),)


def test_onglet_qui_n_est_plus_a_fleur_sans_lien() -> None:
    host = block((500.0, 60.0, 20.0))
    guest = block((500.0, 60.0, 20.0), (60.0, 0.0, 5.0), 90.0)  # décalée en épaisseur
    assert links(JointKind.MITER, host, guest, MiterParams()) == ()


def test_coulisse_garde_le_jeu() -> None:
    host = block((500.0, 300.0, 19.0))
    guest = block((450.0, 150.0, 16.0), (0.0, 50.0, 19.0 + 12.7))
    (link,) = links(JointKind.DRAWER_SLIDE, host, guest, SlideParams())
    assert (link.host_face, link.guest_face) == (Axis.Z_POS, Axis.Z_NEG)
    assert link.gap == pytest.approx(12.7)


def test_coulisse_cotes_confondus_sans_lien() -> None:
    side = block((500.0, 300.0, 19.0))
    assert links(JointKind.DRAWER_SLIDE, side, side, SlideParams()) == ()


def test_taquets_et_pieds_sans_lien() -> None:
    panel = block((600.0, 400.0, 19.0))
    assert links(JointKind.SHELF_PINS, panel, stile(), ShelfPinsParams()) == ()
    assert links(JointKind.FOOT, panel, panel, FootParams()) == ()


def test_charnieres_sans_lien() -> None:
    assert links(JointKind.HINGE, stile(), stile(), HingeParams()) == ()


def test_chaque_type_declare_ses_liens() -> None:
    for kind in JointKind:
        assert callable(strategy_for(kind).face_links)


# --- Liens facultatifs « à fleur » ---------------------------------------------------------


def test_faces_coplanaires_de_pieces_assemblees() -> None:
    """Traverse et montant de même épaisseur, à fleur dessous et dessus : liens facultatifs."""
    found = coplanar_links(stile(), rail())
    assert LocalLink(Axis.Z_NEG, Axis.Z_NEG, optional=True) in found
    assert LocalLink(Axis.Z_POS, Axis.Z_POS, optional=True) in found
    assert all(link.optional for link in found)


def test_faces_non_coplanaires_sans_lien_facultatif() -> None:
    thin = block((280.0, 60.0, 10.0), (60.0, 60.0, 4.0), 90.0)
    found = coplanar_links(stile(), thin)
    assert all(link.host_face.index != 2 for link in found)


def test_pieces_ecartees_ou_en_biais_sans_lien_facultatif() -> None:
    assert coplanar_links(stile(), rail(y=80.0)) == ()
    assert coplanar_links(stile(), block((280.0, 60.0, 22.0), (60.0, 60.0, 0.0), 30.0)) == ()
