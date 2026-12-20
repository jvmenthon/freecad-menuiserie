# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse, calcul pur (lot U-f, spécification § 4.2 et § 4.3) : description,
étendue de l'extrusion depuis la face, face déduite du plan de l'esquisse, cotes nommées, valeurs
persistées, texte du plan de pièce, résumé du débit et champs du panneau."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.machining import (
    FAMILY_CHOICES,
    PROPERTY_CHOICES,
    PROPERTY_DEFAULTS,
    SKETCH_FAMILY,
    DatumKind,
    Face,
    MachiningError,
    Mode,
    SketchCut,
    ToolingKind,
    datum_kind,
    default_values,
    description_from_values,
    description_of,
    description_solids,
    dimension_fields,
    element_count,
    face_of_plane,
    is_drilling_family,
    is_footprint_family,
    is_parallel_to,
    is_sketch_family,
    machining_text,
    series_fields,
    shape_family,
    sketch_span,
    tooling_kind,
    uses_depth,
    uses_position,
    values_from_description,
    with_family,
)
from tests.unit.aides_usinages import PLATE

OVERRUN = 0.01


def tilted(degrees: float) -> Vec3:
    """Normale de l'axe Z penchée de ``degrees`` autour de X."""
    angle = math.radians(degrees)
    return Vec3(0.0, -math.sin(angle), math.cos(angle))


# --- description --------------------------------------------------------------------------------


def test_une_decoupe_par_esquisse_par_defaut_est_debouchante_sur_le_parement() -> None:
    cut = SketchCut()
    assert (cut.face, cut.depth, cut.sketch) == (Face.Z_POS, 0.0, "")


@pytest.mark.parametrize("depth", [-1.0, math.inf, math.nan])
def test_profondeur_refusee(depth: float) -> None:
    with pytest.raises(MachiningError):
        SketchCut(depth=depth)


# --- étendue de l'extrusion -----------------------------------------------------------------------


def test_debouchante_traverse_la_piece_et_depasse_des_deux_faces() -> None:
    span = sketch_span(PLATE, SketchCut(Face.Z_POS))
    assert span.axis == 2 and span.direction == -1
    assert span.plane == pytest.approx(18.0 + OVERRUN)  # départ hors du parement
    assert span.length == pytest.approx(OVERRUN + 18.0 + OVERRUN)
    assert span.vector == pytest.approx((0.0, 0.0, -(18.0 + 2 * OVERRUN)))


def test_borgne_s_arrete_a_la_profondeur() -> None:
    span = sketch_span(PLATE, SketchCut(Face.Z_POS, depth=5.0))
    assert span.plane == pytest.approx(18.0 + OVERRUN)
    assert span.plane - span.length == pytest.approx(18.0 - 5.0)  # fond à 13 mm de z = 0


def test_profondeur_egale_ou_superieure_a_l_epaisseur_est_debouchante() -> None:
    assert sketch_span(PLATE, SketchCut(depth=18.0)) == sketch_span(PLATE, SketchCut())
    assert sketch_span(PLATE, SketchCut(depth=99.0)) == sketch_span(PLATE, SketchCut())


@pytest.mark.parametrize(
    ("face", "axis", "plane", "direction", "through"),
    [
        (Face.Z_NEG, 2, -OVERRUN, 1, 18.0),
        (Face.X_POS, 0, 600.0 + OVERRUN, -1, 600.0),
        (Face.X_NEG, 0, -OVERRUN, 1, 600.0),
        (Face.Y_POS, 1, 400.0 + OVERRUN, -1, 400.0),
        (Face.Y_NEG, 1, -OVERRUN, 1, 400.0),
    ],
)
def test_etendue_sur_chaque_face(
    face: Face, axis: int, plane: float, direction: int, through: float
) -> None:
    span = sketch_span(PLATE, SketchCut(face))
    assert (span.axis, span.direction) == (axis, direction)
    assert span.plane == pytest.approx(plane)
    assert span.length == pytest.approx(through + 2 * OVERRUN)
    assert span.vector[axis] == pytest.approx(direction * span.length)


# --- face déduite du plan ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("normal", "origin", "face"),
    [
        (Vec3(0, 0, 1), Vec3(10, 10, 18), Face.Z_POS),
        (Vec3(0, 0, -1), Vec3(10, 10, 18), Face.Z_POS),  # le sens de la normale ne compte pas
        (Vec3(0, 0, 1), Vec3(10, 10, 0), Face.Z_NEG),
        (Vec3(1, 0, 0), Vec3(600, 0, 0), Face.X_POS),
        (Vec3(1, 0, 0), Vec3(0, 0, 0), Face.X_NEG),
        (Vec3(0, 1, 0), Vec3(0, 400, 0), Face.Y_POS),
        (Vec3(0, -1, 0), Vec3(0, 0, 0), Face.Y_NEG),
        (Vec3(0, 0, 1), Vec3(10, 10, 9), Face.Z_POS),  # au milieu : parement
    ],
)
def test_face_du_cote_de_l_esquisse(normal: Vec3, origin: Vec3, face: Face) -> None:
    assert face_of_plane(PLATE, normal, origin) is face


def test_plan_presque_parallele_accepte_a_un_degre_pres() -> None:
    assert face_of_plane(PLATE, tilted(0.9), Vec3(0, 0, 18)) is Face.Z_POS
    assert is_parallel_to(tilted(0.9), Face.Z_POS)


@pytest.mark.parametrize("degrees", [1.5, 10.0, 45.0])
def test_plan_en_biais_refuse_avec_un_message_clair(degrees: float) -> None:
    with pytest.raises(MachiningError) as error:
        face_of_plane(PLATE, tilted(degrees), Vec3(0, 0, 18))
    assert "parallèle à aucune face" in error.value.template
    assert not is_parallel_to(tilted(degrees), Face.Z_POS)


def test_normale_nulle_n_est_parallele_a_rien() -> None:
    assert not is_parallel_to(Vec3(0, 0, 0), Face.Z_POS)


# --- cotes nommées -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("Distance", DatumKind.LENGTH),
        ("DistanceX", DatumKind.LENGTH),
        ("DistanceY", DatumKind.LENGTH),
        ("Radius", DatumKind.LENGTH),
        ("Diameter", DatumKind.LENGTH),
        ("Angle", DatumKind.ANGLE),
        ("Coincident", None),
        ("Horizontal", None),
        ("Symmetric", None),
    ],
)
def test_nature_de_la_cote(kind: str, expected: DatumKind | None) -> None:
    assert datum_kind(kind) is expected


# --- valeurs persistées -------------------------------------------------------------------------


def test_famille_ajoutee_a_la_fin_sans_renommer_les_autres() -> None:
    assert SKETCH_FAMILY == "sketch"
    families = PROPERTY_CHOICES["Family"]  # le contour (lot U-g) vient après
    assert families[-2:] == ["sketch", "contour"] and "footprint" in families
    assert is_sketch_family("sketch") and not is_sketch_family("opening")
    assert not is_drilling_family("sketch") and not is_footprint_family("sketch")


def test_aller_retour_des_valeurs() -> None:
    cut = SketchCut(Face.Y_NEG, 7.5)
    values = values_from_description(cut)
    assert {name: values[name] for name in ("Family", "Face", "Depth")} == {
        "Family": "sketch",
        "Face": "Y-",
        "Depth": 7.5,
    }
    assert values["SketchPlacement"] == "drawn"  # la pose d'origine : comme dessinée
    assert description_from_values({**PROPERTY_DEFAULTS, **values}) == cut


def test_une_decoupe_par_esquisse_n_a_pas_de_solide_pur() -> None:
    assert description_solids(PLATE, SketchCut()) == ()


# --- texte du plan et résumé du débit -------------------------------------------------------------


def test_texte_du_plan_nomme_l_esquisse() -> None:
    assert (
        machining_text(SketchCut(Face.Z_POS, 0.0, "Rosace"))
        == "découpe d'après esquisse Rosace (Parement)"
    )
    assert (
        machining_text(SketchCut(Face.Z_NEG, 10.0, "Rosace"))
        == "découpe d'après esquisse Rosace, prof. 10 (Contre-parement)"
    )
    assert machining_text(SketchCut()) == "découpe d'après esquisse (Parement)"


def test_texte_traduit_mot_a_mot() -> None:
    seen: list[str] = []

    def translate(text: str) -> str:
        seen.append(text)
        return text

    machining_text(SketchCut(sketch="A", depth=4.0), translate)
    assert "découpe d'après esquisse {name}" in seen and "prof. {depth}" in seen


def test_resume_du_debit() -> None:
    assert tooling_kind(SketchCut()) is ToolingKind.SKETCH
    assert element_count(SketchCut()) == 1
    assert list(ToolingKind)[-2:] == [ToolingKind.SKETCH, ToolingKind.CONTOUR]  # ordre du débit


# --- champs du panneau ---------------------------------------------------------------------------


def test_la_famille_est_proposee_par_le_mode_decouper_seulement() -> None:
    assert (SKETCH_FAMILY, "Esquisse") in FAMILY_CHOICES[Mode.CUT]
    assert all(family != SKETCH_FAMILY for family, _label in FAMILY_CHOICES[Mode.DRILL])


def test_les_champs_de_la_famille() -> None:
    values = with_family(default_values(Mode.CUT), SKETCH_FAMILY)
    assert values["Family"] == "sketch"
    assert dimension_fields(values) == ()  # les cotes sont celles de l'esquisse
    assert not shape_family(values)
    assert uses_position(values) == (False, False)
    assert uses_depth(values)
    assert series_fields(values) == () and values["SeriesKind"] == "single"
    assert description_of(values) == SketchCut(Face.Z_POS, 0.0)
