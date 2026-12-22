# SPDX-License-Identifier: LGPL-2.1-or-later
"""Liste de débit : résumé des usinages de la pièce seule (U-e, ADR 0083)."""

from __future__ import annotations

import dataclasses

import pytest

from freecad.menuiserie.core.cutlist import (
    FRENCH_CSV,
    InvalidCutEntryError,
    MachiningCount,
    build_cut_list,
    line_remark,
    machinings_remark,
    table_sections,
    to_csv,
    to_html,
)
from freecad.menuiserie.core.machining import (
    Cutout,
    CutoutFamily,
    Drilling,
    Series,
    SeriesKind,
    Spacing,
    ToolingKind,
    element_count,
    tooling_kind,
)
from tests.unit.aides_debit import entry


def with_machinings(*counts: MachiningCount, mark: str = "T1") -> object:
    return dataclasses.replace(entry(mark, (800.0, 300.0, 19.0)), machinings=counts)


def first_line(*counts: MachiningCount) -> object:
    return build_cut_list([with_machinings(*counts)]).lines[0]  # type: ignore[list-item]


def test_resume_en_mots_de_menuisier() -> None:
    line = first_line(MachiningCount(ToolingKind.HOLE, 8), MachiningCount(ToolingKind.OPENING, 1))
    assert machinings_remark(line, str) == "usinages : 8 trous, 1 lumière"  # type: ignore[arg-type]


def test_pluriels_et_ordre_des_genres_independants_de_l_ordre_donne() -> None:
    line = first_line(
        MachiningCount(ToolingKind.GROOVE, 2),
        MachiningCount(ToolingKind.NOTCH, 1),
        MachiningCount(ToolingKind.HOLE, 1),
        MachiningCount(ToolingKind.HOLE, 3),
    )
    assert machinings_remark(line, str) == "usinages : 4 trous, 1 encoche, 2 rainures"  # type: ignore[arg-type]


def test_empreintes_comptees_en_dernier_dans_le_resume() -> None:
    """Lot U-i : une empreinte par pièce traversante, après les coins traités."""
    line = first_line(MachiningCount(ToolingKind.FOOTPRINT, 2), MachiningCount(ToolingKind.HOLE, 1))
    assert machinings_remark(line, str) == "usinages : 1 trou, 2 empreintes"  # type: ignore[arg-type]
    single = first_line(MachiningCount(ToolingKind.FOOTPRINT, 1))
    assert machinings_remark(single, str) == "usinages : 1 empreinte"  # type: ignore[arg-type]


def test_sans_usinage_pas_de_mention() -> None:
    line = first_line()
    assert machinings_remark(line, str) == ""  # type: ignore[arg-type]
    assert line_remark(line, str) == ""  # type: ignore[arg-type]


def test_la_mention_est_dans_la_colonne_remarque_avec_les_autres() -> None:
    line = first_line(MachiningCount(ToolingKind.CORNER, 4))
    assert line_remark(line, str) == "usinages : 4 coins traités"  # type: ignore[arg-type]


def test_pieces_de_memes_cotes_mais_d_usinages_differents_non_regroupees() -> None:
    entries = [
        with_machinings(MachiningCount(ToolingKind.HOLE, 4), mark="T1"),
        with_machinings(MachiningCount(ToolingKind.HOLE, 4), mark="T2"),
        with_machinings(MachiningCount(ToolingKind.HOLE, 6), mark="T3"),
        with_machinings(mark="T4"),
    ]
    lines = build_cut_list(entries).lines  # type: ignore[arg-type]
    assert sorted(line.quantity for line in lines) == [1, 1, 2]


def test_le_debit_reste_celui_de_la_brute() -> None:
    plain = build_cut_list([with_machinings()]).lines[0]  # type: ignore[list-item]
    machined = first_line(MachiningCount(ToolingKind.HOLE, 4))
    assert machined.rough == plain.rough  # type: ignore[attr-defined]
    assert machined.finished == plain.finished  # type: ignore[attr-defined]


def test_csv_html_et_feuille_portent_le_resume() -> None:
    cut_list = build_cut_list([with_machinings(MachiningCount(ToolingKind.HOLE, 8))])  # type: ignore[list-item]
    assert "usinages : 8 trous" in to_csv(cut_list, FRENCH_CSV)
    assert "usinages : 8 trous" in to_html(cut_list, str)
    rows = table_sections(cut_list, str, FRENCH_CSV)[0].rows
    assert rows[0][-1] == "usinages : 8 trous"


def test_traduction_appliquee_aux_mots_et_au_gabarit() -> None:
    line = first_line(MachiningCount(ToolingKind.HOLE, 2))
    english = {"usinages : {summary}": "machining: {summary}", "trous": "holes"}
    assert machinings_remark(line, lambda text: english.get(text, text)) == "machining: 2 holes"  # type: ignore[arg-type]


@pytest.mark.parametrize("count", [0, -1, True, 1.5])
def test_nombre_invalide_refuse(count: object) -> None:
    with pytest.raises(InvalidCutEntryError):
        MachiningCount(ToolingKind.HOLE, count)  # type: ignore[arg-type]


def test_genre_invalide_refuse() -> None:
    with pytest.raises(InvalidCutEntryError):
        MachiningCount("hole", 1)  # type: ignore[arg-type]


def test_entree_avec_un_usinage_invalide_refusee() -> None:
    with pytest.raises(InvalidCutEntryError):
        dataclasses.replace(entry("T1", (800.0, 300.0, 19.0)), machinings=("trou",))  # type: ignore[arg-type]


def test_genre_et_nombre_d_une_description() -> None:
    line = Series(SeriesKind.LINE, u=Spacing(count=4, step=32.0))
    grid = Series(SeriesKind.GRID, u=Spacing(count=2, step=32.0), v=Spacing(count=3, step=32.0))
    assert tooling_kind(Drilling(series=line)) is ToolingKind.HOLE
    assert element_count(Drilling(series=line)) == 4
    assert element_count(Drilling(series=grid)) == 6
    assert tooling_kind(Cutout()) is ToolingKind.OPENING
    assert tooling_kind(Cutout(family=CutoutFamily.GROOVE)) is ToolingKind.GROOVE
    assert element_count(Cutout(family=CutoutFamily.CORNER)) == 4
