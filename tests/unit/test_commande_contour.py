# SPDX-License-Identifier: LGPL-2.1-or-later
"""Commande « Contour », panneau et poignées (ADR 0083, lot U-g) vérifiés sans FreeCAD, par analyse
statique : les modules de ``gui/`` importent ``FreeCADGui``. Le comportement est vérifié dans
FreeCAD par ``tests/qtest/scenario_contour.py`` et ``tests/integration``."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from freecad.menuiserie import ICONS_DIR
from tests.unit.aides import ROOT, hard_coded_labels
from tests.unit.test_commandes_assemblages import (
    commands_of,
    init_gui_themes,
    noop,
    registered_commands,
    tree,
)

PACKAGE = ROOT / "freecad" / "menuiserie"
GUI = PACKAGE / "gui"
COMMANDS = GUI / "commands" / "contour.py"
PANELS = GUI / "task_panels"
HANDLES = GUI / "contour_handles.py"
FACE_HANDLES = GUI / "face_handles.py"  # socle commun : plan de la face, incrustation, filtre
MODULES = (COMMANDS, PANELS / "contour.py", PANELS / "contour_form.py", HANDLES, FACE_HANDLES)
CONTOUR = "Menuiserie_Contour"
# Noms d'objets Qt : contrat avec les scénarios QTest.
OBJECT_NAMES = (
    "ContourTaskPanel",
    "pointBox",
    "reference_",
    "offset_",
    "radius",
    "helpLabel",
    "messageLabel",
)


def test_une_commande_et_son_texte() -> None:
    commands = commands_of(COMMANDS)
    assert set(commands) == {CONTOUR}
    attributes = commands[CONTOUR]
    assert noop(attributes["MENU_TEXT"]) == (CONTOUR, "Contour")
    context, tip = noop(attributes["TOOL_TIP"])
    assert (context, bool(tip.strip())) == (CONTOUR, True)
    assert {"TRANSACTION", "PREREQUISITE", "ICON"} <= set(attributes)


def test_commande_enregistree_dans_la_rubrique_usinages() -> None:
    assert registered_commands(COMMANDS) == [CONTOUR]
    assert init_gui_themes()["Usinages"][-1] == CONTOUR
    assert "contour.register()" in (PACKAGE / "init_gui.py").read_text(encoding="utf-8")


def test_aucune_icone_nouvelle_celle_de_decouper() -> None:
    """Une nouvelle icône exige trois propositions et le choix de jv : le contour partage celle de
    « Découper », dans la barre comme dans l'arbre."""
    assert not (ICONS_DIR / f"{CONTOUR}.svg").exists()
    assert 'ICON = "Menuiserie_Cutout.svg"' in COMMANDS.read_text(encoding="utf-8")
    assert (ICONS_DIR / "Menuiserie_Cutout.svg").is_file()
    source = (GUI / "view_providers" / "part_machining.py").read_text(encoding="utf-8")
    assert "CUT_ICON" in source  # contour compris


def test_double_clic_sur_le_contour_ouvre_son_panneau() -> None:
    source = (GUI / "view_providers" / "part_machining.py").read_text(encoding="utf-8")
    assert "contour import start_editing" in source and "is_contour(" in source


def test_commande_sur_le_socle_de_percer_et_decouper() -> None:
    text = COMMANDS.read_text(encoding="utf-8")
    assert "class ContourCommand(MachiningCommand)" in text and "def open_panel" in text
    assert "openTransaction" not in text and "parts[0]" in text


def test_le_panneau_ecrit_par_l_api_sans_ouvrir_sa_transaction() -> None:
    """Création et modification par ``make_contour`` et ``set_contour`` dans la transaction du
    panneau (``transaction=False``), jamais par une écriture directe."""
    calls = [
        (node.func.attr, "transaction" in [kw.arg for kw in node.keywords])
        for node in ast.walk(tree(PANELS / "contour.py"))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"make_contour", "set_contour"}
    ]
    assert sorted(calls) == [("make_contour", True), ("set_contour", True)]
    assert "transaction=False" in (PANELS / "contour.py").read_text(encoding="utf-8")


def test_poignees_posees_et_retirees_avec_le_panneau() -> None:
    panel = (PANELS / "contour.py").read_text(encoding="utf-8")
    assert "self.handles.start()" in panel and "self.handles.stop()" in panel
    assert "def _release_display" in panel


def test_poignees_filtre_d_application_pose_puis_retire() -> None:
    text = HANDLES.read_text(encoding="utf-8") + FACE_HANDLES.read_text(encoding="utf-8")
    assert "installEventFilter" in text and "removeEventFilter" in text
    assert "UNPICKABLE" not in text  # l'incrustation commune (Overlay) s'en charge
    assert "from freecad.menuiserie.gui.drag.overlay import Overlay" in text
    assert "Key_Delete" in text and "Key_Escape" in text and "MouseButtonDblClick" in text


def test_la_logique_des_gestes_est_dans_core() -> None:
    """Aucun calcul de géométrie dans ``gui/`` : projection, aimantation, insertion et suppression
    sont des fonctions pures de ``core/machining`` (testées sans FreeCAD)."""
    text = HANDLES.read_text(encoding="utf-8") + FACE_HANDLES.read_text(encoding="utf-8")
    for name in ("nearest_edge", "snapped", "inserted_point", "removed_point", "math."):
        assert name not in text, name
    assert "ray_plane_hit" in text and "ContourEditor" in text


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_fichiers_courts_et_qt_par_pyside(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 400
    assert "PySide2" not in text and "PySide6" not in text


def test_noms_d_objets_du_panneau() -> None:
    sources = (*MODULES, PANELS / "error_label.py")  # « messageLabel » y est nommée
    text = "".join(path.read_text(encoding="utf-8") for path in sources)
    for name in OBJECT_NAMES:
        assert f'"{name}' in text or f'f"{name}' in text, name


def test_chaine_visible_traduisible() -> None:
    assert {path.name: hard_coded_labels(path) for path in MODULES} == {
        path.name: [] for path in MODULES
    }
