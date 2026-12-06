# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau « Structure » lié à l'atelier actif (ADR 0046, ADR 0007 § 3, audit J1 et S10).

La décision est testée sans FreeCAD ; le câblage (les modules de ``gui/`` ne sont pas importables
ici) l'est par analyse statique ; le comportement réel l'est par le scénario QTest
``scenario_dock_structure_atelier``.
"""

from __future__ import annotations

import ast

import pytest

from freecad.menuiserie.core.structure.autostart import should_resume
from tests.unit.aides import ROOT

PACKAGE = ROOT / "freecad" / "menuiserie"


@pytest.mark.parametrize(
    ("suspended", "closed_by_user", "expected"),
    [(True, False, True), (True, True, False), (False, False, False), (False, True, False)],
)
def test_le_dock_ne_se_rouvre_que_masque_par_l_atelier_et_non_ferme_par_l_utilisateur(
    suspended: bool, closed_by_user: bool, expected: bool
) -> None:
    assert should_resume(suspended=suspended, closed_by_user=closed_by_user) is expected


def _function(path: str, name: str) -> ast.FunctionDef:
    tree = ast.parse((PACKAGE / path).read_text(encoding="utf-8"))
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)


def _calls(node: ast.AST) -> list[str]:
    return [ast.unparse(c.func) for c in ast.walk(node) if isinstance(c, ast.Call)]


def test_le_retrait_du_dock_est_dans_les_crochets_de_l_atelier() -> None:
    hooks = _function("init_gui.py", "_hooks")
    names = [ast.unparse(a) for a in ast.walk(hooks) if isinstance(a, ast.Attribute)]
    assert "structure_panel.resume" in names
    assert "structure_panel.suspend" in names


def test_masquer_le_dock_ne_memorise_pas_de_fermeture_et_detache_meme_en_cas_d_erreur() -> None:
    suspend = _function("gui/structure_panel.py", "suspend")
    assert "remember_structure_closed" not in _calls(suspend)
    assert "dock.hide" in _calls(suspend)
    assert "sync.detach" in _calls(suspend)
    finally_calls = [
        _calls(stmt) for n in ast.walk(suspend) if isinstance(n, ast.Try) for stmt in n.finalbody
    ]
    assert ["sync.detach"] in finally_calls  # le retrait est tenté même si ``hide`` échoue


def test_rouvrir_le_dock_respecte_la_fermeture_de_l_utilisateur() -> None:
    resume = _function("gui/structure_panel.py", "resume")
    calls = _calls(resume)
    assert "structure_closed_by_user" in calls and "should_resume" in calls
    assert "show_panel" in calls


def test_pieces_supprimees_pendant_la_creation_de_finition_des_chants_sont_surveillees() -> None:
    """c2 : un observateur de suppression est posé aussi en création."""
    source = (PACKAGE / "gui" / "task_panels" / "edge_finish.py").read_text(encoding="utf-8")
    assert "PiecesDeletionWatcher(" in source
    assert "watcher = None" not in source
