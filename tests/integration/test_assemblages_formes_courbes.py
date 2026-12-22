# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rainure, feuillure et tourillons sur une pièce en bois cintrée (audit des tests, lot 3).

Comme le tenon-mortaise (``test_piece_en_bois_matiere``) : un usinage dont la matière manque, sur
la face courbe de la traverse galbée, avertit sans refuser ; sur le chant plat de la pièce, aucun
avertissement et l'usinage enlève exactement le volume attendu.

La traverse galbée (720 x 95 x 45) a son chant y = 0 plan et son chant y = 95 creusé d'un arc de
15 mm de flèche : la matière s'arrête à y = 80 au milieu et monte à y = 95 aux bouts.
"""

from __future__ import annotations

import importlib
import math
from typing import Any

import pytest

from tests.integration.cadre import stale_or_invalid
from tests.integration.pieces_galbees import (
    curved_rail,
    machined_volume,
    shaped,
    wood_at,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

IDENTITY = App.Placement()


def warnings_of(report: Any) -> list[str]:
    """Avertissements de la vue rapport sur la matière manquante."""
    return [text for text in report.de_niveau("Warning") if "manque" in text]


def rail(document: Any) -> Any:
    host = shaped(curved_rail(document), "H")
    assert (host.Length.Value, host.Width.Value, host.Thickness.Value) == pytest.approx(
        (720.0, 95.0, 45.0), abs=1e-3
    )
    return host


def board(document: Any, size: tuple[float, float, float], x: float, y: float, z: float) -> Any:
    """Planche de bois ``size`` aux axes de la traverse, de coin (x, y, z)."""
    return wood_at(document, size, App.Placement(App.Vector(x, y, z), App.Rotation()), "I")


# --- Rainure-languette ----------------------------------------------------------------------


def test_rainure_sur_le_chant_courbe_avertit_sans_refus(document: Any, vue_rapport: Any) -> None:
    host = rail(document)
    guest = board(document, (720.0, 30.0, 20.0), 0, 95, 12)
    joint = api.make_tongue_groove(host, guest)
    messages = warnings_of(vue_rapport)
    assert messages, "la rainure s'ouvre dans l'arc du chant"
    assert all(str(joint.Label) in text and "« H »" in text for text in messages)
    assert joint.isValid() and api.machined_part_of(host).isValid()
    assert stale_or_invalid(document) == []


def test_rainure_sur_le_chant_plat_enleve_exactement_le_volume_de_la_rainure(
    document: Any, vue_rapport: Any
) -> None:
    """Chant y = 0 plan : rainure filante de 11 mm de fond sur 7 mm (le tiers de 20 mm)."""
    host = rail(document)
    guest = board(document, (720.0, 30.0, 20.0), 0, -30, 12)
    joint = api.make_tongue_groove(host, guest)
    assert warnings_of(vue_rapport) == []
    assert machined_volume(host) == pytest.approx(host.Shape.Volume - 720 * 11 * 7, rel=1e-6)
    assert machined_volume(guest) == pytest.approx(720 * 30 * 20 + 720 * 10 * 7, rel=1e-6)
    assert joint.isValid() and stale_or_invalid(document) == []


# --- Feuillure ------------------------------------------------------------------------------


def test_feuillure_sur_le_chant_courbe_avertit_sans_refus(document: Any, vue_rapport: Any) -> None:
    host = rail(document)
    guest = board(document, (720.0, 40.0, 10.0), 0, 70, 0)  # chevauche y = 70..95
    joint = api.make_rabbet(host, guest)
    messages = warnings_of(vue_rapport)
    assert messages, "la feuillure s'étend sur l'arc du chant"
    assert all(str(joint.Label) in text and "« H »" in text for text in messages)
    assert joint.isValid() and api.machined_part_of(host).isValid()
    assert stale_or_invalid(document) == []


def test_feuillure_sur_le_chant_plat_enleve_exactement_le_volume_de_la_feuillure(
    document: Any, vue_rapport: Any
) -> None:
    host = rail(document)
    guest = board(document, (720.0, 40.0, 10.0), 0, -30, 0)  # chevauche y = 0..10
    joint = api.make_rabbet(host, guest)
    assert warnings_of(vue_rapport) == []
    assert machined_volume(host) == pytest.approx(host.Shape.Volume - 720 * 10 * 10, rel=1e-6)
    assert machined_volume(guest) == pytest.approx(720 * 40 * 10, rel=1e-6)
    assert joint.isValid() and stale_or_invalid(document) == []


# --- Tourillons -----------------------------------------------------------------------------


def dowel_holes_volume(joint: Any, depth: float) -> float:
    """Volume des perçages de l'hôte : un cylindre Ø 10 par tourillon, de ``depth`` mm."""
    return len(joint.Shape.Solids) * math.pi * 5**2 * depth


def test_tourillons_sur_le_chant_courbe_avertissent_sans_refus(
    document: Any, vue_rapport: Any
) -> None:
    host = rail(document)
    guest = board(document, (300.0, 30.0, 20.0), 200, 95, 12)
    joint = api.make_dowels(host, guest)
    messages = warnings_of(vue_rapport)
    assert messages, "des perçages s'ouvrent dans le vide de l'arc"
    assert all(str(joint.Label) in text and "« H »" in text for text in messages)
    assert joint.isValid() and api.machined_part_of(host).isValid()
    assert stale_or_invalid(document) == []


def test_tourillons_sur_le_chant_plat_percent_exactement_les_trous(
    document: Any, vue_rapport: Any
) -> None:
    """Tourillons Ø 10 x 40 (planche de 20 mm), perçages de 20 + 1 mm dans chaque pièce."""
    host = rail(document)
    guest = board(document, (300.0, 30.0, 20.0), 200, -30, 12)
    joint = api.make_dowels(host, guest)
    assert warnings_of(vue_rapport) == []
    count = len(joint.Shape.Solids)
    assert count == 4  # contact de 300 mm, Ø 10 à 20 mm du bord, entraxe 128 mm au plus
    holes = dowel_holes_volume(joint, 21)
    assert machined_volume(host) == pytest.approx(host.Shape.Volume - holes, rel=1e-6)
    assert machined_volume(guest) == pytest.approx(300 * 30 * 20 - holes, rel=1e-6)
    assert joint.isValid() and stale_or_invalid(document) == []
