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
XFAIL_TEST = (
    "import pytest\n\n@pytest.mark.xfail(strict=True, reason='défaut connu')\n"
    "def test_defaut():\n    assert False\n"
)
XPASS_TEST = (
    "import pytest\n\n@pytest.mark.xfail(strict=True, reason='défaut connu')\n"
    "def test_corrige():\n    assert True\n"
)
# Un module entièrement sauté ne collecte aucun test : pytest sort avec le code 5, sans échec.
CLEAN_EXIT_CODES = (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED)
PASSING_TEST = "def test_vert():\n    assert True\n"


def _run(
    tmp_path: Path, source: str, enforce: str | None, name: str = "test_cas.py"
) -> subprocess.CompletedProcess[str]:
    """Lance pytest sur ``source`` (fichier ``name``) avec le plugin, dans un dossier isolé du
    dépôt."""
    (tmp_path / name).write_text(source, encoding="utf-8")
    environ = {key: value for key, value in os.environ.items() if key != controle_skips.ENV_VAR}
    environ["PYTHONPATH"] = str(ROOT)
    if enforce is not None:
        environ[controle_skips.ENV_VAR] = enforce
    return subprocess.run(  # noqa: S603  # nosec B603 : arguments fixés par le test
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "tests.integration.controle_skips",
            "-p",
            "no:cacheprovider",
            "-q",
            name,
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
    resultat = _run(tmp_path, TECHDRAW_MODULE, enforce="1", name="test_plan_pieces.py")
    assert resultat.returncode in CLEAN_EXIT_CODES, resultat.stdout


def test_le_saut_de_techdraw_est_interdit_hors_des_fichiers_documentes(tmp_path: Path) -> None:
    """Un nouveau module ne se cache pas derrière la raison de TechDraw (sécurité m1)."""
    resultat = _run(tmp_path, TECHDRAW_MODULE, enforce="1", name="test_nouveau_module.py")
    assert resultat.returncode != 0
    assert "saut interdit" in resultat.stdout


@pytest.mark.parametrize("enforce", ["1", None])
def test_un_xfail_n_est_pas_un_saut(tmp_path: Path, enforce: str | None) -> None:
    """Un défaut documenté ``xfail(strict=True)`` ne fait pas échouer la CI (sécurité m2)."""
    resultat = _run(tmp_path, XFAIL_TEST, enforce=enforce)
    assert resultat.returncode == pytest.ExitCode.OK, resultat.stdout
    assert "xfailed" in resultat.stdout


def test_un_xpass_strict_reste_un_echec(tmp_path: Path) -> None:
    assert _run(tmp_path, XPASS_TEST, enforce="1").returncode != 0


@pytest.mark.parametrize("reason", controle_skips.ALLOWED_REASONS)
def test_chaque_saut_documente_est_permis(reason: str) -> None:
    assert not controle_skips.is_forbidden(f"Skipped: {reason}")
    for name in controle_skips.ALLOWED_SKIPS[reason]:
        assert not controle_skips.is_forbidden(f"Skipped: {reason}", f"tests/integration/{name}")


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


def test_les_fichiers_des_exceptions_existent() -> None:
    """Une exception qui vise un fichier renommé ou supprimé deviendrait une exception morte."""
    integration = ROOT / "tests" / "integration"
    for files in controle_skips.ALLOWED_SKIPS.values():
        for name in files:
            assert (integration / name).is_file(), name
