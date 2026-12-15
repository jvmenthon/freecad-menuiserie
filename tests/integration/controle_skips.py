# SPDX-License-Identifier: LGPL-2.1-or-later
"""Interdit les tests d'intégration sautés quand la CI l'exige (plugin pytest).

Sans FreeCAD, la suite saute proprement (``importorskip("FreeCAD")``). Dans le job FreeCAD de la
CI, ``MENUISERIE_REFUSER_SKIPS=1`` transforme tout test ou module sauté en échec : un import
cassé ne doit pas faire passer la CI au vert avec zéro test exécuté. Seuls les sauts documentés
de ``ALLOWED_REASONS`` restent permis, chacun avec sa raison : TechDraw (non importable dans
``freecadcmd``) et le dessin du PDF (exige l'interface, absente en ligne de
commande). Toute autre raison est un échec : ajouter une exception ici, avec sa justification, ou
ne pas engendrer le cas. Chaque exception est limitée aux fichiers qui la portent
(``ALLOWED_SKIPS``) : un nouveau module ne peut pas se cacher derrière la même raison. Un test
``xfail`` n'est pas un saut (pytest le range pourtant dans ``skipped``) : il reste permis.
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest

ENV_VAR = "MENUISERIE_REFUSER_SKIPS"
_TECHDRAW = "TechDraw non importable"  # le module n'existe pas dans freecadcmd
_PDF = "le dessin du PDF exige l'interface"  # couvert par tests/gui
ALLOWED_SKIPS = {
    _TECHDRAW: (
        "test_assemblages_compatibilite.py",
        "test_assemblages_types_persistance.py",
        "test_ensemble_compatibilite.py",
        "test_plan_copies.py",
        "test_plan_eclate.py",
        "test_plan_ouvrage.py",
        "test_plan_pieces.py",
    ),
    _PDF: ("test_liste_de_debit_pdf.py",),
}
ALLOWED_REASONS = tuple(ALLOWED_SKIPS)
FAILURE_MESSAGE = "saut interdit dans la CI (variable " + ENV_VAR + ") : "


def is_enforced(environ: dict[str, str] | os._Environ[str] | None = None) -> bool:
    """Vrai si la variable d'environnement demande de refuser les sauts."""
    source = os.environ if environ is None else environ
    return source.get(ENV_VAR, "") not in ("", "0")


def skip_reason(longrepr: Any) -> str:
    """Raison d'un saut d'après le ``longrepr`` du rapport (``(fichier, ligne, texte)``)."""
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        return str(longrepr[2])
    return str(longrepr)


def is_forbidden(reason: str, nodeid: str | None = None) -> bool:
    """Vrai si ce saut n'est pas l'un des sauts documentés. ``nodeid`` donné : le saut doit en
    plus venir d'un des fichiers de l'exception (``ALLOWED_SKIPS``)."""
    for allowed, files in ALLOWED_SKIPS.items():
        if allowed in reason:
            return nodeid is not None and Path(nodeid.split("::")[0]).name not in files
    return True


def _forbid_skip(report: Any) -> None:
    """Transforme un rapport sauté non permis en échec, en gardant la raison d'origine. Un
    ``xfail`` (``wasxfail``) n'est pas un saut."""
    if not report.skipped or hasattr(report, "wasxfail") or not is_enforced():
        return
    reason = skip_reason(report.longrepr)
    if is_forbidden(reason, report.nodeid):
        report.outcome = "failed"
        report.longrepr = FAILURE_MESSAGE + reason


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Rapport d'un test : un saut non permis devient un échec."""
    del item, call
    report = yield
    _forbid_skip(report)
    return report


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(
    collector: pytest.Collector,
) -> Generator[None, pytest.CollectReport, pytest.CollectReport]:
    """Rapport de collecte : un module sauté à l'import devient un échec."""
    del collector
    report = yield
    _forbid_skip(report)
    return report
