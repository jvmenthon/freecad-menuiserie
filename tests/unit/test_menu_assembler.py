# SPDX-License-Identifier: LGPL-2.1-or-later
"""« Assembler… » du tableau de vérification, avec FreeCAD et Qt doublés."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import SHAPE_STUBS, imported_with_stubs


@pytest.fixture
def actions() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text
    stubs["PySide"].QtGui.QDockWidget = type("QDockWidget", (), {})
    with imported_with_stubs("freecad.menuiserie.gui.interference_actions", stubs) as module:
        yield module


@pytest.mark.xfail(
    strict=True,
    raises=TypeError,
    reason="revue : paire avec un lien (copie de répétition), ordered_roles lève TypeError",
)
def test_paire_avec_un_lien_sans_exception(actions: Any) -> None:
    """Les copies liées sont vérifiées sous leur nom de lien : aucune commande d'assemblage n'est
    active sur elles, « Assembler… » ne doit rien faire, sans exception (comme avant)."""
    link = SimpleNamespace(Name="Link", Label="Étagère 2", TypeId="App::Link")
    document = SimpleNamespace(Name="Doc", getObject=lambda _name: link)
    actions.Gui.Command.get.return_value.isActive.return_value = False
    actions.QtGui.QMenu.return_value.isEmpty.return_value = True
    assert actions.assemble(document, ("Link", "Link001"), None) is False


def test_chaque_commande_du_menu_a_son_essai(actions: Any) -> None:
    from freecad.menuiserie.features.joints import availability

    assert set(actions.ASSEMBLY_COMMANDS.values()) == set(availability._CLASSES)
