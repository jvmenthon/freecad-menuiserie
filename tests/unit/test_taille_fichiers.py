# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille des fichiers de production : au plus 400 lignes (revue, critère de lisibilité)."""

from __future__ import annotations

from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "freecad"
MAX_LINES = 400

# Fichiers de ``main`` qui dépassaient déjà la limite avant la PR #300 : à scinder dans des lots
# à part. Cette liste ne grandit jamais ; un fichier de plus de 400 lignes hors de cette liste
# fait échouer le test.
LEGACY_OVERSIZE = frozenset(
    {
        "menuiserie/_api/furniture.py",
        "menuiserie/gui/commands/cutlist.py",
        "menuiserie/gui/commands/joints.py",
        "menuiserie/gui/drag/drawing.py",
        "menuiserie/gui/drag/session.py",
        "menuiserie/gui/drag/states.py",
        "menuiserie/gui/structure_actions.py",
        "menuiserie/gui/task_panels/base.py",
        "menuiserie/gui/task_panels/closing.py",
        "menuiserie/gui/task_panels/edge_finish.py",  # 418 lignes sur main (#303)
        "menuiserie/gui/task_panels/furniture.py",
        "menuiserie/gui/task_panels/repeat.py",
    }
)


def _line_counts() -> dict[str, int]:
    return {
        path.relative_to(PACKAGE).as_posix(): len(path.read_text(encoding="utf-8").splitlines())
        for path in PACKAGE.rglob("*.py")
    }


def test_no_production_file_exceeds_the_limit() -> None:
    too_long = {
        name: count
        for name, count in _line_counts().items()
        if count > MAX_LINES and name not in LEGACY_OVERSIZE
    }
    assert not too_long, f"fichiers de plus de {MAX_LINES} lignes : {too_long}"


def test_legacy_list_only_names_files_still_too_long() -> None:
    counts = _line_counts()
    fixed = sorted(name for name in LEGACY_OVERSIZE if counts.get(name, 0) <= MAX_LINES)
    assert not fixed, f"à retirer de LEGACY_OVERSIZE (sous la limite ou supprimés) : {fixed}"
