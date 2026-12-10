# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rappels faibles des panneaux et ordre des étapes des scénarios QTest."""

from __future__ import annotations

import ast
import re

from freecad.menuiserie.gui.task_panels.weak_method import weak_slot
from tests.unit.aides import ROOT


class Panel:
    def __init__(self) -> None:
        self.calls = 0

    def changed(self) -> None:
        self.calls += 1


def test_le_rappel_sans_argument_ignore_la_valeur_du_signal() -> None:
    """``valueChanged(double)`` porte une valeur : ``changed()`` n'en attend aucune."""
    panel = Panel()
    slot = weak_slot(panel.changed)
    slot(2.0)
    slot()
    assert panel.calls == 2


def test_le_rappel_ne_garde_pas_le_panneau_en_vie() -> None:
    panel = Panel()
    slot = weak_slot(panel.changed)
    del panel
    slot(1.0)  # sans effet, sans erreur


def test_les_etapes_des_scenarios_sont_jouees_dans_l_ordre_numerique() -> None:
    """``unittest`` trie les noms : ``test_10`` passerait avant ``test_1`` sans zéro de tête."""
    for path in (ROOT / "tests/qtest").glob("scenario_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for cls in (node for node in tree.body if isinstance(node, ast.ClassDef)):
            names = [
                node.name
                for node in cls.body
                if isinstance(node, ast.FunctionDef) and re.match(r"test_\d", node.name)
            ]
            numbers = [int(re.match(r"test_(\d+)", name).group(1)) for name in names]  # type: ignore[union-attr]
            if len(numbers) > 9:
                assert sorted(names) == [n for _, n in sorted(zip(numbers, names, strict=True))], (
                    f"{path.name}::{cls.name}"
                )
