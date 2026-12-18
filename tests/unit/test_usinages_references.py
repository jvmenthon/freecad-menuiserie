# SPDX-License-Identifier: LGPL-2.1-or-later
"""Références d'un usinage à une autre pièce ou à un ensemble, calcul pur (lot U-b2, spécification
§ 5 bis) : intervalle de la référence dans le repère de la face usinée, cote ancrée mesurée sur
cet intervalle, taille + jeu, face lue sur une normale, dernière valeur gardée en texte."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Box, RigidTransform, Vec3
from freecad.menuiserie.core.machining import (
    PROPERTY_DEFAULTS,
    SIZE_SLOTS,
    Anchor,
    Anchored,
    Cutout,
    Face,
    MachiningError,
    PlacedBox,
    Slot,
    Span,
    Spans,
    anchored_on,
    default_values,
    description_from_values,
    description_solids,
    dimension_fields,
    face_of_normal,
    format_spans,
    offset_text,
    parse_spans,
    referenced_values,
    spans_on_face,
)
from freecad.menuiserie.core.machining import Mode as FormMode
from tests.unit.aides_usinages import PLATE, extrusions

IDENTITY = RigidTransform.identity()
QUARTER_TURN = RigidTransform(((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), Vec3(0, 0, 0))


def moved(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> RigidTransform:
    return RigidTransform(IDENTITY.rotation, Vec3(x, y, z))


def post(x: float, y: float, z: float = 0.0) -> PlacedBox:
    """Montant de 45 x 45 x 700 posé en (x, y, z)."""
    return PlacedBox(Box(Vec3(0, 0, 0), Vec3(45, 45, 700)), moved(x, y, z))


def test_intervalle_d_une_piece_dans_le_repere_de_la_face() -> None:
    spans = spans_on_face(post(100, 200), None, IDENTITY, Face.Z_POS)
    assert spans == Spans(Span(100, 145), Span(200, 245))


def test_la_piece_usinee_deplacee_ne_change_pas_l_intervalle_relatif() -> None:
    spans = spans_on_face(post(1100, 200), None, moved(1000, 0, 0), Face.Z_POS)
    assert spans == Spans(Span(100, 145), Span(200, 245))


def test_piece_usinee_tournee_d_un_quart_de_tour() -> None:
    # La planche tournée de 90° : son axe X local pointe vers +Y du monde.
    spans = spans_on_face(post(-200, 100), None, QUARTER_TURN, Face.Z_POS)
    assert spans.u.lo == pytest.approx(100)
    assert spans.u.hi == pytest.approx(145)
    assert spans.v.lo == pytest.approx(155)
    assert spans.v.hi == pytest.approx(200)


def test_face_de_la_reference_projetee() -> None:
    # Face X+ d'un montant : vue de chant sur u, 45 mm sur v.
    spans = spans_on_face(post(100, 200), Face.X_POS, IDENTITY, Face.Z_POS)
    assert spans == Spans(Span(145, 145), Span(200, 245))


def test_taille_d_une_face_de_chant_prend_la_boite_entiere() -> None:
    flat = spans_on_face(post(100, 200), Face.X_POS, IDENTITY, Face.Z_POS, whole_if_flat=True)
    assert flat == Spans(Span(100, 145), Span(200, 245))
    kept = spans_on_face(post(100, 200), Face.Z_POS, IDENTITY, Face.Z_POS, whole_if_flat=True)
    assert kept == Spans(Span(100, 145), Span(200, 245))


def test_ensemble_lu_par_sa_boite_et_son_placement() -> None:
    cabinet = PlacedBox(Box(Vec3(0, 0, 0), Vec3(800, 500, 1800)), moved(50, 0, 0))
    spans = spans_on_face(cabinet, None, IDENTITY, Face.Z_POS)
    assert spans == Spans(Span(50, 850), Span(0, 500))
    on_side = spans_on_face(cabinet, None, IDENTITY, Face.X_POS)  # u = Y, v = Z
    assert on_side == Spans(Span(0, 500), Span(0, 1800))


@pytest.mark.parametrize("reference", list(Anchor))
def test_cote_mesuree_sur_la_reference_donne_la_meme_position(reference: Anchor) -> None:
    span = Span(100.0, 145.0)
    anchored = Anchored(reference, 7.0)
    moved_anchor = anchored_on(anchored, span, 600.0)
    assert moved_anchor.reference is reference
    expected = {
        Anchor.START: 107.0,  # début de la référence + 7
        Anchor.CENTER: 129.5,  # milieu + 7
        Anchor.END: 138.0,  # fin - 7 (vers l'intérieur de la référence)
    }[reference]
    assert moved_anchor.resolve(600.0) == pytest.approx(expected)


def test_le_sens_d_une_serie_ne_change_pas() -> None:
    assert anchored_on(Anchored(Anchor.END, 5.0), Span(0, 10), 600.0).direction == -1
    assert anchored_on(Anchored(Anchor.START, 5.0), Span(0, 10), 600.0).direction == 1


def test_decalage_hors_bornes_refuse() -> None:
    with pytest.raises(MachiningError):
        anchored_on(Anchored(Anchor.START, 0.0), Span(20000.0, 20010.0), 600.0)


def values_of(**changes: object) -> dict[str, object]:
    return {**default_values(FormMode.CUT), **changes}


def test_position_referencee_centre_sur_la_traverse() -> None:
    values = values_of()  # centré sur u et v, décalage 0
    spans = {Slot.U: Spans(Span(100, 145), Span(0, 0))}
    result = referenced_values(values, spans, PLATE)
    cutout = description_from_values(result)
    assert isinstance(cutout, Cutout)
    assert cutout.u.resolve(PLATE.length) == pytest.approx(122.5)
    assert cutout.v.resolve(PLATE.width) == pytest.approx(200.0)  # v non référencé : inchangé


def test_position_sur_la_contre_face_suit_les_axes_de_la_face() -> None:
    values = values_of(Face="Y+")  # u = X, v = Z
    result = referenced_values(values, {Slot.V: Spans(Span(0, 0), Span(4, 10))}, PLATE)
    cutout = description_from_values(result)
    assert isinstance(cutout, Cutout)
    assert cutout.v.resolve(PLATE.thickness) == pytest.approx(7.0)


def test_taille_referencee_plus_jeu() -> None:
    values = values_of(LengthGap=1.0, WidthGap=0.5)
    spans = {
        Slot.LENGTH: Spans(Span(0, 45), Span(0, 0)),
        Slot.WIDTH: Spans(Span(0, 0), Span(10, 55)),
    }
    result = referenced_values(values, spans, PLATE)
    assert (result["ShapeLength"], result["ShapeWidth"]) == (46.0, 45.5)


def test_taille_referencee_trop_petite_est_refusee_par_la_forme() -> None:
    result = referenced_values(values_of(), {Slot.LENGTH: Spans(Span(5, 5), Span(0, 0))}, PLATE)
    assert result["ShapeLength"] == 0.0
    with pytest.raises(MachiningError):
        description_solids(PLATE, description_from_values(result))


def test_sans_reference_les_valeurs_sont_inchangees() -> None:
    values = values_of()
    assert referenced_values(values, {}, PLATE) == values


def test_la_lumiere_suit_la_reference_dans_les_solides() -> None:
    values = values_of(ShapeKind="rectangle", ShapeLength=20.0, ShapeWidth=10.0)
    result = referenced_values(values, {Slot.U: Spans(Span(300, 340), Span(0, 0))}, PLATE)
    (solid,) = extrusions(description_solids(PLATE, description_from_values(result)))
    xs = [point[0] for element in solid.section.elements for point in (element.start, element.end)]
    assert solid.origin.x + (min(xs) + max(xs)) / 2 == pytest.approx(320.0)


def test_emplacements() -> None:
    assert [slot.link_property for slot in Slot] == [
        "PositionLinkU",
        "PositionLinkV",
        "LengthLink",
        "WidthLink",
    ]
    assert [slot.axis for slot in Slot] == [0, 1, 0, 1]
    assert SIZE_SLOTS == {"ShapeLength": Slot.LENGTH, "ShapeWidth": Slot.WIDTH}
    assert PROPERTY_DEFAULTS["LengthGap"] == PROPERTY_DEFAULTS["WidthGap"] == 0.0


def test_seules_la_longueur_et_la_largeur_de_forme_ont_un_bouton_de_taille() -> None:
    referable = {
        field.prop
        for kind in ("rectangle", "oblong", "triangle", "round")
        for field in dimension_fields({**default_values(FormMode.CUT), "ShapeKind": kind})
        if field.referable
    }
    assert referable == {"ShapeLength", "ShapeWidth"}


@pytest.mark.parametrize(
    ("normal", "face"),
    [
        ((0, 0, 1), Face.Z_POS),
        ((0, 0, -1), Face.Z_NEG),
        ((1, 0, 0), Face.X_POS),
        ((0, -3, 0), Face.Y_NEG),
        ((0.05, 0.01, 0.9), Face.Z_POS),
    ],
)
def test_face_lue_sur_une_normale(normal: tuple[float, float, float], face: Face) -> None:
    assert face_of_normal(Vec3(*normal)) is face


@pytest.mark.parametrize("normal", [(0, 0, 0), (1, 1, 0), (math.nan, 0, 1)])
def test_face_oblique_ou_nulle(normal: tuple[float, float, float]) -> None:
    assert face_of_normal(Vec3(*normal)) is None


def test_derniere_valeur_gardee_en_texte() -> None:
    spans = {Slot.U: Spans(Span(1, 2), Span(3, 4)), Slot.WIDTH: Spans(Span(0, 9), Span(5, 6))}
    assert parse_spans(format_spans(spans)) == spans
    assert parse_spans(format_spans({})) == {}


@pytest.mark.parametrize(
    "text",
    [
        "",
        "pas du json",
        "[]",
        '{"U": 3}',
        '{"U": [1, 2, 3]}',
        '{"U": [1, 2, 3, "x"]}',
        '{"U": [2, 1, 3, 4]}',
        '{"Inconnu": [1, 2, 3, 4]}',
        '{"U": [1, 2, 3, NaN]}',
    ],
)
def test_texte_illisible_ignore_sans_erreur(text: str) -> None:
    assert parse_spans(text) == {}


def test_une_entree_valide_survit_a_une_entree_abimee() -> None:
    text = '{"U": [1, 2, 3, 4], "V": "?"}'
    assert parse_spans(text) == {Slot.U: Spans(Span(1, 2), Span(3, 4))}


def test_legende_du_decalage() -> None:
    assert offset_text(0.0) == ""
    assert offset_text(5.0) == " + 5 mm"
    assert offset_text(-2.5) == f" {chr(0x2212)} 2.5 mm"
