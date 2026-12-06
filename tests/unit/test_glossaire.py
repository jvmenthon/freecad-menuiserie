# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vocabulaire des textes traduisibles (``docs/glossaire.md``, J13) : « ensemble » désigne l'objet
``Furniture`` ; « ouvrage », « meuble », « joint » et « nomenclature » n'y servent plus, hors
gabarits de meuble et intitulé du cartouche des plans. Sont lus les textes de
``QT_TRANSLATE_NOOP`` et des appels ``translate`` / ``translated`` (revue de la PR #303)."""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import pytest

from tests.unit.aides import ROOT
from tests.unit.aides_freecad import simulated_freecad

PACKAGE = ROOT / "freecad" / "menuiserie"
FORBIDDEN = re.compile(r"\b(ouvrages?|meubles?|joints?|nomenclatures?)\b", re.IGNORECASE)
TRANSLATING_CALLS = {"QT_TRANSLATE_NOOP", "translate", "translated", "translate_text"}
PLACEHOLDER = re.compile(r"\{[^{}]*\}")  # ``{joint}`` : nom d'un paramètre, pas un texte
ALLOWED = {
    # (fichier relatif au paquet, texte) : intitulé du cartouche des plans, en français fixe
    ("gui/task_panels/drawing.py", "Ouvrage"),
}


def _marked_texts(path: Path) -> list[str]:
    """Textes littéraux des appels ``QT_TRANSLATE_NOOP(contexte, texte)`` (et ``translate``…) de
    ``path`` : tout argument chaîne de ces appels, sans ses ``{paramètres}``."""
    texts: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", getattr(node.func, "attr", "")) in TRANSLATING_CALLS
        ):
            texts.extend(
                PLACEHOLDER.sub("", arg.value)
                for arg in node.args
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            )
    return texts


def test_le_detecteur_lit_les_textes_de_translate(tmp_path: Path) -> None:
    sample = tmp_path / "exemple.py"
    sample.write_text(
        "a = translate('Menuiserie', 'le long du joint')\n"
        "b = QT_TRANSLATE_NOOP('Menuiserie', \"Assemblage « {joint} »\")\n",
        encoding="utf-8",
    )
    found = [text for text in _marked_texts(sample) if FORBIDDEN.search(text)]
    assert found == ["le long du joint"]  # le paramètre ``{joint}`` n'est pas un texte


def test_les_textes_traduisibles_disent_ensemble() -> None:
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        relative = path.relative_to(PACKAGE).as_posix()
        if relative.startswith("core/templates/"):  # « meuble » au sens du gabarit
            continue
        for text in _marked_texts(path):
            if FORBIDDEN.search(text) and (relative, text) not in ALLOWED:
                found.append((relative, text))
    assert found == []


def test_les_deux_pieces_gardent_leur_nom() -> None:
    """Commande « Pièce de bois » (``WoodPart``) et « Convertir en pièce en bois »
    (``ShapedPart``) : deux objets, deux noms (ADR 0020)."""
    wood = (PACKAGE / "gui" / "commands" / "wood_part.py").read_text(encoding="utf-8")
    shaped = (PACKAGE / "gui" / "commands" / "shaped_part.py").read_text(encoding="utf-8")
    assert '"Pièce de bois"' in wood
    assert '"Convertir en pièce en bois"' in shaped
    assert "pièce en bois" not in wood


def test_le_glossaire_existe_et_cite_les_termes() -> None:
    text = (ROOT / "docs" / "glossaire.md").read_text(encoding="utf-8")
    for term in ("pièce de bois", "pièce en bois", "ensemble", "meuble"):
        assert f"**{term}**" in text


def test_un_seul_titre_de_plan_pour_la_page_la_transaction_le_panneau_et_le_cartouche(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """« Plan de l'ensemble » est défini une fois (``drawing_title.TITLE``) et réutilisé ; le
    texte de production du cartouche est contrôlé ici (revue de la PR #303, R6, testeur 7)."""
    with simulated_freecad(monkeypatch):
        title = importlib.import_module("freecad.menuiserie.features.drawing_title")
        drawing = importlib.import_module("freecad.menuiserie.features.drawing")
        assert title.TITLE == "Plan de l'ensemble"
        assert drawing.TITLE is title.TITLE
    sources = [
        path.relative_to(PACKAGE).as_posix()
        for path in sorted(PACKAGE.rglob("*.py"))
        if 'QT_TRANSLATE_NOOP("Menuiserie", "Plan de l\'ensemble")' in path.read_text("utf-8")
    ]
    assert sources == ["features/drawing_title.py"]
