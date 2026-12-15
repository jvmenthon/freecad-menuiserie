# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conteneur des guides de l'aimant (``guide_container``, mineur e11) : seuls les Std Parts
propres d'un ensemble sont transparents, pas un ``App::Part`` de l'utilisateur."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


class Node:
    """Objet simulé : un nom et son conteneur."""

    def __init__(self, name: str, parent: Node | None = None) -> None:
        self.name = name
        self.parent = parent

    def getParentGeoFeatureGroup(self) -> Node | None:
        return self.parent


@pytest.fixture(name="container")
def container_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.furniture_container")


def chain(container: Any, monkeypatch: pytest.MonkeyPatch, *, own: bool) -> types.SimpleNamespace:
    """pièce -> Std Part de l'ensemble -> ``App::Part`` de l'utilisateur -> racine."""
    user = Node("user")
    std = Node("std", user)
    part = Node("part", std)
    furniture = Node("furniture", std)
    monkeypatch.setattr(
        container,
        "carried_furniture",
        lambda c: furniture if c is std else (Node("autre") if c is user else None),
    )
    monkeypatch.setattr(
        container, "own_std_part", lambda f: std if own and f is furniture else None
    )
    return types.SimpleNamespace(part=part, std=std, user=user, furniture=furniture)


def test_le_std_part_propre_est_transparent(
    container: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    nodes = chain(container, monkeypatch, own=True)
    # le Std Part propre est franchi ; le conteneur de l'utilisateur, qui range un ensemble sans
    # en être le Std Part propre, est gardé
    assert container.guide_container(nodes.part) is nodes.user


def test_un_std_part_de_l_utilisateur_n_est_pas_transparent(
    container: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    nodes = chain(container, monkeypatch, own=False)  # le Std Part n'est pas propre à l'ensemble
    assert container.guide_container(nodes.part) is nodes.std


def test_sans_conteneur_la_racine(container: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(container, "carried_furniture", lambda _c: None)
    assert container.guide_container(Node("part")) is None
