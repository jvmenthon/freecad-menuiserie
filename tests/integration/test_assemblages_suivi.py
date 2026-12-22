# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feuillure, rainure-languette, mi-bois et onglet qui suivent leurs pièces (audit, lot 3).

Les pièces sont redimensionnées, déplacées loin (l'assemblage est défait, ADR 0077), remises en
place (il est refait) et la modification annulée : les volumes des deux pièces usinées sont exacts
à chaque étape. Montages posés dans le repère ``FRAME`` tourné.
"""

from __future__ import annotations

import importlib
from dataclasses import replace
from typing import Any

import pytest

from tests.etat_objets import objet_casse, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import (
    HALF_LAP,
    MITER,
    MITER_CUT,
    RABBET,
    TONGUE_GROOVE,
    Montage,
    build,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

FAR = App.Placement(App.Vector(5000, 0, 0), App.Rotation())
Volumes = tuple[float, float]


def assert_volumes(montage: Montage, expected: Volumes) -> None:
    """Volumes exacts des pièces usinées (hôte, invitée) et document sans objet périmé."""
    assert montage.volumes() == pytest.approx(expected, rel=1e-9)
    assert montage.joint.isValid()
    assert stale_or_invalid(montage.joint.Document) == []


def move_far_then_back(montage: Montage, reason: str, kept: Volumes, restored: Volumes) -> None:
    """Déplace l'invitée loin : assemblage défait pour ``reason``, pièces usinées inchangées
    (``kept``) ; la remet en place : assemblage refait aux volumes ``restored``."""
    document = montage.joint.Document
    start = App.Placement(montage.guest.Placement)
    montage.guest.Placement = FAR.multiply(start)
    document.recompute()
    assert reason in raison_casse(montage.joint)
    assert montage.joint.Undone == raison_casse(montage.joint)
    assert montage.joint.isValid()
    assert montage.volumes() == pytest.approx(kept, rel=1e-9)
    assert stale_or_invalid(document) == [montage.joint.Name]
    montage.guest.Placement = start
    document.recompute()
    assert not objet_casse(montage.joint) and montage.joint.Undone == ""
    assert_volumes(montage, restored)


def undo_property_change(montage: Montage, owner: Any, name: str, value: float) -> None:
    """Modifie ``owner.name`` dans une transaction puis l'annule : les volumes reviennent."""
    document = montage.joint.Document
    document.UndoMode = 1
    before = montage.volumes()
    old = getattr(owner, name)
    document.openTransaction("Modifier une pièce")
    setattr(owner, name, value)
    document.commitTransaction()
    document.recompute()
    assert montage.volumes() != pytest.approx(before)  # la modification agit
    document.undo()
    document.recompute()
    assert getattr(owner, name) == old
    assert montage.volumes() == pytest.approx(before, rel=1e-9)


# --- Feuillure ---------------------------------------------------------------------------------


def test_la_feuillure_suit_les_pieces(document: Any) -> None:
    """Joue 600 x 300 x 18, fond 600 x 400 x 6 qui la recouvre de 10 mm (y = 290)."""
    montage = build(document, RABBET)
    assert_volumes(montage, (600 * 300 * 18 - 600 * 10 * 6, 600 * 400 * 6))
    montage.host.Length = 500  # la feuillure filante suit la longueur de la joue
    document.recompute()
    assert_volumes(montage, (500 * 300 * 18 - 500 * 10 * 6, 600 * 400 * 6))
    montage.guest.Thickness = 8  # un fond plus épais : feuillure plus profonde
    document.recompute()
    assert_volumes(montage, (500 * 300 * 18 - 500 * 10 * 8, 600 * 400 * 8))
    montage.host.Width = 295  # la joue ne recouvre plus que 5 mm du fond
    document.recompute()
    narrow = (500 * 295 * 18 - 500 * 5 * 8, 600 * 400 * 8)
    assert_volumes(montage, narrow)
    move_far_then_back(montage, "ne se chevauchent pas", kept=narrow, restored=narrow)


def test_la_feuillure_refaite_apres_un_deplacement_retrouve_les_volumes_de_depart(
    document: Any,
) -> None:
    montage = build(document, RABBET)
    move_far_then_back(
        montage,
        "ne se chevauchent pas",
        kept=(RABBET.host_volume, RABBET.guest_volume),
        restored=(RABBET.host_volume, RABBET.guest_volume),
    )
    montage.assert_expected()


def test_annuler_le_redimensionnement_d_une_piece_de_la_feuillure(document: Any) -> None:
    montage = build(document, RABBET)
    undo_property_change(montage, montage.guest, "Thickness", 8)
    montage.assert_expected()


# --- Rainure-languette ------------------------------------------------------------------------


def test_la_rainure_suit_les_pieces(document: Any) -> None:
    """Deux planches 1000 x 100 x 22 chant contre chant ; rainure filante de 11 x 7 mm."""
    montage = build(document, TONGUE_GROOVE)
    assert_volumes(montage, (1000 * 100 * 22 - 1000 * 11 * 7, 1000 * 100 * 22 + 1000 * 10 * 7))
    montage.host.Length = 800  # rainure filante : toute la longueur de l'hôte ; languette : contact
    document.recompute()
    assert_volumes(montage, (800 * 100 * 22 - 800 * 11 * 7, 1000 * 100 * 22 + 800 * 10 * 7))
    montage.guest.Length = 600
    document.recompute()
    assert_volumes(montage, (800 * 100 * 22 - 800 * 11 * 7, 600 * 100 * 22 + 600 * 10 * 7))
    for part in (montage.host, montage.guest):
        part.Thickness = 28  # languette automatique au tiers : 9 mm
    document.recompute()
    thick = (800 * 100 * 28 - 800 * 11 * 9, 600 * 100 * 28 + 600 * 10 * 9)
    assert_volumes(montage, thick)
    move_far_then_back(montage, "ne se touchent pas", kept=thick, restored=thick)


def test_la_rainure_refaite_apres_un_deplacement_retrouve_les_volumes_de_depart(
    document: Any,
) -> None:
    montage = build(document, TONGUE_GROOVE)
    start = (TONGUE_GROOVE.host_volume, TONGUE_GROOVE.guest_volume)
    move_far_then_back(montage, "ne se touchent pas", kept=start, restored=start)
    montage.assert_expected()


def test_annuler_le_redimensionnement_d_une_piece_de_la_rainure(document: Any) -> None:
    montage = build(document, TONGUE_GROOVE)
    undo_property_change(montage, montage.host, "Length", 800)
    montage.assert_expected()


# --- Mi-bois et onglet « bout contre chant » ----------------------------------------------------

# ADR 0014 : la traverse posée bout contre le chant du montant est prolongée de sa largeur ; mêmes
# usinages que la croix (mi-bois) ou que la version dessinée hors tout (onglet).
HALF_LAP_CONTACT = replace(
    HALF_LAP,
    name="mi-bois en contact",
    guest=((280, 60, 22), (60, 60, 90)),
    host_volume=600 * 60 * 22 - 60 * 60 * 11,
    guest_volume=280 * 60 * 22 + 60 * 60 * 11,
)
MITER_CONTACT = replace(
    MITER,
    name="onglet en contact",
    guest=((440, 60, 20), (60, 60, 90)),
    host_volume=500 * 60 * 20 - MITER_CUT,
    guest_volume=440 * 60 * 20 + 60 * 60 * 20 - MITER_CUT,
)


@pytest.mark.parametrize("scenario", [HALF_LAP_CONTACT, MITER_CONTACT], ids=lambda s: s.name)
def test_bout_contre_chant_usine_comme_les_pieces_qui_se_chevauchent(
    document: Any, scenario: Any
) -> None:
    montage = build(document, scenario)
    montage.assert_expected()
    assert stale_or_invalid(document) == []


def test_mi_bois_en_contact_refait_apres_un_deplacement(document: Any) -> None:
    montage = build(document, HALF_LAP_CONTACT)
    expected = (HALF_LAP_CONTACT.host_volume, HALF_LAP_CONTACT.guest_volume)
    move_far_then_back(montage, "Mi-bois", kept=expected, restored=expected)


def test_onglet_en_contact_suit_la_largeur_de_l_invitee(document: Any) -> None:
    montage = build(document, MITER_CONTACT)
    montage.guest.Length = 340  # l'invitée raccourcie : le prolongement et l'onglet restent
    document.recompute()
    cut = MITER_CUT
    assert_volumes(montage, (500 * 60 * 20 - cut, 340 * 60 * 20 + 60 * 60 * 20 - cut))
