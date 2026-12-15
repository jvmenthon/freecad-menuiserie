# SPDX-License-Identifier: LGPL-2.1-or-later
"""Charnières et liste d'achat : valeurs limites, invalides et regroupement (revue testeur #250)."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.cutlist import (
    FRENCH_CSV,
    Hardware,
    HardwareKind,
    build_cut_list,
    to_csv,
    to_html,
)
from freecad.menuiserie.core.geometry import JointError
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.hinges import HingeParams
from tests.unit.test_charnieres import door, inset_door, side

HINGE = strategy_for(JointKind.HINGE)


@pytest.mark.parametrize("height", [900.0, 1600.0])
def test_seuils_exacts_sur_la_piece(height: float) -> None:
    values = HINGE.resolve(side(height), door(height), HingeParams())
    assert values.count == (2 if height == 900.0 else 3)
    assert values.positions[0] == 100.0 and values.positions[-1] == height - 100.0


@pytest.mark.parametrize("height", [900.5, 1600.5])
def test_juste_au_dessus_des_seuils(height: float) -> None:
    count = HINGE.resolve(side(height), door(height), HingeParams()).count
    assert count == (3 if height < 1000 else 4)


@pytest.mark.parametrize("bad", [{"count": 1}, {"count": -2}, {"cup_diameter": 0.0}])
def test_valeurs_invalides(bad: dict[str, Any]) -> None:
    with pytest.raises((JointError, ValueError)):
        HINGE.plan(side(), door(), HingeParams(**bad))


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf")])
def test_cotes_negatives_ou_non_finies(bad: float) -> None:
    with pytest.raises((JointError, ValueError)):
        HINGE.plan(side(), door(), HingeParams(cup_depth=bad))


def test_tres_grande_porte_et_porte_inseree_automatique() -> None:
    assert HINGE.resolve(side(5000.0), door(5000.0), HingeParams()).count == 4
    assert HINGE.resolve(side(), inset_door(), HingeParams()).count == 2


def test_liste_d_achat_charnieres_csv_et_html() -> None:
    items = [
        Hardware(HardwareKind.HINGE, 35.0, 13.0, 2, manufacturer="", reference="charniere-a"),
        Hardware(HardwareKind.HINGE, 35.0, 13.0, 3, manufacturer="", reference="charniere-a"),
        Hardware(HardwareKind.HINGE, 35.0, 13.0, 2),
    ]
    cut_list = build_cut_list([], items)
    assert [(h.reference, h.quantity) for h in cut_list.hardware] == [("", 2), ("charniere-a", 5)]
    assert "Charnière à cuvette;35;13;5;;charniere-a" in to_csv(cut_list, FRENCH_CSV)
    assert "charniere-a" in to_html(cut_list, lambda text: text, "t", "", "")
