# SPDX-License-Identifier: LGPL-2.1-or-later
"""Page « Menuiserie » des préférences (ADR 0069) : textes déclarés à la traduction, inscription
dans l'interface. La page Qt elle-même est jouée dans FreeCAD (``tests/qtest``)."""

from __future__ import annotations

import ast

from freecad.menuiserie.kit.config import TEXTS
from freecad.menuiserie.kit.config.import_model import IMPORT_TEXTS
from freecad.menuiserie.kit.config.page_model import PAGE_TEXTS
from tests.unit.aides import ROOT, imported_modules

PACKAGE = ROOT / "freecad" / "menuiserie"
PAGE = PACKAGE / "gui" / "preferences_page.py"
INIT_GUI = PACKAGE / "init_gui.py"


KIT = PACKAGE / "kit" / "config"


def _marked_texts(module: str, name: str) -> list[str]:
    """Textes marqués ``QT_TRANSLATE_NOOP`` des constantes de ``name`` (tuple de noms) dans
    ``kit/config/<module>.py``, dans l'ordre du tuple."""
    tree = ast.parse((KIT / f"{module}.py").read_text(encoding="utf-8"))
    marked: dict[str, str] = {}
    listed: list[str] = []
    for node in tree.body:
        if not (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)):
            continue
        value = node.value
        if node.target.id == name:
            assert isinstance(value, ast.Tuple)
            listed = [elt.id for elt in value.elts if isinstance(elt, ast.Name)]
        elif isinstance(value, ast.Call) and getattr(value.func, "id", "") == "QT_TRANSLATE_NOOP":
            marked[node.target.id] = ast.literal_eval(value.args[1])
    return [marked[constant] for constant in listed]


def test_textes_de_la_page_generique_marques_par_le_kit() -> None:
    """Le kit marque lui-même ses textes : l'atelier n'a rien à recopier (m10)."""
    assert _marked_texts("page_model", "PAGE_TEXTS") == list(PAGE_TEXTS)
    assert "PAGE_TEXTS" not in PAGE.read_text(encoding="utf-8")


def test_textes_de_l_apercu_et_de_l_echange_marques_par_le_kit() -> None:
    assert _marked_texts("import_model", "IMPORT_TEXTS") == list(IMPORT_TEXTS)
    assert "IMPORT_TEXTS" not in PAGE.read_text(encoding="utf-8")


def test_kit_expose_tous_ses_textes() -> None:
    assert (*PAGE_TEXTS, *IMPORT_TEXTS) == TEXTS


def test_page_inscrite_dans_l_interface_sans_import_lourd() -> None:
    source = INIT_GUI.read_text(encoding="utf-8")
    assert 'Gui.addPreferencePage(MenuiseriePreferences, "Menuiserie")' in source
    tree = ast.parse(source)
    top_level = {
        alias.name for node in tree.body if isinstance(node, ast.ImportFrom) for alias in node.names
    }
    assert "MenuiseriePreferencePage" not in top_level  # importée à l'ouverture de la boîte
    assert (PACKAGE / "resources" / "icons" / "preferences-menuiserie.svg").is_file()


def _function(name: str, owner: str | None = None) -> ast.FunctionDef:
    tree = ast.parse(INIT_GUI.read_text(encoding="utf-8"))
    nodes: list[ast.stmt] = tree.body
    if owner is not None:
        nodes = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner).body
    return next(n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == name)


def test_enregistrement_de_la_page_n_empeche_pas_l_atelier() -> None:
    """Icônes, traductions et page sont inscrites dans un ``try`` qui avertit : l'atelier reste
    enregistré si l'un d'eux échoue."""
    register = _function("register_preferences")
    (attempt,) = (n for n in register.body if isinstance(n, ast.Try))
    body = ast.unparse(ast.Module(attempt.body, []))
    for call in ("Gui.addLanguagePath", "Gui.addIconPath", "Gui.addPreferencePage"):
        assert call in body
    assert "PrintWarning" in ast.unparse(ast.Module(attempt.handlers[0].body, []))
    source = INIT_GUI.read_text(encoding="utf-8")
    assert source.index("Gui.addWorkbench(") < source.index("\nregister_preferences()")


def test_page_de_repli_si_la_vraie_page_echoue() -> None:
    """La construction de la page est essayée ; sinon l'erreur est journalisée et une page de
    repli (``PySide`` seul) prend sa place."""
    init = _function("__init__", "MenuiseriePreferences")
    (attempt,) = (n for n in init.body if isinstance(n, ast.Try))
    handler = ast.unparse(ast.Module(attempt.handlers[0].body, []))
    assert "PrintError" in handler
    assert "FallbackPage" in handler
    fallback = PACKAGE / "gui" / "preferences_fallback.py"
    roots = {m.split(".")[0] for m in imported_modules(fallback)} - {"__future__"}
    assert roots == {"PySide"}
