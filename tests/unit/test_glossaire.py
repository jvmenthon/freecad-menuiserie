# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vocabulaire des textes traduisibles (``docs/glossaire.md``, J13) : « ensemble » désigne l'objet
``Furniture`` ; « ouvrage » et « meuble » n'y servent plus, hors gabarits de meuble et intitulé du
cartouche des plans."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from tests.unit.aides import ROOT

PACKAGE = ROOT / "freecad" / "menuiserie"
FORBIDDEN = re.compile(r"\b(ouvrages?|meubles?)\b", re.IGNORECASE)
ALLOWED = {
    # (fichier relatif au paquet, texte) : intitulé du cartouche des plans, en français fixe
    ("gui/task_panels/drawing.py", "Ouvrage"),
}


def _marked_texts(path: Path) -> list[str]:
    """Textes littéraux des appels ``QT_TRANSLATE_NOOP(contexte, texte)`` de ``path``."""
    texts: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", getattr(node.func, "attr", "")) == "QT_TRANSLATE_NOOP"
            and len(node.args) == 2
            and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)
        ):
            texts.append(node.args[1].value)
    return texts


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
