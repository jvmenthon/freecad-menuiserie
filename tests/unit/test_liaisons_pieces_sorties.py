# SPDX-License-Identifier: LGPL-2.1-or-later
"""Régression (CI d'intégration de 9b4a64b) : une liaison de l'atelier qui cite une pièce sortie de
l'ensemble reste une liaison de l'atelier, donc elle est retirée ou recalculée, jamais prise pour
une formule de l'utilisateur. La pièce citée n'est plus membre au moment où les voisines sont
relues (``detach_members`` puis ``relink_remaining``)."""

from __future__ import annotations

from collections.abc import Iterator
from types import ModuleType, SimpleNamespace

import pytest

from tests.unit.aides_freecad import simulated_freecad

RECORDED = {"Length": "<<Bureau>>.Width - D1.Thickness - Thickness"}


@pytest.fixture(name="bindings")
def bindings_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import furniture_bindings

        yield furniture_bindings


def neighbour(
    bindings: ModuleType, monkeypatch: pytest.MonkeyPatch, current: dict[str, str]
) -> tuple[SimpleNamespace, dict[str, str | None]]:
    """Voisine ``S1`` dont les expressions sont ``current`` ; ``D1``, citée, n'est plus membre."""
    written: dict[str, str | None] = {}
    piece = SimpleNamespace(Name="S1", PropertiesList=["FurnitureBindings"])
    monkeypatch.setattr(bindings, "member_expressions", lambda _obj: dict(current))
    monkeypatch.setattr(bindings, "_recorded", lambda _obj: dict(RECORDED))
    monkeypatch.setattr(bindings, "set_member_expression", lambda _o, p, t: written.update({p: t}))
    return piece, written


def test_liaison_citant_une_piece_sortie_est_retiree(
    bindings: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    piece, written = neighbour(bindings, monkeypatch, dict(RECORDED))
    bindings.remove_bindings(piece)
    assert written == {"Length": None}


def test_liaison_citant_une_piece_sortie_n_est_pas_une_formule_de_l_utilisateur(
    bindings: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    piece, _written = neighbour(bindings, monkeypatch, dict(RECORDED))
    assert bindings.workshop_expressions(piece) == RECORDED
