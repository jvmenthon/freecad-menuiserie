# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôle des sauts des tests d'intégration en CI (``tests/integration/controle_skips.py``)."""

import os
import subprocess  # nosec B404
import sys
from pathlib import Path

import pytest

from tests.integration import controle_skips
from tests.unit.aides import ROOT

SKIPPED_TEST = "import pytest\n\ndef test_saute():\n    pytest.skip('FreeCAD absent')\n"
SKIPPED_MODULE = "import pytest\n\npytest.importorskip('module_inexistant_menuiserie')\n"
TECHDRAW_MODULE = (
    "import pytest\n\npytest.importorskip('module_inexistant', reason='TechDraw non importable')\n"
)
# Un module entièrement sauté ne collecte aucun test : pytest sort avec le code 5, sans échec.
CLEAN_EXIT_CODES = (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED)
PASSING_TEST = "def test_vert():\n    assert True\n"


def _run(tmp_path: Path, source: str, enforce: str | None) -> subprocess.CompletedProcess[str]:
    """Lance pytest sur ``source`` avec le plugin, dans un dossier isolé du dépôt."""
    (tmp_path / "test_cas.py").write_text(source, encoding="utf-8")
    environ = {key: value for key, value in os.environ.items() if key != controle_skips.ENV_VAR}
    environ["PYTHONPATH"] = str(ROOT)
    if enforce is not None:
        environ[controle_skips.ENV_VAR] = enforce
    return subprocess.run(  # nosec B603 : arguments fixés par le test
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "tests.integration.controle_skips",
            "-p",
            "no:cacheprovider",
            "-q",
            "test_cas.py",
        ],
        cwd=tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("source", [SKIPPED_TEST, SKIPPED_MODULE])
def test_un_saut_echoue_quand_la_ci_l_exige(tmp_path: Path, source: str) -> None:
    resultat = _run(tmp_path, source, enforce="1")
    assert resultat.returncode != 0
    assert "saut interdit" in resultat.stdout


@pytest.mark.parametrize("source", [SKIPPED_TEST, SKIPPED_MODULE])
@pytest.mark.parametrize("enforce", [None, "", "0"])
def test_un_saut_reste_propre_sans_la_variable(
    tmp_path: Path, source: str, enforce: str | None
) -> None:
    """Contrat : sans FreeCAD (variable absente), les tests sont sautés sans échec."""
    resultat = _run(tmp_path, source, enforce=enforce)
    assert resultat.returncode in CLEAN_EXIT_CODES, resultat.stdout
    assert "skipped" in resultat.stdout


def test_le_saut_documente_de_techdraw_reste_permis(tmp_path: Path) -> None:
    resultat = _run(tmp_path, TECHDRAW_MODULE, enforce="1")
    assert resultat.returncode in CLEAN_EXIT_CODES, resultat.stdout


@pytest.mark.parametrize("reason", controle_skips.ALLOWED_REASONS)
def test_chaque_saut_documente_est_permis(reason: str) -> None:
    assert not controle_skips.is_forbidden(f"Skipped: {reason}")


@pytest.mark.parametrize(
    "reason", ["assemblage non valide dans cette disposition d'angle", "FreeCAD absent"]
)
def test_un_autre_saut_reste_interdit(reason: str) -> None:
    assert controle_skips.is_forbidden(f"Skipped: {reason}")


def test_un_test_vert_reste_vert_quand_la_ci_l_exige(tmp_path: Path) -> None:
    assert _run(tmp_path, PASSING_TEST, enforce="1").returncode == 0


def test_is_enforced_lit_la_variable() -> None:
    assert controle_skips.is_enforced({controle_skips.ENV_VAR: "1"})
    assert not controle_skips.is_enforced({controle_skips.ENV_VAR: "0"})
    assert not controle_skips.is_enforced({})
