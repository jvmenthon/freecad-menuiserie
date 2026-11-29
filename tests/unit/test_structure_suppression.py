# SPDX-License-Identifier: LGPL-2.1-or-later
"""« Supprimer » du panneau « Structure » (ADR 0074) : ensembles supprimés avec leur contenu,
autres lignes par la suppression de FreeCAD (logique pure, garde-fous statiques)."""

from __future__ import annotations

from freecad.menuiserie.core.structure_actions import split_delete
from tests.unit.aides import ROOT
from tests.unit.test_structure_actions import make_facts

GUI_ACTIONS = ROOT / "freecad" / "menuiserie" / "gui" / "structure_actions.py"


def test_un_ensemble_part_avec_son_contenu() -> None:
    assert split_delete(make_facts(), ["Bureau"]) == (("Bureau",), ())


def test_pieces_libres_par_la_suppression_de_freecad() -> None:
    assert split_delete(make_facts(), ["Planche", "Planche"]) == ((), ("Planche",))


def test_ligne_dans_un_ensemble_choisi_non_reprise() -> None:
    keys = ["Fond", "Bureau", "Tiroir", "Plateau"]  # tout est dans le Bureau
    assert split_delete(make_facts(), keys) == (("Bureau",), ())


def test_sous_ensemble_seul_et_piece_d_un_autre_ensemble() -> None:
    keys = ["Tiroir", "Etagere", "Joue", "JoueT"]
    assert split_delete(make_facts(), keys) == (("Tiroir",), ("Etagere", "Joue"))


def test_deux_ensembles_dans_l_ordre_choisi() -> None:
    assert split_delete(make_facts(), ["Armoire", "Planche", "Bureau"]) == (
        ("Armoire", "Bureau"),
        ("Planche",),
    )


def test_touche_suppr_dans_le_panneau() -> None:
    """Suppr passe par l'entrée « Supprimer » du menu (mêmes refus), pas par le raccourci global
    de FreeCAD qui supprimerait l'ensemble seul."""
    text = GUI_ACTIONS.read_text(encoding="utf-8")
    assert "QtCore.Qt.Key_Delete: Action.DELETE" in text
    assert "api.delete_furniture(" in text
