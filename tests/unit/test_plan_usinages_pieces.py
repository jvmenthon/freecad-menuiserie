# SPDX-License-Identifier: LGPL-2.1-or-later
"""Plan de pièce : usinages de la pièce seule écrits en mots de menuisier (U-e, ADR 0083)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.drawing import tooling_line
from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    Drilling,
    Face,
    GrooveParams,
    HoleFamily,
    HoleParams,
    NotchParams,
    NotchSide,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeKind,
    ShapeParams,
    Spacing,
    machining_text,
)

SIZE = PartSize(800.0, 400.0, 19.0)


def line(count: int, step: float = 32.0, **extra: object) -> Series:
    return Series(SeriesKind.LINE, SeriesDirection.U, u=Spacing(count, step), **extra)  # type: ignore[arg-type]


def test_serie_de_trous_une_seule_ligne_avec_le_nombre_et_le_pas() -> None:
    drilling = Drilling(params=HoleParams(5.0, 12.0), series=line(4))
    assert machining_text(drilling, str, SIZE) == "4 trous Ø 5 prof. 12, pas 32 (Parement)"


def test_trou_seul_debouchant_avec_sa_position() -> None:
    drilling = Drilling(
        params=HoleParams(8.0),
        u=Anchored(Anchor.START, 50.0),
        v=Anchored(Anchor.START, 15.5),
    )
    expected = "trou Ø 8 débouchant, à x 50 y 15,5 (Parement)"
    assert machining_text(drilling, str, SIZE) == expected


def test_trou_lame_est_une_ligne_malgre_ses_deux_formes() -> None:
    drilling = Drilling(
        HoleFamily.COUNTERBORE,
        Face.Z_NEG,
        params=HoleParams(8.0, 12.0, counterbore_diameter=16.0, counterbore_depth=3.0),
    )
    text = machining_text(drilling, str)
    assert text == "trou lamé Ø 8 / Ø 16 \u00d7 3 prof. 12 (Contre-parement)"


def test_lamage_et_fraisure_par_defaut() -> None:
    counterbore = Drilling(HoleFamily.COUNTERBORE, params=HoleParams(6.0, 10.0))
    countersink = Drilling(
        HoleFamily.COUNTERSINK, Face.Y_POS, params=HoleParams(4.0, 10.0, countersink_angle=82.0)
    )
    assert machining_text(counterbore) == "trou lamé Ø 6 / Ø 12 \u00d7 3 prof. 10 (Parement)"
    assert machining_text(countersink) == "trou fraisé Ø 4 / Ø 8 à 82° prof. 10 (Chant 1)"


@pytest.mark.parametrize(
    ("face", "name"),
    [
        (Face.Z_POS, "Parement"),
        (Face.Z_NEG, "Contre-parement"),
        (Face.Y_POS, "Chant 1"),
        (Face.Y_NEG, "Chant 2"),
        (Face.X_POS, "Bout 1"),
        (Face.X_NEG, "Bout 2"),
    ],
)
def test_face_nommee(face: Face, name: str) -> None:
    assert machining_text(Drilling(face=face)).endswith(f"({name})")


def test_lumiere_rectangle_debouchante() -> None:
    cutout = Cutout(u=Anchored(Anchor.START, 100.0), v=Anchored(Anchor.START, 60.0))
    expected = "lumière rectangle 100 \u00d7 50 débouchante, à x 100 y 60 (Parement)"
    assert machining_text(cutout, str, SIZE) == expected


def test_lumiere_en_poche_et_formes() -> None:
    pocket = Cutout(depth=6.0, params=ShapeParams(length=80.0, width=40.0, corner_radius=5.0))
    round_ = Cutout(shape=ShapeKind.ROUND, params=ShapeParams(diameter=60.0), depth=4.0)
    assert machining_text(pocket) == "lumière rectangle 80 \u00d7 40 R 5 prof. 6 (Parement)"
    assert machining_text(round_) == "lumière ronde Ø 60 prof. 4 (Parement)"


def test_decoupe_de_bord() -> None:
    cutout = Cutout(CutoutFamily.EDGE_CUT, shape=ShapeKind.ROUND, params=ShapeParams(diameter=30.0))
    assert machining_text(cutout) == "découpe de bord ronde Ø 30 débouchante (Parement)"


def test_encoche_au_coin_et_sur_un_bord() -> None:
    corner = Cutout(CutoutFamily.NOTCH, notch=NotchParams(40.0, 20.0))
    edge = Cutout(
        CutoutFamily.NOTCH,
        depth=5.0,
        notch=NotchParams(40.0, 20.0, inner_radius=3.0, side=NotchSide.U_START),
    )
    assert machining_text(corner) == "encoche 40 \u00d7 20 au coin débouchante (Parement)"
    assert machining_text(edge) == (
        "encoche 40 \u00d7 20 sur un bord prof. 5, angles intérieurs R 3 (Parement)"
    )


def test_rainure_arretee_et_filante() -> None:
    stopped = Cutout(
        CutoutFamily.GROOVE, Face.Y_NEG, depth=8.0, groove=GrooveParams(8.0, 20.0, 20.0, True)
    )
    running = Cutout(CutoutFamily.GROOVE, depth=0.0, groove=GrooveParams(6.0))
    assert machining_text(stopped) == "rainure arrêtée 8 \u00d7 8, bouts ronds (Chant 2)"
    assert machining_text(running) == "rainure filante 6 débouchante (Parement)"


def test_coins_arrondis_et_pans_coupes() -> None:
    rounded = Cutout(CutoutFamily.CORNER, corner=CornerParams(radius=20.0))
    one = Cutout(
        CutoutFamily.CORNER, corner=CornerParams(radius=20.0, corners=(Corner.START_START,))
    )
    chamfer = Cutout(
        CutoutFamily.CORNER,
        corner=CornerParams(CornerKind.CHAMFER, distance_u=15.0, distance_v=10.0),
    )
    assert machining_text(rounded) == "4 coins arrondis R 20 (Parement)"
    assert machining_text(one) == "coin arrondi R 20 (Parement)"
    assert machining_text(chamfer) == "4 pans coupés 15 \u00d7 10 (Parement)"


def test_grille_et_pas_calcule_pour_une_repartition() -> None:
    grid = Series(
        SeriesKind.GRID, u=Spacing(2, 100.0), v=Spacing(3, 0.0, margin_start=50.0, margin_end=50.0)
    )
    text = machining_text(Drilling(params=HoleParams(5.0, 10.0), series=grid), str, SIZE)
    assert text == "6 trous Ø 5 prof. 10, en grille 2 \u00d7 3, pas 100 \u00d7 150 (Parement)"
    without_size = machining_text(Drilling(params=HoleParams(5.0, 10.0), series=grid))
    assert without_size == "6 trous Ø 5 prof. 10, en grille 2 \u00d7 3, pas 100 (Parement)"


def test_traduction_de_chaque_mot() -> None:
    words = {
        "trous": "holes",
        "prof. {depth}": "depth {depth}",
        "Parement": "Face",
        "pas {step}": "step {step}",
    }
    text = machining_text(
        Drilling(params=HoleParams(5.0, 12.0), series=line(4)), lambda w: words.get(w, w)
    )
    assert text == "4 holes Ø 5 depth 12, step 32 (Face)"


def test_ligne_du_tableau_avec_ou_sans_libelle() -> None:
    drilling = Drilling(params=HoleParams(5.0, 12.0), series=line(4))
    template, values = tooling_line("Passe-câble", drilling, SIZE)
    assert template.format_map(values) == "Passe-câble : 4 trous Ø 5 prof. 12, pas 32 (Parement)"
    template, values = tooling_line("", drilling, SIZE)
    assert template.format_map(values) == "4 trous Ø 5 prof. 12, pas 32 (Parement)"
    assert "label" not in values
