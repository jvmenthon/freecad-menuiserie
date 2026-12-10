# SPDX-License-Identifier: LGPL-2.1-or-later
"""Relâchement d'une copie par glissement (audit de la PR #303, reviewer R1) : un glissement
hors des bornes du pas (``RepeatError``) est affiché comme un refus, il ne remonte pas dans la
boucle d'évènements de Qt. FreeCAD, l'api et les panneaux sont des doublures."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs

_NAMES = (
    "FreeCAD",
    "FreeCAD.Base",
    "FreeCADGui",
    "PySide",
    "Part",
    "pivy",
    "pivy.coin",
    "freecad.menuiserie.api",
    "freecad.menuiserie.gui.commands.base",
    "freecad.menuiserie.gui.task_panels.repeat",
    "freecad.menuiserie.gui.view_providers.repeat",
    "freecad.menuiserie.gui.drag.states",
)


@pytest.fixture
def copying() -> Iterator[SimpleNamespace]:
    stubs = {name: MagicMock() for name in _NAMES}

    class Moving:  # doublure de ``states.Moving``
        def __init__(self, grab: Any) -> None:
            self.target = grab.target
            self.grabbed = "arrow0"

    stubs["freecad.menuiserie.gui.drag.states"].Moving = Moving
    with imported_with_stubs("freecad.menuiserie.gui.drag.copying", stubs) as module:
        yield SimpleNamespace(module=module, stubs=stubs)


def released(copying: SimpleNamespace, offset: float) -> MagicMock:
    from freecad.menuiserie.core.geometry import Vec3
    from freecad.menuiserie.core.repeat import RepeatAxis

    grab = SimpleNamespace(target=SimpleNamespace(obj=object()))
    state = copying.module.Copying(grab, RepeatAxis.X, 1.0)
    state.ghost = Vec3(offset, 0.0, 0.0)
    session = MagicMock()
    state._finish(session)  # pylint: disable=protected-access
    return session


def test_glissement_hors_bornes_est_un_refus_affiche(copying: SimpleNamespace) -> None:
    session = released(copying, 25_000.0)
    report = copying.module.report_refusal
    report.assert_called_once()
    assert "20000" in report.call_args.args[0]
    copying.stubs["freecad.menuiserie.api"].make_repeat.assert_not_called()
    session.leave.assert_called_once_with()


def test_simple_clic_ne_cree_rien_et_n_affiche_rien(copying: SimpleNamespace) -> None:
    released(copying, 0.0)
    copying.module.report_refusal.assert_not_called()
    copying.stubs["freecad.menuiserie.api"].make_repeat.assert_not_called()


def test_glissement_valide_cree_la_copie_et_ouvre_le_panneau(copying: SimpleNamespace) -> None:
    session = released(copying, 250.0)
    copying.stubs["freecad.menuiserie.api"].make_repeat.assert_called_once()
    copying.module.start_editing.assert_called_once()
    copying.module.report_refusal.assert_not_called()
    session.refresh.assert_called_once_with()
