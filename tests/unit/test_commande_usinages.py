# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commandes « Percer » et « Découper », panneau et icônes (ADR 0083, lot U-d) vérifiés sans
FreeCAD, par analyse statique : les modules de ``gui/`` importent ``FreeCADGui``. Le comportement
est vérifié dans FreeCAD par ``tests/qtest/scenario_usinages.py`` et ``tests/integration``."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from freecad.menuiserie import ICONS_DIR
from tests.unit.aides import ROOT, imported_modules
from tests.unit.test_commandes_assemblages import (
    commands_of,
    init_gui_themes,
    noop,
    registered_commands,
    tree,
)

PACKAGE = ROOT / "freecad" / "menuiserie"
GUI = PACKAGE / "gui"
COMMANDS = GUI / "commands" / "machining.py"
PANELS = GUI / "task_panels"
MODULES = (
    COMMANDS,
    PANELS / "machining.py",
    PANELS / "machining_form.py",
    PANELS / "machining_fields.py",
    PANELS / "machining_position.py",
    PANELS / "machining_pick.py",
    PANELS / "machining_reference.py",
    PANELS / "machining_thumbs.py",
    GUI / "view_providers" / "part_machining.py",
)
DRILL, CUTOUT = "Menuiserie_Drill", "Menuiserie_Cutout"
MAX_LINES = 400
# Noms d'objets Qt : contrat avec les scénarios QTest.
OBJECT_NAMES = (
    "MachiningTaskPanel",
    "family",
    "system32",
    "messageLabel",
    "face",
    "through",
    "deep",
    "depth",
    "positionBox",
    "depthBox",
)


def test_deux_commandes_et_leurs_textes() -> None:
    """Un libellé et une infobulle traduisibles dans le contexte de la commande, un prérequis."""
    commands = commands_of(COMMANDS)
    assert set(commands) == {DRILL, CUTOUT}
    assert noop(commands[DRILL]["MENU_TEXT"]) == (DRILL, "Percer")
    assert noop(commands[CUTOUT]["MENU_TEXT"]) == (CUTOUT, "Découper")
    for name, attributes in commands.items():
        context, tip = noop(attributes["TOOL_TIP"])
        assert (context, bool(tip.strip())) == (name, True)
        assert "TRANSACTION" in attributes


def test_commandes_enregistrees_dans_une_rubrique_usinages() -> None:
    assert registered_commands(COMMANDS) == sorted([DRILL, CUTOUT])
    themes = init_gui_themes()
    assert themes["Usinages"] == (DRILL, CUTOUT)
    names = list(themes)
    assert names.index("Assemblages") < names.index("Usinages") < names.index("Quincaillerie")
    assert "machining.register()" in (PACKAGE / "init_gui.py").read_text(encoding="utf-8")


def test_icones_choisies_generees_par_le_script() -> None:
    """Percer B et Découper H, dessinés par ``tools/icones_usinages.py`` (jamais à la main)."""
    generator = (ROOT / "tools" / "generer_icones.py").read_text(encoding="utf-8")
    for name in (DRILL, CUTOUT):
        assert (ICONS_DIR / f"{name}.svg").is_file()
        assert f'"{name}.svg"' in generator
    assert "icones_usinages" in generator


def test_icone_de_l_usinage_selon_la_famille() -> None:
    source = (GUI / "view_providers" / "part_machining.py").read_text(encoding="utf-8")
    assert '"Menuiserie_Drill.svg"' in source
    assert '"Menuiserie_Cutout.svg"' in source
    assert "is_drilling_family" in source


def test_double_clic_ouvre_le_panneau_en_edition() -> None:
    source = tree(GUI / "view_providers" / "part_machining.py")
    classes = {node.name: node for node in source.body if isinstance(node, ast.ClassDef)}
    view = classes["ViewProviderPartMachining"]
    bases = {base.id for base in view.bases if isinstance(base, ast.Name)}
    assert "PanelEditing" in bases  # setEdit, doubleClicked, unsetEdit du double-clic
    methods = {item.name for item in view.body if isinstance(item, ast.FunctionDef)}
    assert {"open_panel", "getIcon"} <= methods
    assert "start_editing" in (GUI / "view_providers" / "part_machining.py").read_text("utf-8")


def test_le_panneau_ecrit_par_l_api_sans_ouvrir_sa_transaction() -> None:
    """Création et modification par ``make_drilling`` / ``make_cutout`` / ``set_machining`` dans
    la transaction du panneau (``transaction=False``), jamais par une écriture directe."""
    calls = [
        (ast.unparse(node.func), [kw.arg for kw in node.keywords])
        for node in ast.walk(tree(PANELS / "machining.py"))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "set_machining"
    ]
    assert calls == [("api.set_machining", ["transaction"])]
    text = (PANELS / "machining.py").read_text(encoding="utf-8")
    assert "api.make_drilling" in text and "api.make_cutout" in text
    assert "transaction=False" in text


def test_commande_dans_une_transaction_abandonnee_en_cas_de_refus() -> None:
    text = COMMANDS.read_text(encoding="utf-8")
    assert "openTransaction" in text
    assert "report_refusal" in text


def test_reference_designee_dans_la_vue_3d_et_ecrite_par_l_api() -> None:
    """Lot U-b2 : ⌖ pose un observateur de sélection le temps de la désignation (jamais
    permanent), ✕ détache ; les références s'écrivent par l'API dans la transaction du panneau."""
    control = (PANELS / "machining_reference.py").read_text(encoding="utf-8")
    assert '"ref_' in control and '"unref_' in control and '"refcaption_' in control
    assert "setEnabled(False)" not in control
    picker = (GUI / "selection_picker.py").read_text(encoding="utf-8")
    assert "addObserver" in picker and "removeObserver" in picker
    text = (PANELS / "machining.py").read_text(encoding="utf-8")
    assert "ReferencePicker" in text and "_stop_picking" in text
    calls = {
        node.func.attr: [kw.arg for kw in node.keywords]
        for node in ast.walk(tree(PANELS / "machining.py"))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"set_machining_reference", "clear_machining_reference"}
    }
    assert calls == {
        "set_machining_reference": ["transaction"],
        "clear_machining_reference": ["transaction"],
    }


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_fichiers_courts_et_qt_par_pyside(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert len(text.splitlines()) < MAX_LINES
    assert "PySide2" not in text and "PySide6" not in text


def test_noms_d_objets_du_panneau() -> None:
    text = "".join(path.read_text(encoding="utf-8") for path in MODULES)
    for name in OBJECT_NAMES:
        assert f'"{name}"' in text, name
    for prefix in ("field_", "label_", "ref_", "shape_", "reference_", "offset_"):
        assert f'f"{prefix}{{' in text, prefix


def test_chaine_visible_traduisible() -> None:
    """Chaque libellé du panneau passe par ``translated`` ou ``QT_TRANSLATE_NOOP`` : pas de
    ``setText`` ni de titre en français écrit en dur."""
    for path in MODULES:
        for node in ast.walk(tree(path)):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"setText", "setToolTip", "setWindowTitle", "addItem"}
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                assert node.args[0].value == "" or not node.args[0].value[:1].isalpha(), (
                    path.name,
                    node.args[0].value,
                )


def test_dependances_gui_vers_features_vers_core() -> None:
    """Les modules de calcul du panneau sont dans ``core`` : ni FreeCAD ni Qt."""
    for name in ("_form.py", "_form_layout.py", "_form_values.py"):
        for module in imported_modules(PACKAGE / "core" / "machining" / name):
            assert not module.startswith(("freecad.menuiserie.gui", "freecad.menuiserie.features"))
            assert module.split(".")[0] not in {"FreeCAD", "FreeCADGui", "PySide", "Part"}
