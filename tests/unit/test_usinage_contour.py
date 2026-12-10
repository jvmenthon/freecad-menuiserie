# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour modifiable de la pièce, partie pure (lot U-g, spécification § 5 ter et § 13) : points
ancrés, validation (face, nombre, points dans la brute, contour simple, rayon), contour gardé borné
à la brute, prisme de la matière gardée, valeurs de propriétés, texte du plan et résumé du débit."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.machining import (
    PROPERTY_DEFAULTS,
    Anchor,
    Anchored,
    ContourCut,
    ContourPoint,
    Face,
    MachiningError,
    PartSize,
    ToolingKind,
    check_contour,
    contour_points,
    contour_prism,
    description_from_values,
    description_solids,
    element_count,
    is_contour_family,
    machining_text,
    removes_nothing,
    tooling_kind,
    values_from_description,
)
from freecad.menuiserie.core.machining._contour_cut import contour_elements

SIZE = PartSize(600.0, 400.0, 18.0)


def at(u: float, v: float, radius: float = 0.0) -> ContourPoint:
    """Point ancré sur le début de chaque axe."""
    return ContourPoint(Anchored(Anchor.START, u), Anchored(Anchor.START, v), radius)


def pentagon() -> ContourCut:
    """Planche dont le coin (fin, fin) est coupé en biseau."""
    return ContourCut(
        (at(0, 0), at(600, 0), at(600, 300), at(500, 400), at(0, 400)),
    )


# --- description ------------------------------------------------------------------------------


def test_contour_neuf_les_quatre_coins_de_la_face() -> None:
    cut = ContourCut()
    assert cut.face is Face.Z_POS
    assert contour_points(cut, SIZE) == ((0.0, 0.0), (600.0, 0.0), (600.0, 400.0), (0.0, 400.0))
    assert removes_nothing(SIZE, cut)


def test_les_coins_neufs_suivent_une_piece_qui_s_allonge() -> None:
    longer = PartSize(900.0, 400.0, 18.0)
    assert contour_points(ContourCut(), longer)[1] == (900.0, 0.0)


def test_un_point_ancre_sur_la_fin_reste_a_sa_distance_du_bout() -> None:
    point = ContourPoint(Anchored(Anchor.END, 30.0), Anchored(Anchor.CENTER, -50.0))
    assert point.resolve((600.0, 400.0)) == (570.0, 150.0)
    assert point.resolve((900.0, 400.0)) == (870.0, 150.0)


@pytest.mark.parametrize("face", [Face.X_POS, Face.X_NEG, Face.Y_POS, Face.Y_NEG])
def test_seulement_les_grandes_faces(face: Face) -> None:
    with pytest.raises(MachiningError, match="parement"):
        ContourCut(face=face)


def test_contre_parement_permis() -> None:
    assert ContourCut(face=Face.Z_NEG).face is Face.Z_NEG


def test_au_moins_trois_points_et_au_plus_soixante_quatre() -> None:
    with pytest.raises(MachiningError, match="3 à 64"):
        ContourCut((at(0, 0), at(10, 0)))
    with pytest.raises(MachiningError, match="3 à 64"):
        ContourCut(tuple(at(i, i % 2) for i in range(65)))


def test_rayon_nul_ou_d_au_moins_un_dixieme() -> None:
    assert at(0, 0, 0.0).radius == 0.0
    with pytest.raises(MachiningError, match="rayon"):
        at(0, 0, 0.05)
    with pytest.raises(MachiningError):
        at(0, 0, math.nan)


# --- validation -------------------------------------------------------------------------------


def test_contour_valide_donne_ses_elements() -> None:
    assert len(check_contour(pentagon(), SIZE)) == 5


def test_point_hors_de_la_brute_refuse() -> None:
    cut = ContourCut((at(0, 0), at(650, 0), at(600, 400), at(0, 400)))
    with pytest.raises(MachiningError, match="point 2 est hors de la pièce"):
        check_contour(cut, SIZE)


def test_point_a_la_limite_de_la_brute_permis() -> None:
    check_contour(ContourCut((at(0, 0), at(600, 0), at(600, 400))), SIZE)


def test_contour_qui_se_recoupe_refuse() -> None:
    bowtie = ContourCut((at(0, 0), at(600, 400), at(600, 0), at(0, 400)))
    with pytest.raises(MachiningError, match="contour est impossible"):
        check_contour(bowtie, SIZE)


def test_points_alignes_refuses() -> None:
    with pytest.raises(MachiningError):
        check_contour(ContourCut((at(0, 0), at(100, 0), at(300, 0))), SIZE)


def test_rayon_trop_grand_refuse() -> None:
    cut = ContourCut((at(0, 0, 500.0), at(600, 0), at(600, 400), at(0, 400)))
    with pytest.raises(MachiningError, match="trop grand"):
        check_contour(cut, SIZE)


def test_sommet_arrondi_donne_un_arc_dans_la_brute() -> None:
    cut = ContourCut((at(0, 0, 40.0), at(600, 0), at(600, 400), at(0, 400)))
    elements = contour_elements(SIZE, cut)
    assert len(elements) == 5  # quatre côtés (le premier raccourci) et l'arc
    assert not removes_nothing(SIZE, cut)


def test_le_contour_ne_depasse_jamais_la_brute() -> None:
    elements = contour_elements(SIZE, pentagon())
    low, high = _bounds(elements)
    assert low == (0.0, 0.0) and high == (600.0, 400.0)


def _bounds(elements: object) -> tuple[tuple[float, float], tuple[float, float]]:
    from freecad.menuiserie.core.machining._contour import section_of

    low, high = section_of(elements).bounds()  # type: ignore[arg-type]
    return (round(low[0], 6), round(low[1], 6)), (round(high[0], 6), round(high[1], 6))


# --- prisme de la matière gardée ----------------------------------------------------------------


def test_prisme_du_contour_epaisseur_et_depassement() -> None:
    prism = contour_prism(SIZE, pentagon())
    assert prism.length == pytest.approx(18.0 + 2 * 0.01)
    expected = 600 * 400 - 100 * 100 / 2  # le biseau enlève un triangle de 100 x 100
    assert prism.section.area() == pytest.approx(expected)
    assert prism.origin.z == pytest.approx(18.01)  # au-delà du parement Z+, vers la matière
    assert prism.direction.z == -1.0


def test_prisme_du_contre_parement_entre_par_l_autre_face() -> None:
    prism = contour_prism(SIZE, ContourCut(pentagon().points, Face.Z_NEG))
    assert prism.origin.z == pytest.approx(-0.01)
    assert prism.direction.z == 1.0


def test_un_contour_egal_a_la_face_n_enleve_rien() -> None:
    assert removes_nothing(SIZE, ContourCut())
    assert not removes_nothing(SIZE, pentagon())


def test_un_contour_plus_petit_enleve_de_la_matiere() -> None:
    inner = ContourCut((at(50, 50), at(550, 50), at(550, 350), at(50, 350)))
    assert not removes_nothing(SIZE, inner)


# --- propriétés (persistance) -----------------------------------------------------------------


def test_aller_retour_des_proprietes() -> None:
    cut = ContourCut(
        (
            ContourPoint(Anchored(Anchor.START, 0.0), Anchored(Anchor.START, 0.0), 12.5),
            ContourPoint(Anchored(Anchor.END, 0.0), Anchored(Anchor.START, 0.0)),
            ContourPoint(Anchored(Anchor.END, 100.0), Anchored(Anchor.CENTER, 20.0)),
        ),
        Face.Z_NEG,
    )
    values = values_from_description(cut)
    assert values["Family"] == "contour" and values["Face"] == "Z-"
    assert values["ShapePoints"] == [(0.0, 0.0, 12.5), (0.0, 0.0, 0.0), (100.0, 20.0, 0.0)]
    assert values["ContourAnchors"] == ["start:start", "end:start", "end:center"]
    assert description_from_values({**PROPERTY_DEFAULTS, **values}) == cut


def test_document_d_avant_les_references_ancre_sur_le_debut() -> None:
    values = {
        **PROPERTY_DEFAULTS,
        "Family": "contour",
        "ShapePoints": [(0, 0, 0), (9, 0, 0), (9, 9, 0)],
    }
    cut = description_from_values(values)
    assert isinstance(cut, ContourCut)
    assert all(p.u.reference is Anchor.START and p.v.reference is Anchor.START for p in cut.points)


def test_reference_inconnue_refusee() -> None:
    values = {**PROPERTY_DEFAULTS, **values_from_description(ContourCut())}
    values["ContourAnchors"] = ["milieu:start", *values["ContourAnchors"][1:]]
    with pytest.raises(ValueError, match="milieu"):
        description_from_values(values)


def test_le_contour_ajoute_sa_famille_a_la_fin() -> None:
    assert is_contour_family("contour") and not is_contour_family("sketch")
    assert PROPERTY_DEFAULTS["ContourAnchors"] == []


def test_aucun_solide_de_plan_le_contour_est_calcule_par_freecad() -> None:
    assert description_solids(SIZE, ContourCut()) == ()


# --- plan de pièce et débit -------------------------------------------------------------------


def test_texte_du_plan() -> None:
    assert machining_text(pentagon()) == "contour à 5 points (Parement)"
    assert machining_text(ContourCut(pentagon().points, Face.Z_NEG)).endswith("(Contre-parement)")


def test_resume_du_debit() -> None:
    assert tooling_kind(ContourCut()) is ToolingKind.CONTOUR
    assert element_count(pentagon()) == 1
