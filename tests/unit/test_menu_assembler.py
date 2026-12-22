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


LINK = SimpleNamespace(Name="Link", Label="Étagère 2", TypeId="App::Link")


@pytest.mark.parametrize("action", ["glue", "move_closer"])
def test_paire_avec_un_lien_refus_explique(
    actions: Any, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    from freecad.menuiserie.gui.commands import base

    refusals: list[str] = []
    monkeypatch.setattr(base, "report_refusal", refusals.append)
    monkeypatch.setattr(base, "close_transaction", MagicMock())
    monkeypatch.setattr(actions, "report_refusal", refusals.append)
    monkeypatch.setattr(actions.task_control, "dialog_open", lambda _doc: False)
    monkeypatch.setattr(actions.task_control, "open_transaction", MagicMock())
    document = SimpleNamespace(Name="Doc", getObject=lambda _name: LINK)
    assert getattr(actions, action)(document, ("Link", "Link001"), None) is False
    assert len(refusals) == 1
    assert "Étagère 2" in refusals[0]


@pytest.mark.parametrize(
    ("problem", "after_closing", "enabled", "tooltip"),
    [
        (None, False, True, None),
        ("ne se touchent pas", True, True, "Les pièces seront d'abord rapprochées."),
        ("ne se touchent pas", False, False, "ne se touchent pas"),
    ],
)
def test_entree_du_menu_selon_le_rapprochement(
    actions: Any,
    monkeypatch: pytest.MonkeyPatch,
    problem: str | None,
    after_closing: bool,
    enabled: bool,
    tooltip: str | None,
) -> None:
    name = next(iter(actions.ASSEMBLY_COMMANDS))
    monkeypatch.setattr(actions, "_menu_entries", lambda: [(name, "Type")])
    monkeypatch.setattr(actions, "closing_ways", lambda _host, _guest: ("move",))
    monkeypatch.setattr(actions, "kind_problem", lambda *_args: problem)
    monkeypatch.setattr(actions, "fits_once_closed", lambda *_args: after_closing)
    monkeypatch.setattr(actions, "plain_tooltip", str)
    actions._assembly_menu(None, object(), object())
    entry = actions.QtGui.QMenu.return_value.addAction.return_value
    assert (not entry.setEnabled.called) is enabled
    if tooltip is None:
        entry.setToolTip.assert_not_called()
    else:
        entry.setToolTip.assert_called_once_with(tooltip)
