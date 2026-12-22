# SPDX-License-Identifier: LGPL-2.1-or-later
"""Noms des barres d'outils et du menu (J6) : FreeCAD reçoit la chaîne source
``QT_TRANSLATE_NOOP("Workbench", …)``, la traduit lui-même et s'en sert comme clé stable de l'état
enregistré des barres ; l'atelier ne la traduit jamais avant."""

from __future__ import annotations

import ast

from tests.unit.aides import ROOT

INIT_GUI = ROOT / "freecad" / "menuiserie" / "init_gui.py"


def _calls(name: str) -> list[ast.Call]:
    tree = ast.parse(INIT_GUI.read_text(encoding="utf-8"))
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == name
    ]


def test_les_barres_et_le_menu_recoivent_la_chaine_source() -> None:
    calls = _calls("appendToolbar") + _calls("appendMenu")
    assert len(calls) == 2
    for call in calls:
        title = call.args[0]
        translating = [
            node.func
            for node in ast.walk(title)
            if isinstance(node, ast.Call)
            and getattr(node.func, "id", getattr(node.func, "attr", "")) == "translate"
        ]
        assert translating == [], ast.unparse(call)  # traduit trop tôt : clé d'état instable


def test_le_menu_est_marque_pour_la_traduction() -> None:
    (menu,) = _calls("appendMenu")
    title = menu.args[0]
    assert isinstance(title, ast.Call)
    assert [ast.literal_eval(arg) for arg in title.args] == ["Workbench", "&Menuiserie"]


def test_chaque_barre_porte_le_nom_d_atelier_et_son_theme() -> None:
    tree = ast.parse(INIT_GUI.read_text(encoding="utf-8"))
    titles = [
        ast.literal_eval(node.args[1])
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and getattr(node.func, "id", "") == "QT_TRANSLATE_NOOP"
        and node.args[0].value == "Workbench"  # type: ignore[attr-defined]
        and ast.literal_eval(node.args[1]).startswith("Menuiserie : ")
    ]
    assert len(titles) == 9  # dont « Menuiserie : Usinages » (PR #300)
    assert len(set(titles)) == 9


def test_icone_de_la_finition_des_chants_porte_le_nom_de_la_commande() -> None:
    """J14 : ADR 0007 § 4, ``Menuiserie_*.svg`` reprend l'identifiant anglais de la commande."""
    from freecad.menuiserie import ICONS_DIR

    assert (ICONS_DIR / "Menuiserie_EdgeFinish.svg").is_file()
    assert not (ICONS_DIR / "Menuiserie_FinitionChants.svg").exists()
    view_provider = ROOT / "freecad" / "menuiserie" / "gui" / "view_providers" / "edge_profile.py"
    assert 'ICON: Final = "Menuiserie_EdgeFinish.svg"' in view_provider.read_text(encoding="utf-8")
    assert '"Menuiserie_EdgeFinish.svg"' in (ROOT / "tools" / "generer_icones.py").read_text(
        encoding="utf-8"
    )
