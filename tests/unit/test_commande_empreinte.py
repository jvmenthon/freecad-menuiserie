# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Empreinte », panneau et icône (ADR 0083, lot U-i) vérifiés sans FreeCAD, par analyse
statique : les modules de ``gui/`` importent ``FreeCADGui``. Le comportement est vérifié dans
FreeCAD par ``tests/qtest/scenario_empreinte.py`` et ``tests/integration``."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from freecad.menuiserie import ICONS_DIR
from tests.unit.aides import ROOT, hard_coded_labels
from tests.unit.test_commandes_assemblages import (
    class_attributes,
    commands_of,
    init_gui_themes,
    noop,
    registered_commands,
    tree,
)

PACKAGE = ROOT / "freecad" / "menuiserie"
GUI = PACKAGE / "gui"
COMMANDS = GUI / "commands" / "footprint.py"
PANELS = GUI / "task_panels"
MODULES = (
    COMMANDS,
    PANELS / "footprint.py",
    PANELS / "footprint_form.py",
    PANELS / "footprint_pick.py",
    PANELS / "error_label.py",
)
FOOTPRINT = "Menuiserie_Footprint"
MAX_LINES = 400
# Noms d'objets Qt : contrat avec les scénarios QTest.
OBJECT_NAMES = ("FootprintTaskPanel", "hostChip", "gap", "depthMode", "depth", "messageLabel")


def test_une_commande_et_son_texte() -> None:
    commands = commands_of(COMMANDS)
    assert set(commands) == {FOOTPRINT}
    attributes = commands[FOOTPRINT]
    assert noop(attributes["MENU_TEXT"]) == (FOOTPRINT, "Empreinte")
    context, tip = noop(attributes["TOOL_TIP"])
    assert (context, bool(tip.strip())) == (FOOTPRINT, True)
    assert "TRANSACTION" in attributes and "PREREQUISITE" in attributes


def test_commande_enregistree_dans_la_rubrique_usinages() -> None:
    assert registered_commands(COMMANDS) == [FOOTPRINT]
    assert init_gui_themes()["Usinages"][-1] == FOOTPRINT
    assert "footprint.register()" in (PACKAGE / "init_gui.py").read_text(encoding="utf-8")


def test_icone_choisie_generee_par_le_script() -> None:
    """Empreinte G, dessinée par ``tools/icones_usinages.py`` (jamais à la main)."""
    assert (ICONS_DIR / f"{FOOTPRINT}.svg").is_file()
    generator = (ROOT / "tools" / "generer_icones.py").read_text(encoding="utf-8")
    assert f'"{FOOTPRINT}.svg": empreinte' in generator
    drawings = (ROOT / "tools" / "icones_usinages.py").read_text(encoding="utf-8")
    assert "def empreinte()" in drawings


def test_icone_de_l_arbre_et_double_clic() -> None:
    source = (GUI / "view_providers" / "part_machining.py").read_text(encoding="utf-8")
    assert '"Menuiserie_Footprint.svg"' in source and "is_footprint_family" in source
    assert "footprint import start_editing" in source and "is_footprint(" in source


def test_commande_sur_le_socle_de_percer_et_decouper() -> None:
    """Sélection, transaction abandonnée en cas de refus : celles de ``MachiningCommand``, dont
    l'empreinte ne redéfinit que le panneau."""
    classes = class_attributes(COMMANDS)
    assert "FootprintCommand" in classes
    text = COMMANDS.read_text(encoding="utf-8")
    assert "class FootprintCommand(MachiningCommand)" in text and "def open_panel" in text
    assert "openTransaction" not in text
    base = (GUI / "commands" / "machining.py").read_text(encoding="utf-8")
    assert "openTransaction" in base and "report_refusal" in base and "def open_panel" in base


def test_le_panneau_ecrit_par_l_api_sans_ouvrir_sa_transaction() -> None:
    """Création et modification par ``make_footprint`` et ``set_footprint`` dans la transaction du
    panneau (``transaction=False``), jamais par une écriture directe."""
    calls = [
        (node.func.attr, "transaction" in [kw.arg for kw in node.keywords])
        for node in ast.walk(tree(PANELS / "footprint.py"))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"make_footprint", "set_footprint"}
    ]
    assert sorted(calls) == [
        ("make_footprint", True),
        ("set_footprint", True),
        ("set_footprint", True),
    ]
    assert "transaction=False" in (PANELS / "footprint.py").read_text(encoding="utf-8")


def test_designation_dans_la_vue_3d_seulement_le_temps_du_panneau() -> None:
    panel = (PANELS / "footprint.py").read_text(encoding="utf-8")
    assert "ThroughPicker" in panel and ".start()" in panel and ".stop()" in panel
    picker = (PANELS / "footprint_pick.py").read_text(encoding="utf-8")
    assert "ControlModifier" in picker and "is_furniture" in picker  # Ctrl + clic ; pas d'ensemble


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_fichiers_courts_et_qt_par_pyside(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert len(text.splitlines()) < MAX_LINES
    assert "PySide2" not in text and "PySide6" not in text


def test_noms_d_objets_du_panneau() -> None:
    text = "".join(path.read_text(encoding="utf-8") for path in MODULES)
    for name in OBJECT_NAMES:
        assert f'"{name}"' in text, name
    assert 'f"through_{' in text


def test_chaine_visible_traduisible() -> None:
    """Chaque libellé du panneau passe par ``translated`` ou ``QT_TRANSLATE_NOOP`` : pas de
    ``setText`` ni de titre en français écrit en dur."""
    assert {path.name: hard_coded_labels(path) for path in MODULES} == {
        path.name: [] for path in MODULES
    }


def test_le_panneau_decouper_ne_propose_plus_de_vignette_empreinte() -> None:
    """L'empreinte d'une autre pièce a sa commande : plus de vignette grisée dans « Découper »."""
    form = (PANELS / "machining_form.py").read_text(encoding="utf-8")
    thumbs = (PANELS / "machining_thumbs.py").read_text(encoding="utf-8")
    assert "FOOTPRINT" not in form + thumbs
    assert 'QT_TRANSLATE_NOOP("Menuiserie", "Empreinte")' not in form
