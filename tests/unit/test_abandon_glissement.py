# SPDX-License-Identifier: LGPL-2.1-or-later
"""Abandon d'un glissement (audit de la PR #303, testeur M2) : ``Gesture.escape`` rend la pièce et
abandonne la transaction même si la restauration lève, et ``DragSession.abort`` ne lève jamais
(l'erreur est consignée dans la vue rapport). FreeCAD et PySide sont des doublures."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs

_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")
_ERRORS = [
    ReferenceError("détruite"),
    RuntimeError("disparue"),
    ValueError("à moitié détruite"),
    AttributeError("sans placement"),
    TypeError("type inattendu"),
]


@pytest.fixture(scope="module")
def modules() -> Iterator[SimpleNamespace]:
    stubs = {name: MagicMock() for name in _STUBS}
    warnings: list[str] = []
    stubs["FreeCAD"].Console.PrintWarning = warnings.append
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text
    with imported_with_stubs("freecad.menuiserie.gui.drag.session", stubs) as session:
        states = __import__("freecad.menuiserie.gui.drag.states", fromlist=["Gesture"])
        yield SimpleNamespace(session=session, states=states, warnings=warnings)


class FakeTarget:
    """Cible dont la restauration lève ``error`` (ou rien) ; transactions notées."""

    def __init__(self, error: Exception | None) -> None:
        self.error = error
        self.document = MagicMock()

    def restore(self, memento: object) -> None:
        del memento
        if self.error is not None:
            raise self.error


class FakeSession:
    def __init__(self) -> None:
        self.swallow_release = False
        self.left = 0

    def leave(self) -> None:
        self.left += 1


def gesture(modules: SimpleNamespace, error: Exception | None, *, own: bool = True) -> Any:
    target = FakeTarget(error)
    return modules.states.Gesture(MagicMock(), (0, 0), own, target), target


def test_echap_rend_la_piece_et_abandonne_la_transaction(modules: SimpleNamespace) -> None:
    state, target = gesture(modules, None)
    session = FakeSession()
    assert state.escape(session) is True
    target.document.abortTransaction.assert_called_once_with()
    target.document.commitTransaction.assert_not_called()
    assert session.left == 1 and session.swallow_release is True


@pytest.mark.parametrize("error", _ERRORS, ids=lambda error: type(error).__name__)
def test_echap_abandonne_et_quitte_meme_si_la_restauration_leve(
    modules: SimpleNamespace, error: Exception
) -> None:
    state, target = gesture(modules, error)
    session = FakeSession()
    with pytest.raises(type(error)):
        state.escape(session)
    target.document.abortTransaction.assert_called_once_with()
    assert session.left == 1 and session.swallow_release is True


def test_echap_sans_transaction_du_geste_n_en_abandonne_aucune(modules: SimpleNamespace) -> None:
    state, target = gesture(modules, None, own=False)
    state.escape(FakeSession())
    target.document.abortTransaction.assert_not_called()


@pytest.mark.parametrize("error", _ERRORS, ids=lambda error: type(error).__name__)
def test_abort_ne_leve_jamais_et_consigne_l_erreur(
    modules: SimpleNamespace, error: Exception
) -> None:
    modules.warnings.clear()
    session = modules.session.DragSession()
    state, target = gesture(modules, error)
    session.state = state
    session.abort()  # ne doit pas lever
    target.document.abortTransaction.assert_called_once_with()
    assert len(modules.warnings) == 1 and str(error) in modules.warnings[0]


def test_abort_sans_glissement_ne_fait_rien(modules: SimpleNamespace) -> None:
    modules.warnings.clear()
    session = modules.session.DragSession()
    session.abort()
    assert modules.warnings == []
