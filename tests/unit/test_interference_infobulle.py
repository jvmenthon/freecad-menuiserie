# SPDX-License-Identifier: LGPL-2.1-or-later
"""Infobulles du tableau de vérification (ADR 0085) : un libellé de pièce n'est jamais du HTML."""

from __future__ import annotations

import types
from typing import Any
from unittest.mock import MagicMock

from tests.unit.aides_freecad import imported_with_stubs


def test_infobulle_en_texte_brut() -> None:
    qt_gui = MagicMock()
    qt_gui.QTableWidget = object
    stubs: dict[str, Any] = {
        "FreeCAD": MagicMock(),
        "Part": MagicMock(),
        "PySide": types.SimpleNamespace(QtCore=MagicMock(), QtGui=qt_gui),
    }
    with imported_with_stubs("freecad.menuiserie.gui.interference_table", stubs) as module:
        tip = module.plain_tip("Joue <b>gauche</b> & Dos")
    assert "<b>" not in tip
    assert "&lt;b&gt;gauche&lt;/b&gt; &amp; Dos" in tip
    assert tip.startswith("<p ")  # Qt la lit comme du texte riche, donc affiche les entités
