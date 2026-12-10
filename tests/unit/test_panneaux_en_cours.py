# SPDX-License-Identifier: LGPL-2.1-or-later
"""Registre des panneaux de l'atelier en cours, un par clé (document sous FreeCAD 26.3,
ADR 0082) : ``gui.task_panels.active``, sans FreeCAD."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from freecad.menuiserie.gui.task_panels import active


@dataclass
class Panneau:
    closed: bool = False
    creating: bool = False

    def has_changes(self) -> bool:
        return False

    def accept(self) -> bool:
        return True

    def reject(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def vide() -> Iterator[None]:
    active.reset()
    yield
    active.reset()


def test_un_panneau_par_document() -> None:
    a, b = Panneau(), Panneau()
    active.register(a, "A")
    active.register(b, "B")
    assert active.current("A") is a
    assert active.current("B") is b
    active.unregister(a)
    assert active.current("A") is None
    assert active.current("B") is b


def test_cle_vide_avant_26_3() -> None:
    a, b = Panneau(), Panneau()
    active.register(a)
    active.register(b)
    assert active.current() is b
    active.unregister(a)  # remplacé : sans effet
    assert active.current() is b


def test_panneau_ferme_oublie() -> None:
    a = Panneau()
    active.register(a, "A")
    a.closed = True
    assert active.current("A") is None  # et oublié : un nouveau panneau peut prendre la clé
    b = Panneau()
    active.register(b, "A")
    assert active.current("A") is b
