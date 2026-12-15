# SPDX-License-Identifier: LGPL-2.1-or-later
"""Les boîtes de message passent toutes par la fabrique en texte brut (S2) : un libellé venu du
document (``<b>…</b>``, ``<img>``) ne doit jamais être lu comme du HTML par Qt."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.unit.aides import ROOT

FACTORY = ROOT / "freecad" / "menuiserie" / "kit" / "config" / "message_box.py"
STATIC_CALLS = {"warning", "information", "question", "critical", "about"}


def _name_of(func: ast.expr) -> str:
    """Nom appelé : ``QMessageBox`` pour ``QMessageBox(...)`` et ``QtGui.QMessageBox(...)``."""
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else ""


def _aliases(tree: ast.AST) -> set[str]:
    """Noms qui désignent ``QMessageBox`` : lui-même, ``import … QMessageBox as MB`` et
    ``MB = QtGui.QMessageBox`` (sécurité m8)."""
    names = {"QMessageBox"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names.update(a.asname or a.name for a in node.names if a.name == "QMessageBox")
        elif isinstance(node, ast.Assign) and _name_of(node.value) == "QMessageBox":
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def _message_box_uses(path: Path) -> list[str]:
    """Constructions ``QMessageBox(...)`` et appels statiques ``QMessageBox.warning(...)``…, y
    compris par un alias."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    aliases = _aliases(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if _name_of(func) in aliases:
            found.append(f"{path.name}:{node.lineno} construction")
        elif (
            isinstance(func, ast.Attribute)
            and func.attr in STATIC_CALLS
            and any(alias in ast.unparse(func.value) for alias in aliases)
        ):
            found.append(f"{path.name}:{node.lineno} appel statique")
    return found


def _sources() -> list[Path]:
    folders = [ROOT / "freecad", ROOT / "tools"]
    return [path for folder in folders for path in folder.rglob("*.py")]


def test_aucune_boite_de_message_hors_de_la_fabrique() -> None:
    offenders = [use for path in _sources() if path != FACTORY for use in _message_box_uses(path)]
    assert offenders == []


def test_la_fabrique_construit_une_seule_boite_en_texte_brut() -> None:
    assert len(_message_box_uses(FACTORY)) == 1
    source = FACTORY.read_text(encoding="utf-8")
    assert "setTextFormat(QtCore.Qt.TextFormat.PlainText)" in source


@pytest.mark.parametrize(
    "snippet",
    [
        "x = QtGui.QMessageBox(parent)",
        "x = QMessageBox.warning(a, b, c)",
        "from PySide.QtGui import QMessageBox as MB\nx = MB(parent)",
        "from PySide.QtGui import QMessageBox as MB\nx = MB.warning(a, b, c)",
        "box = QtWidgets.QMessageBox\nx = box(parent)",
    ],
)
def test_le_detecteur_voit_les_formes_et_les_alias(snippet: str, tmp_path: Path) -> None:
    sample = tmp_path / "exemple.py"
    sample.write_text(f"{snippet}\n", encoding="utf-8")
    assert len(_message_box_uses(sample)) == 1
