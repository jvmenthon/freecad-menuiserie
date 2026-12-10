# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages de la pièce seule dans le plan de pièce et la liste de débit (lot U-e, ADR 0083) :
une ligne par usinage dans le tableau des usinages, sur sa face nommée ; résumé dans la colonne
« Remarque » du débit (liste, CSV, feuille) ; usinage impossible ignoré partout."""

from __future__ import annotations

from typing import Any

import pytest

from tests.etat_objets import objet_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")
drawing_parts = pytest.importorskip("freecad.menuiserie.features.drawing_parts")

LINE_OF_HOLES = api.Drilling(
    params=api.HoleParams(diameter=5.0, depth=12.0),
    series=api.Series(api.SeriesKind.LINE, u=api.Spacing(count=4, step=32.0)),
)
OPENING = api.Cutout(params=api.ShapeParams(length=100.0, width=50.0))


def rows(blank: Any) -> list[str]:
    """Lignes du tableau des usinages de la pièce, mots du menuisier (sans titre)."""
    found, extra = drawing_parts.part_details(blank)
    assert found == []  # aucun assemblage : seuls les usinages de la pièce seule
    return [drawing_parts.translated(template, values) for template, values in extra]


def test_une_ligne_par_usinage_sur_sa_face_nommee(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_drilling(blank, LINE_OF_HOLES)
    api.make_cutout(blank, OPENING)
    document.recompute()
    first, second = rows(blank)
    assert first == "4 trous Ø 5 prof. 12, pas 32 (Parement)"
    assert second.startswith("lumière rectangle 100 \u00d7 50 débouchante")
    assert second.endswith("(Parement)")
    assert not [obj.Name for obj in document.Objects if objet_casse(obj)]


def test_trou_lame_une_seule_ligne_sur_le_chant(document: Any, board: Any) -> None:
    blank = board(document)
    params = api.HoleParams(8.0, 0.0, counterbore_diameter=16.0, counterbore_depth=3.0)
    api.make_drilling(
        blank, api.Drilling(api.HoleFamily.COUNTERBORE, api.Face.Y_POS, params=params)
    )
    (line,) = rows(blank)
    assert line.startswith("trou lamé Ø 8 / Ø 16 \u00d7 3 débouchant")
    assert line.endswith("(Chant 1)")


def test_usinage_impossible_ignore(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank, LINE_OF_HOLES)
    drilling.Depth = 500.0  # plus que l'épaisseur traversée : refusé, signalé, ignoré
    document.recompute()
    assert rows(blank) == []
    assert api.cut_list_of(document).lines[0].machinings == ()


def test_resume_dans_le_debit_liste_csv_et_feuille(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_drilling(blank, LINE_OF_HOLES)
    api.make_cutout(blank, OPENING)
    document.recompute()
    (line,) = api.cut_list_of(document).lines
    assert [(m.kind.value, m.count) for m in line.machinings] == [("hole", 4), ("opening", 1)]
    sheet = api.make_cut_list(document)
    cells = [
        str(sheet.getContents(f"{col}{row}")) for col in "ABCDEFGHIJKLMNOP" for row in range(1, 16)
    ]
    assert any("usinages : 4 trous, 1 lumière" in cell for cell in cells)
