# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande, panneau et observateur de « Réparer les assemblages » (ADR 0074, lot RA-e) vérifiés
sans FreeCAD, par analyse statique : les modules de ``gui/`` importent ``FreeCADGui``. Le
comportement est vérifié dans FreeCAD par ``tests/gui/verifications_reparation*.py`` et
``tests/qtest/scenario_reparer_assemblages.py``."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from freecad.menuiserie import ICONS_DIR
from tests.unit.aides import ROOT, imported_modules
from tests.unit.test_commandes_assemblages import (
    commands_of,
    init_gui_themes,
    module_constants,
    noop,
    registered_commands,
    tree,
)

PACKAGE = ROOT / "freecad" / "menuiserie"
GUI = PACKAGE / "gui"
COMMANDS = GUI / "commands" / "joint_repair.py"
PANEL = GUI / "task_panels" / "joint_repair.py"
WIDGETS = GUI / "task_panels" / "joint_repair_widgets.py"
WATCH = GUI / "joint_repair_watch.py"
NAME = "Menuiserie_RepairJoints"
MODULES = (COMMANDS, PANEL, WIDGETS, WATCH)
MAX_LINES = 400
# Noms d'objets Qt : contrat avec les vérifications d'interface et les scénarios QTest.
OBJECT_NAMES = (
    "RepairJointsTaskPanel",
    "modifiedTitle",
    "repairPolicyTitle",
    "keepOutside",
    "keepInside",
    "actionsList",
    "conflictsTitle",
    "repairNotes",
    "repairError",
    "acceptDrawingButton",
)


def test_une_commande_et_ses_textes() -> None:
    """Un libellé et une infobulle traduisibles dans le contexte de la commande, la transaction
    de l'atelier et le prérequis de l'infobulle (ADR 0052)."""
    commands = commands_of(COMMANDS)
    assert set(commands) == {NAME}
    attributes = commands[NAME]
    assert noop(attributes["MENU_TEXT"]) == (NAME, "Réparer les assemblages")
    context, tool_tip = noop(attributes["TOOL_TIP"])
    assert (context, bool(tool_tip.strip())) == (NAME, True)
    assert "PREREQUISITE" in attributes
    assert "TRANSACTION" in attributes


def test_commande_enregistree_dans_la_barre_et_le_menu_des_assemblages() -> None:
    assert registered_commands(COMMANDS) == [NAME]
    assert NAME in init_gui_themes()["Assemblages"]
    assert "joint_repair" in (PACKAGE / "init_gui.py").read_text(encoding="utf-8")


def test_icone_generee_par_le_script() -> None:
    """Variante C choisie par jv ; le fichier vient de ``tools/generer_icones.py``
    (``test_icones.py`` vérifie qu'il est identique à sa sortie)."""
    assert (ICONS_DIR / f"{NAME}.svg").is_file()
    assert f'"{NAME}.svg"' in (ROOT / "tools" / "generer_icones.py").read_text(encoding="utf-8")


def _method(path: Path, class_name: str, method: str) -> str:
    """Source de ``class_name.method`` dans ``path`` (la classe est celle de ``init_gui.py``)."""
    source = path.read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method:
                    return ast.get_source_segment(source, item) or ""
    raise AssertionError(f"{class_name}.{method} introuvable dans {path.name}")


def test_observateur_pose_a_l_activation_et_retire_a_la_desactivation() -> None:
    """ADR 0007 : l'observateur n'existe que tant que l'atelier est actif, porté par l'atelier."""
    init_gui = PACKAGE / "init_gui.py"
    hooks = _method(init_gui, "MenuiserieWorkbench", "_hooks")
    install = _method(init_gui, "MenuiserieWorkbench", "_install_watch")
    remove = _method(init_gui, "MenuiserieWorkbench", "_remove_watch")
    assert "self._install_watch, self._remove_watch" in hooks  # parcourus à l'activation / retrait
    assert "RepairWatch(self.repair_refused)" in install  # les refus sont portés par l'atelier
    assert "repair_watch.install()" in install
    assert "uninstall()" in remove
    assert "self.repair_watch, None" in remove  # l'atelier ne garde plus l'observateur


def test_observateur_sans_etat_global() -> None:
    """Pas d'état global : aucune affectation de module qui ne soit une constante ou un alias
    de type, aucun ``global``."""
    module = tree(WATCH)
    assert not [node for node in ast.walk(module) if isinstance(node, ast.Global)]
    for node in module.body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            assert names == ["__all__"], names
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            assert node.target.id.isupper() or node.target.id == "DrawingKey", node.target.id


def test_observateur_ecoute_ce_que_dit_la_specification() -> None:
    text = WATCH.read_text(encoding="utf-8")
    for slot in (
        "slotRecomputedObject",
        "slotResetEdit",
        "slotUndoDocument",
        "slotRedoDocument",
        "slotDeletedDocument",
    ):
        assert f"def {slot}(" in text, slot
    assert 'hasattr(Gui, "addDocumentObserver")' in text
    assert 'hasattr(Gui, "removeDocumentObserver")' in text
    # report : minuterie Qt, conditions revérifiées en tête de rappel
    for condition in ("dialog_open(doc)", "booked_transaction(doc)", "Recomputing", "getInEdit()"):
        assert condition in text, condition
    assert "QTimer.singleShot" in text


def test_commande_et_observateur_ne_sont_pas_dans_les_couches_basses() -> None:
    """Dépendances ``gui → features → core`` : les modules de réparation de ``features/`` n'ont
    pas d'import de l'interface."""
    for name in ("joint_repair_check.py", "joint_repair_summary.py"):
        for module in imported_modules(PACKAGE / "features" / name):
            assert not module.startswith("freecad.menuiserie.gui"), name
            assert module not in {"FreeCADGui", "PySide", "PySide2", "PySide6"}, name


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_fichiers_courts_et_qt_par_pyside(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert len(text.splitlines()) < MAX_LINES
    assert "PySide2" not in text and "PySide6" not in text


def test_noms_d_objets_du_panneau() -> None:
    text = PANEL.read_text(encoding="utf-8") + WIDGETS.read_text(encoding="utf-8")
    for name in OBJECT_NAMES:
        assert f'"{name}"' in text, name
    for prefix in ("conflictText_", "conflictSolution_"):
        assert f'f"{prefix}{{' in text, prefix


def test_aucun_bouton_radio_coche_par_defaut() -> None:
    """jv : aucune règle par défaut, la question est posée à l'utilisateur."""
    text = WIDGETS.read_text(encoding="utf-8")
    assert "QRadioButton(" in text
    assert "setChecked(True)" not in text
    assert "setChecked(True)" not in PANEL.read_text(encoding="utf-8")


def test_panneau_dans_la_transaction_de_l_api() -> None:
    """Le panneau n'écrit rien lui-même : ``apply_repair`` dans sa transaction ouverte
    (``transaction_open=True``) sans les actions décochées (``skipped``), ``accept_drawing`` de
    même."""
    calls = {
        node.func.id: [kw.arg for kw in node.keywords]
        for node in ast.walk(tree(PANEL))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"apply_repair", "accept_drawing"}
    }
    assert calls == {
        "apply_repair": ["transaction_open", "skipped"],
        "accept_drawing": ["transaction_open"],
    }


def test_constantes_de_la_commande() -> None:
    assert module_constants(COMMANDS)["COMMAND_NAME"] == NAME
