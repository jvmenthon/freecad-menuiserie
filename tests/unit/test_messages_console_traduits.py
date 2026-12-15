# SPDX-License-Identifier: LGPL-2.1-or-later
"""Les messages de la vue rapport sont traduisibles (F8, J4) : jamais une f-string passée telle
quelle à ``App.Console.Print*`` (le texte français y échapperait à ``lupdate``), toujours un
gabarit marqué traduit par ``features.i18n``."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from types import ModuleType

import pytest

from tests.unit.aides import ROOT
from tests.unit.aides_freecad import simulated_freecad

PACKAGE = ROOT / "freecad" / "menuiserie"
PRINTERS = {"PrintError", "PrintWarning", "PrintMessage", "PrintLog"}


def _untranslated_prints() -> list[str]:
    found: list[str] = []
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in PRINTERS
                and node.args
                and isinstance(node.args[0], ast.JoinedStr)
                and any(
                    isinstance(part, ast.Constant) and "Menuiserie" in str(part.value)
                    for part in node.args[0].values
                )
            ):
                found.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    return found


def test_aucun_message_de_la_console_ecrit_en_dur() -> None:
    assert _untranslated_prints() == []


@pytest.fixture
def i18n(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import i18n as module

        yield module


def test_report_error_prefixe_et_ecrit_sur_la_console(
    i18n: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    written: list[str] = []
    monkeypatch.setattr(i18n.App, "Console", type("C", (), {"PrintError": written.append}))
    i18n.report_error("rien à dire")
    assert written == ["Menuiserie : rien à dire\n"]
