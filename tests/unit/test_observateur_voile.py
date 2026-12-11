# SPDX-License-Identifier: LGPL-2.1-or-later
"""Observateur du voile de sélection (ADR 0086) : un objet en erreur n'empêche pas de traiter les
autres, les notifications d'une rafale sont regroupées, le retrait efface tous les voiles."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from tests.unit.aides_freecad import imported_with_stubs


@pytest.fixture(name="setup")
def fixture_setup() -> Iterator[tuple[Any, MagicMock, MagicMock]]:
    app, gui, pyside = MagicMock(), MagicMock(), MagicMock()
    app.ParamGet.return_value.GetUnsigned.return_value = 0x00ABFFFF
    stubs = {
        "FreeCAD": app,
        "FreeCADGui": gui,
        "PySide": pyside,
        "Part": MagicMock(),
        "pivy": MagicMock(),
    }
    with imported_with_stubs("freecad.menuiserie.gui.selection_veil", stubs) as module:
        yield module, app, pyside


def _appearances(fails: set[str]) -> tuple[dict[str, MagicMock], Any]:
    parts = {name: MagicMock(name=name) for name in ("A", "B", "C")}

    def appearance(key: tuple[str, str]) -> MagicMock:
        if key[1] in fails:
            raise ReferenceError("objet supprimé")
        return parts[key[1]]

    return parts, appearance


def test_un_objet_en_erreur_n_empeche_pas_de_voiler_les_autres(setup: Any) -> None:
    module, app, _ = setup
    parts, appearance = _appearances({"B"})
    veil = module.SelectionVeil()
    with patch.object(module, "_appearance", side_effect=appearance):
        veil._apply({("D", "A"), ("D", "B"), ("D", "C")})  # pylint: disable=protected-access
    parts["A"].veil.assert_called_once()
    parts["C"].veil.assert_called_once()
    assert app.Console.PrintError.called
    assert veil._veiled == {("D", "A"), ("D", "C")}  # pylint: disable=protected-access


def test_un_objet_en_erreur_n_empeche_pas_de_retirer_les_autres_voiles(setup: Any) -> None:
    module, _, _ = setup
    parts, appearance = _appearances({"A"})
    veil = module.SelectionVeil()
    veil._veiled = {("D", "A"), ("D", "C")}  # pylint: disable=protected-access
    with patch.object(module, "_appearance", side_effect=appearance):
        veil._apply(set())  # pylint: disable=protected-access
    parts["C"].unveil.assert_called_once()
    assert not veil._veiled  # pylint: disable=protected-access


def test_une_rafale_de_notifications_ne_fait_qu_une_mise_a_jour(setup: Any) -> None:
    module, _, pyside = setup
    veil = module.SelectionVeil()
    veil._installed = True  # pylint: disable=protected-access
    single_shot = pyside.QtCore.QTimer.singleShot
    single_shot.reset_mock()
    veil.addSelection("D", "A", "", (0, 0, 0))
    veil.addSelection("D", "B", "", (0, 0, 0))
    veil.clearSelection("D")
    assert single_shot.call_count == 1
    with patch.object(module, "_current_selection", return_value=set()):
        single_shot.call_args.args[1]()
    veil.removeSelection("D", "A", "")
    assert single_shot.call_count == 2


def test_le_retrait_efface_les_voiles_meme_si_freecad_echoue(setup: Any) -> None:
    module, _, _ = setup
    parts, appearance = _appearances(set())
    veil = module.SelectionVeil()
    veil._installed = True  # pylint: disable=protected-access
    veil._veiled = {("D", "A")}  # pylint: disable=protected-access
    module.Gui.Selection.removeObserver.side_effect = RuntimeError("déjà retiré")
    with (
        patch.object(module, "_appearance", side_effect=appearance),
        pytest.raises(RuntimeError),
    ):
        veil.uninstall()
    parts["A"].unveil.assert_called_once()
    assert not veil.installed
