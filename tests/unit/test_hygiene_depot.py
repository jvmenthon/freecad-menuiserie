# SPDX-License-Identifier: LGPL-2.1-or-later
"""Hygiène du dépôt : noms de fichiers suivis, marqueur des tests d'intégration, outils."""

import ast
import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path, PurePosixPath

import pytest

from tests.unit.aides import ROOT

INTEGRATION = ROOT / "tests" / "integration"


def _tracked_files() -> list[str]:
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("dépôt git indisponible")
    resultat = subprocess.run(  # noqa: S603  # nosec B603 : arguments fixés par le test
        [git, "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    )
    return [nom.decode("utf-8") for nom in resultat.stdout.split(b"\0") if nom]


def test_aucun_fichier_suivi_dont_un_composant_commence_par_un_tiret() -> None:
    """Un nom comme ``--help`` est pris pour une option par ``rm``, ``git`` ou ``find``."""
    fautifs = [
        nom
        for nom in _tracked_files()
        if any(part.startswith("-") for part in PurePosixPath(nom).parts)
    ]
    assert not fautifs, f"noms commençant par « - » : {fautifs[:5]}"


def _has_integration_marker(tree: ast.Module) -> bool:
    """Vrai si le module pose ``pytestmark = pytest.mark.integration``."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(cible, ast.Name) and cible.id == "pytestmark" for cible in node.targets
        ):
            return "integration" in ast.unparse(node.value)
    return False


def test_chaque_test_d_integration_porte_le_marqueur() -> None:
    """La CI lance ``pytest -m integration`` : un fichier sans marqueur ne tournerait jamais."""
    sans_marqueur = [
        fichier.name
        for fichier in sorted(INTEGRATION.glob("test_*.py"))
        if not _has_integration_marker(ast.parse(fichier.read_text(encoding="utf-8")))
    ]
    assert not sans_marqueur, f"pytestmark = pytest.mark.integration manquant : {sans_marqueur}"


@pytest.mark.parametrize("outil", ["generer_icones.py", "generer_gabarits.py"])
def test_outils_de_generation_gerent_les_options(outil: str, tmp_path: Path) -> None:
    script = ROOT / "tools" / outil
    aide = subprocess.run(  # noqa: S603  # nosec B603 : arguments fixés par le test
        [sys.executable, str(script), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert aide.returncode == 0
    assert "dossier" in aide.stdout
    inconnue = subprocess.run(  # noqa: S603  # nosec B603 : arguments fixés par le test
        [sys.executable, str(script), "--inconnue"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert inconnue.returncode == 2
    assert list(tmp_path.iterdir()) == []
