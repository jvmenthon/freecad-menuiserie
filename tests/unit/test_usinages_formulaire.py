# SPDX-License-Identifier: LGPL-2.1-or-later
"""Logique pure du panneau « Percer » et « Découper » (lot U-d) : champs montrés, valeurs de départ,
changements de famille, forme et série, lecture des points, bornes (spécification § 7, § 10)."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.machining import (
    FACE_ORDER,
    FAMILY_CHOICES,
    GROOVE_DEPTH_MM,
    SHAPE_CHOICES,
    Anchor,
    Cutout,
    CutoutFamily,
    Drilling,
    FieldKind,
    HoleFamily,
    MachiningError,
    Mode,
    ShapeKind,
    axis_names,
    check_values,
    corner_flags,
    corners_from_flags,
    default_values,
    description_of,
    dimension_fields,
    format_points,
    mode_of,
    parse_points,
    series_axis,
    series_fields,
    system32_values,
    uses_depth,
    uses_position,
    with_family,
    with_shape,
)
from tests.unit.aides_usinages import PLATE


def props(fields: tuple[object, ...]) -> list[str]:
    return [field.prop for field in fields]  # type: ignore[attr-defined]


def test_valeurs_de_depart_des_deux_commandes() -> None:
    trou = default_values(Mode.DRILL)
    lumiere = default_values(Mode.CUT)
    assert isinstance(description_of(trou), Drilling)
    assert isinstance(description_of(lumiere), Cutout)
    assert (trou["Family"], trou["Diameter"], trou["Depth"]) == ("hole", 8.0, 0.0)
    assert (lumiere["Family"], lumiere["ShapeKind"]) == ("opening", "rectangle")
    assert (trou["Face"], trou["UReference"], trou["VReference"]) == ("Z+", "center", "center")
    assert mode_of(trou) is Mode.DRILL
    assert mode_of(lumiere) is Mode.CUT


def test_une_lumiere_neuve_est_centree_sur_u_et_v() -> None:
    lumiere = default_values(Mode.CUT)
    assert (lumiere["UReference"], lumiere["UOffset"]) == ("center", 0.0)
    assert (lumiere["VReference"], lumiere["VOffset"]) == ("center", 0.0)
    for forme in ("rectangle", "triangle", "points"):
        valeurs = with_shape(lumiere, forme)
        assert (valeurs["UReference"], valeurs["VReference"]) == ("center", "center")


def test_les_valeurs_de_depart_ne_partagent_rien() -> None:
    first, second = default_values(Mode.CUT), default_values(Mode.CUT)
    first["ShapePoints"].append((1.0, 2.0, 0.0))
    assert second["ShapePoints"] == []


def test_chaque_famille_de_chaque_mode_a_ses_champs() -> None:
    for mode, choices in FAMILY_CHOICES.items():
        for family, _label in choices:
            values = with_family(default_values(mode), family)
            fields = dimension_fields(values)
            # la découpe par esquisse n'a pas de cotes ici : ce sont celles de l'esquisse
            assert fields or family == "sketch", family
            assert len({field.prop for field in fields}) == len(fields), family
            description_of(values)  # chaque famille de départ est une description valide
            check_values(values, PLATE)


def test_champs_d_un_trou_lame_et_fraise() -> None:
    values = default_values(Mode.DRILL)
    assert props(dimension_fields(values)) == ["Diameter", "Pointed"]
    lame = with_family(values, HoleFamily.COUNTERBORE.value)
    assert props(dimension_fields(lame)) == [
        "Diameter",
        "Pointed",
        "CounterboreDiameter",
        "CounterboreDepth",
    ]
    fraise = with_family(values, HoleFamily.COUNTERSINK.value)
    assert props(dimension_fields(fraise))[-2:] == ["CountersinkDiameter", "CountersinkAngle"]


@pytest.mark.parametrize(
    ("forme", "attendus"),
    [
        ("rectangle", ["ShapeLength", "ShapeWidth", "ShapeCornerRadius"]),
        ("round", ["ShapeDiameter"]),
        ("oblong", ["ShapeLength", "ShapeWidth"]),
        ("triangle", ["ShapeLength", "ShapeWidth", "ShapeApexOffset", "ShapeRightAngle"]),
        ("polygon", ["ShapeSides", "ShapeDiameter", "ShapeAcrossFlats"]),
        ("arc", ["ShapeArcMode", "ShapeChord", "ShapeSagitta"]),
        ("sector", ["ShapeRadius", "ShapeAngle"]),
        ("points", ["ShapePoints"]),
    ],
)
def test_champs_de_chaque_forme(forme: str, attendus: list[str]) -> None:
    values = with_shape(default_values(Mode.CUT), forme)
    assert props(dimension_fields(values)) == [*attendus, "ShapeRotation"]
    check_values(values, PLATE)


def test_les_vignettes_couvrent_toutes_les_formes() -> None:
    assert {kind for kind, _label in SHAPE_CHOICES} == {kind.value for kind in ShapeKind}


def test_arc_en_rayon_et_angle() -> None:
    values = {**with_shape(default_values(Mode.CUT), "arc"), "ShapeArcMode": "radius"}
    assert props(dimension_fields(values))[:3] == ["ShapeArcMode", "ShapeRadius", "ShapeAngle"]


def test_coin_arrondi_ou_pan_coupe() -> None:
    values = with_family(default_values(Mode.CUT), CutoutFamily.CORNER.value)
    assert props(dimension_fields(values)) == ["CornerKind", "CornerRadius", "Corners"]
    pan = {**values, "CornerKind": "chamfer"}
    assert props(dimension_fields(pan)) == [
        "CornerKind",
        "CornerDistanceU",
        "CornerDistanceV",
        "Corners",
    ]
    assert not uses_depth(values)
    assert uses_position(values) == (False, False)


def test_la_profondeur_de_la_rainure_suit_la_famille() -> None:
    lumiere = default_values(Mode.CUT)
    rainure = with_family(lumiere, CutoutFamily.GROOVE.value)
    assert rainure["Depth"] == GROOVE_DEPTH_MM
    assert with_family(rainure, CutoutFamily.NOTCH.value)["Depth"] == 0.0
    assert with_family(lumiere, CutoutFamily.NOTCH.value)["Depth"] == 0.0


def test_position_utile_selon_la_famille() -> None:
    values = default_values(Mode.CUT)
    assert uses_position(values) == (True, True)
    encoche = with_family(values, CutoutFamily.NOTCH.value)
    assert uses_position(encoche) == (False, False)  # coin : pas de position
    assert uses_position({**encoche, "NotchSide": "u-"}) == (False, True)
    assert uses_position({**encoche, "NotchSide": "v+"}) == (True, False)
    rainure = with_family(values, CutoutFamily.GROOVE.value)
    assert uses_position(rainure) == (False, True)  # le long de u : se place en v
    assert uses_position({**rainure, "GrooveAlong": "v"}) == (True, False)


def test_serie_selon_la_famille() -> None:
    values = default_values(Mode.DRILL)
    assert props(series_fields(values)) == ["SeriesKind"]
    ligne = {**values, "SeriesKind": "line"}
    assert props(series_fields(ligne)) == [
        "SeriesKind",
        "SeriesDirection",
        "CountU",
        "StepU",
        "MarginStartU",
        "MarginEndU",
    ]
    en_v = {**ligne, "SeriesDirection": "v"}
    assert props(series_fields(en_v))[-4:] == ["CountV", "StepV", "MarginStartV", "MarginEndV"]
    grille = {**values, "SeriesKind": "grid"}
    assert props(series_fields(grille))[1:5] == ["CountU", "StepU", "MarginStartU", "MarginEndU"]
    assert len(series_fields(grille)) == 9
    assert series_fields(with_family(default_values(Mode.CUT), "corner")) == ()


def test_une_rainure_ne_se_repete_qu_en_ligne_sur_son_axe_libre() -> None:
    rainure = {**with_family(default_values(Mode.CUT), "groove"), "SeriesKind": "grid"}
    fields = series_fields(rainure)
    assert fields[0].prop == "SeriesKind"
    assert [value for value, _ in fields[0].choices] == ["single", "line"]
    assert series_axis(rainure) == "v"
    norm = description_of(rainure)  # la grille est ramenée à une ligne
    assert isinstance(norm, Cutout)
    assert norm.series.kind.value == "line"
    assert norm.series.direction.value == "v"


def test_un_coin_n_a_pas_de_serie() -> None:
    coin = {**with_family(default_values(Mode.CUT), "corner"), "SeriesKind": "line"}
    description = description_of(coin)
    assert isinstance(description, Cutout) and description.series.kind.value == "single"


def test_legende_des_axes_d_une_grille() -> None:
    caption = series_fields({**default_values(Mode.DRILL), "SeriesKind": "grid"})[1].caption
    assert caption == " ({u})"  # « (longueur) » sur le parement, nommé par le panneau
    line = series_fields({**default_values(Mode.DRILL), "SeriesKind": "line"})[2]
    assert line.caption == ""


@pytest.mark.parametrize(
    ("face", "names"),
    [
        ("Z+", ("Longueur", "largeur")),
        ("Y-", ("Longueur", "épaisseur")),
        ("X+", ("Largeur", "épaisseur")),
    ],
)
def test_axes_nommes_d_apres_la_face(face: str, names: tuple[str, str]) -> None:
    words = axis_names(face)
    assert (words["U"], words["v"]) == names


def test_systeme_32() -> None:
    values = system32_values(default_values(Mode.DRILL))
    description = description_of(values)
    assert isinstance(description, Drilling)
    assert (description.params.diameter, description.params.depth) == (5.0, 12.0)
    assert (description.series.kind.value, description.series.u.step) == ("line", 32.0)
    assert description.series.u.count == 5
    assert (description.u.reference, description.u.offset) == (Anchor.START, 37.0)
    check_values(values, PLATE)


def test_systeme_32_garde_la_face() -> None:
    values = {**default_values(Mode.DRILL), "Face": "Y+"}
    assert system32_values(values)["Face"] == "Y+"


def test_les_six_faces_sont_proposees() -> None:
    assert {face.value for face in FACE_ORDER} == {"X+", "X-", "Y+", "Y-", "Z+", "Z-"}
    assert FACE_ORDER[0].value == "Z+"  # le parement d'abord


def test_lecture_des_points() -> None:
    assert parse_points("0 ; 0\n100 ; 0\n\n50 ; 60 ; 5") == [
        (0.0, 0.0, 0.0),
        (100.0, 0.0, 0.0),
        (50.0, 60.0, 5.0),
    ]
    assert parse_points("1,5 ; 2,5") == [(1.5, 2.5, 0.0)]
    assert parse_points("") == []


@pytest.mark.parametrize("texte", ["12", "a ; b", "1 ; 2 ; 3 ; 4", "1 ; 2\n3"])
def test_points_illisibles_refuses(texte: str) -> None:
    with pytest.raises(MachiningError):
        parse_points(texte)


def test_ecriture_des_points() -> None:
    assert format_points([(0.0, 0.0, 0.0), (100.0, 25.5, 4.0)]) == "0 ; 0\n100 ; 25.5 ; 4"
    assert parse_points(format_points([(10.0, 20.0, 0.0), (5.0, 6.0, 2.0)])) == [
        (10.0, 20.0, 0.0),
        (5.0, 6.0, 2.0),
    ]


def test_forme_points_recoit_un_triangle() -> None:
    values = with_shape(default_values(Mode.CUT), "points")
    assert len(values["ShapePoints"]) == 3
    gardee = with_shape({**values, "ShapePoints": [(0.0, 0.0, 0.0)] * 4}, "points")
    assert len(gardee["ShapePoints"]) == 4  # des points déjà saisis ne sont pas remplacés


def test_coins_coches() -> None:
    values = default_values(Mode.CUT)
    assert all(corner_flags(values).values())
    flags = {"u-v-": True, "u+v+": True}
    assert corners_from_flags(flags) == ["u-v-", "u+v+"]
    assert corner_flags({"Corners": ["u+v-"]}) == {
        "u-v-": False,
        "u+v-": True,
        "u-v+": False,
        "u+v+": False,
    }


def test_champs_de_cote_ont_des_bornes_qui_ont_un_sens() -> None:
    values = with_shape(default_values(Mode.CUT), "rectangle")
    longueur = dimension_fields(values)[0]
    assert (longueur.kind, longueur.minimum, longueur.referable) == (FieldKind.LENGTH, 1.0, True)
    rayon = dimension_fields(values)[2]
    assert rayon.minimum == 0.0 and not rayon.referable
    diametre = dimension_fields(default_values(Mode.DRILL))[0]
    assert (diametre.minimum, diametre.maximum) == (1.0, 200.0)


@pytest.mark.parametrize(
    ("diametre", "refuse"),
    [(0.0, True), (0.9, True), (1.0, False), (200.0, False), (200.1, True)],
)
def test_bornes_du_diametre(diametre: float, refuse: bool) -> None:
    values = {**default_values(Mode.DRILL), "Diameter": diametre}
    if refuse:
        with pytest.raises(MachiningError):
            check_values(values, PLATE)
    else:
        check_values(values, PLATE)


def test_profondeur_trop_grande_refusee() -> None:
    values = {**default_values(Mode.DRILL), "Depth": PLATE.thickness}
    check_values(values, PLATE)
    with pytest.raises(MachiningError):
        check_values({**values, "Depth": PLATE.thickness + 0.5}, PLATE)


def test_usinage_hors_de_la_piece_refuse() -> None:
    values = {**default_values(Mode.DRILL), "UReference": "start", "UOffset": 5000.0}
    with pytest.raises(MachiningError):
        check_values(values, PLATE)


def test_decalage_au_dela_du_maximum_refuse() -> None:
    values = {**default_values(Mode.DRILL), "UOffset": 10_000.1}
    with pytest.raises(MachiningError):
        description_of(values)
