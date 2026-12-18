# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes en pourcentage ou en fraction (spécification « Cotes relatives et contraintes » § 2,
lot C-a de l'issue #317) : lecture du texte, expression FreeCAD construite et relue, plan des
valeurs par cote (début, fin, milieu, bord de la forme, taille) et refus."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    MachiningError,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
)
from freecad.menuiserie.core.machining._shape_box import shape_box
from freecad.menuiserie.core.machining.relative import (
    Relative,
    RelativeHooks,
    RelativeRead,
    blank_dimension,
    is_relative_syntax,
    read_relative,
    read_relative_expression,
    relative_caption,
    relative_expression,
    relative_label,
    relative_plan,
)

SIZE = PartSize(600.0, 400.0, 18.0)


def lumiere(**values: Any) -> dict[str, Any]:
    """Lumière rectangulaire 100 x 50 posée par son centre à (220, 250) depuis le début."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def refused(text: str) -> MachiningError:
    with pytest.raises(MachiningError) as raised:
        read_relative(text)
    return raised.value


# --- lecture du texte -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "ratio", "form"),
    [
        ("50 %", 0.5, "50 %"),
        ("50%", 0.5, "50 %"),
        ("33,3%", 0.333, "33,3 %"),
        ("33.3 %", 0.333, "33,3 %"),
        ("  25  %  ", 0.25, "25 %"),
        ("0 %", 0.0, "0 %"),
        ("100 %", 1.0, "100 %"),
        ("1/3", 1 / 3, "1/3"),
        ("2 / 3", 2 / 3, "2/3"),
        (" 1 /2 ", 0.5, "1/2"),
        ("0/3", 0.0, "0/3"),
        ("3/3", 1.0, "3/3"),
        ("1/100", 0.01, "1/100"),
    ],
)
def test_lecture_d_une_part(text: str, ratio: float, form: str) -> None:
    relative = read_relative(text)
    assert relative is not None
    assert relative.ratio == pytest.approx(ratio)
    assert relative.text == form


@pytest.mark.parametrize("text", ["50", "abc", "", "  ", "12 cm", "1/3 mm", "1/3/4", "1,5/3", "%"])
def test_ce_qui_n_est_pas_une_part_est_rendu_a_la_lecture_des_longueurs(text: str) -> None:
    assert read_relative(text) is None
    assert not is_relative_syntax(text)


@pytest.mark.parametrize(
    "text", ["1/0", "1/101", "1/-3", "-1/3", "4/3", "150 %", "-5 %", "100,1 %"]
)
def test_une_part_refusee_dit_pourquoi(text: str) -> None:
    assert is_relative_syntax(text)
    error = refused(text)
    assert "pourcentage" in error.template or "dénominateur" in error.template


def test_le_denominateur_va_de_1_a_100() -> None:
    assert read_relative("1/100") is not None
    assert refused("1/101").params == {"maximum": "100"}
    assert refused("1/0").params == {"maximum": "100"}


# --- expression -----------------------------------------------------------------------------


def test_expression_d_une_fraction_et_d_un_pourcentage() -> None:
    third = read_relative("1/3")
    half = read_relative("50 %")
    assert third is not None and half is not None
    assert relative_expression("Part003", "Length", third) == "Part003.Length * 1 / 3"
    assert relative_expression("Part003", "Width", half) == "Part003.Width * 0.5"


def test_expression_avec_une_constante() -> None:
    third = read_relative("1/3")
    assert third is not None
    assert relative_expression("P", "Length", third, 80.0) == "P.Length * 1 / 3 + 80 mm"
    assert relative_expression("P", "Length", third, -12.5) == "P.Length * 1 / 3 - 12.5 mm"
    assert relative_expression("P", "Length", third, 0.0) == "P.Length * 1 / 3"


@pytest.mark.parametrize("text", ["1/3", "2/3", "0/5", "5/5", "50 %", "33,3 %", "100 %", "0 %"])
@pytest.mark.parametrize("constant", [0.0, 80.0, -7.25])
def test_l_expression_se_relit_comme_elle_a_ete_ecrite(text: str, constant: float) -> None:
    relative = read_relative(text)
    assert relative is not None
    written = relative_expression("Part003", "Thickness", relative, constant)
    read = read_relative_expression(written, "Part003")
    assert read is not None
    assert read.relative.text == relative.text and read.dimension == "Thickness"
    assert read.constant == pytest.approx(constant)


@pytest.mark.parametrize(
    "text",
    [
        "Part003.Length / 4",
        "Part003.Length * 3 / 2",
        "Part003.Length * 2",
        "Part003.Length * 1 / 0",
        "Part003.Length * 1 / 101",
        "Part003.Height * 1 / 3",
        "Autre.Length * 1 / 3",  # une autre pièce : ce n'est pas la brute de l'usinage
        "Part003.Length * 1 / 3 + Part003.Width",
        "<<Étagère>>.Length * 1 / 3",
        "Part003.Length * 1 / 3 + 80",
        "",
    ],
)
def test_une_autre_expression_n_est_pas_lue_comme_une_part(text: str) -> None:
    assert read_relative_expression(text, "Part003") is None


def test_legende_de_la_cote_relative() -> None:
    read = RelativeRead(Relative(1 / 3, 1, 3), "Length", 80.0)
    template, params = relative_caption(read)
    assert template.format_map({**params, "of": "de la longueur"}) == "= 1/3 de la longueur + 80 mm"
    plain = RelativeRead(Relative(0.5), "Width")
    template, params = relative_caption(plain)
    assert template.format_map({**params, "of": "de la largeur"}) == "= 50 % de la largeur"


def test_etiquette_relative_seulement_si_elle_mesure_ce_qu_elle_dit() -> None:
    read = RelativeRead(Relative(1 / 3, 1, 3), "Length", 50.0)
    assert relative_label(read, 50.0) == "1/3"
    assert relative_label(read, 50.0005) == "1/3"
    assert relative_label(read, 0.0) == ""  # la forme a changé de taille depuis la saisie
    assert relative_label(None, 0.0) == ""


def test_la_cote_de_la_brute_vient_du_repere_de_la_face() -> None:
    assert [blank_dimension("Z+", axis) for axis in (0, 1)] == ["Length", "Width"]
    assert [blank_dimension("Y-", axis) for axis in (0, 1)] == ["Length", "Thickness"]
    assert [blank_dimension("X+", axis) for axis in (0, 1)] == ["Width", "Thickness"]


# --- plan des valeurs -----------------------------------------------------------------------


def third() -> Relative:
    relative = read_relative("1/3")
    assert relative is not None
    return relative


def test_du_debut_le_decalage_est_la_part_de_la_longueur() -> None:
    plan = relative_plan(lumiere(), SIZE, "UOffset", third())
    assert plan.values["UOffset"] == 200.0 and plan.values["UReference"] == "start"
    assert (plan.prop, plan.dimension, plan.constant) == ("UOffset", "Length", 0.0)
    assert plan.values["VOffset"] == 250.0  # l'autre axe ne bouge pas


def test_de_la_fin_le_decalage_est_la_part_de_la_longueur() -> None:
    plan = relative_plan(lumiere(UReference="end", UOffset=10.0), SIZE, "UOffset", third())
    assert plan.values["UOffset"] == 200.0 and plan.values["UReference"] == "end"


def test_depuis_le_milieu_la_reference_passe_au_debut() -> None:
    plan = relative_plan(lumiere(UReference="center", UOffset=0.0), SIZE, "UOffset", third())
    assert plan.values["UReference"] == "start" and plan.values["UOffset"] == 200.0


def test_sur_v_la_part_est_celle_de_la_largeur() -> None:
    half = read_relative("50 %")
    assert half is not None
    plan = relative_plan(lumiere(), SIZE, "VOffset", half)
    assert plan.values["VOffset"] == 200.0 and plan.dimension == "Width"


def test_sur_un_chant_les_axes_suivent_la_face() -> None:
    half = read_relative("50 %")
    assert half is not None
    plan = relative_plan(lumiere(Face="Y+"), SIZE, "VOffset", half)
    assert plan.dimension == "Thickness" and plan.values["VOffset"] == 9.0


@pytest.mark.parametrize(("text", "expected"), [("0 %", 0.0), ("100 %", 600.0)])
def test_les_extremes_sont_permis(text: str, expected: float) -> None:
    relative = read_relative(text)
    assert relative is not None
    assert relative_plan(lumiere(), SIZE, "UOffset", relative).values["UOffset"] == expected


def test_depuis_le_bord_de_la_forme_le_bord_devient_le_point_pose() -> None:
    """Retour de jv du 2026-12-18 : le bord à 1/3 est le point posé, sans constante."""
    plan = relative_plan(lumiere(), SIZE, "UOffset", third(), at_end=False, from_center=False)
    assert plan.values["UOffset"] == 200.0 and plan.constant == 0.0
    assert plan.values["UReference"] == "start" and plan.values["ShapeAnchor"] == "u-"
    plan = relative_plan(lumiere(), SIZE, "VOffset", third(), at_end=True, from_center=False)
    assert plan.values["VOffset"] == pytest.approx(400 / 3, abs=1e-5) and plan.constant == 0.0
    assert plan.values["VReference"] == "end" and plan.values["ShapeAnchor"] == "v+"


def test_les_deux_axes_depuis_le_bord_donnent_un_coin() -> None:
    first = relative_plan(lumiere(), SIZE, "UOffset", third(), at_end=True, from_center=False)
    plan = relative_plan(first.values, SIZE, "VOffset", third(), at_end=False, from_center=False)
    assert plan.values["ShapeAnchor"] == "u+v-"


def test_depuis_le_bord_d_une_forme_tournee_la_constante_reste() -> None:
    """Le bord de la boîte d'une forme tournée n'est pas un de ses points : pas d'ancrage."""
    values = lumiere(ShapeRotation=90.0)
    plan = relative_plan(values, SIZE, "UOffset", third(), at_end=False, from_center=False)
    assert plan.values["ShapeAnchor"] == "center" and plan.constant == 25.0
    assert plan.values["UOffset"] == 225.0


def test_depuis_le_bord_d_un_percage_la_constante_reste() -> None:
    drill = default_values(Mode.DRILL)
    box = shape_box(drill, SIZE)
    assert box is not None and box.low[0] < 0.0
    plan = relative_plan(drill, SIZE, "UOffset", third(), at_end=False, from_center=False)
    assert (
        plan.constant == pytest.approx(-box.low[0])
        and plan.values["ShapeAnchor"] == drill["ShapeAnchor"]
    )


def test_depuis_le_centre_de_la_forme_rien_n_est_ajoute() -> None:
    plan = relative_plan(lumiere(), SIZE, "UOffset", third(), at_end=True, from_center=True)
    assert plan.values["UOffset"] == 200.0 and plan.constant == 0.0
    assert plan.values["UReference"] == "end"


def test_taille_de_la_forme_en_part_de_la_face() -> None:
    plan = relative_plan(lumiere(), SIZE, "ShapeLength", third())
    assert plan.values["ShapeLength"] == 200.0 and plan.values["UOffset"] == 220.0
    assert plan.dimension == "Length"
    half = read_relative("50 %")
    assert half is not None
    plan = relative_plan(lumiere(), SIZE, "ShapeWidth", half)
    assert plan.values["ShapeWidth"] == 200.0 and plan.dimension == "Width"


@pytest.mark.parametrize(
    "prop", ["Diameter", "ShapeDiameter", "ShapeRotation", "Depth", "CornerRadius", "Unknown"]
)
def test_refus_des_cotes_qui_ne_se_donnent_pas_en_part(prop: str) -> None:
    with pytest.raises(MachiningError) as raised:
        relative_plan(lumiere(), SIZE, prop, third())
    assert "pourcentage" in raised.value.template


def test_refus_du_diametre_d_un_rond_et_d_une_forme_tournee() -> None:
    with pytest.raises(MachiningError):
        relative_plan(lumiere(ShapeKind="round"), SIZE, "ShapeLength", third())
    with pytest.raises(MachiningError):
        relative_plan(lumiere(ShapeRotation=30.0), SIZE, "ShapeLength", third())
    with pytest.raises(MachiningError):
        relative_plan(default_values(Mode.DRILL), SIZE, "ShapeLength", third())


def test_refus_d_une_serie_repartie_entre_ses_marges() -> None:
    spread = lumiere(SeriesKind="line", SeriesDirection="u", CountU=3, StepU=0.0)
    with pytest.raises(MachiningError):
        relative_plan(spread, SIZE, "UOffset", third())


# --- contrôleur de la forme -----------------------------------------------------------------


class Document:
    """Liens du contrôleur avec un faux document : expressions posées par propriété."""

    def __init__(self) -> None:
        self.expressions: dict[str, Any] = {}
        self.refused: dict[str, str] = {}

    def hooks(self) -> RelativeHooks:
        def read(prop: str) -> RelativeRead | None:
            plan = self.expressions.get(prop)
            return (
                None if plan is None else RelativeRead(plan.relative, plan.dimension, plan.constant)
            )

        def write(prop: str, plan: Any) -> None:
            if plan is None:
                self.expressions.pop(prop, None)
            else:
                self.expressions[prop] = plan

        return RelativeHooks(read, lambda prop: self.refused.get(prop, ""), write)


def editeur(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, Document]:
    document = Document()
    edit = ShapeEditor(values or lumiere(), SIZE, lambda _values: None)
    edit.relative = document.hooks()
    return edit, document


def test_la_part_tapee_sur_une_etiquette_pose_l_expression() -> None:
    edit, document = editeur()
    assert edit.type_text(DimKey.LEFT, "1/3")
    assert edit.values["UOffset"] == 200.0 and edit.values["UReference"] == "start"
    assert document.expressions["UOffset"].relative.text == "1/3"
    assert edit.relative_text(DimKey.LEFT) == "1/3"  # l'étiquette dit « 1/3 »
    assert edit.relative_text(DimKey.RIGHT) == ""  # l'autre côté mesure autre chose : des mm


def test_depuis_le_bord_l_etiquette_dit_la_part_tant_que_la_forme_garde_sa_taille() -> None:
    edit, document = editeur()
    edit.set_from_center(False)
    assert edit.type_text(DimKey.LEFT, "1/3")
    assert document.expressions["UOffset"].constant == 0.0 and edit.values["UOffset"] == 200.0
    assert edit.values["ShapeAnchor"] == "u-"
    assert edit.relative_text(DimKey.LEFT) == "1/3"
    edit.set_from_center(True)  # depuis le centre l'étiquette mesure autre chose
    assert edit.relative_text(DimKey.LEFT) == ""
    edit.set_from_center(False)
    assert edit.type_text(DimKey.SIZE_U, "50 %")  # la forme grandit : le bord garde sa part
    assert edit.relative_text(DimKey.LEFT) == "1/3" and edit.values["UOffset"] == 200.0
    assert edit.relative_text(DimKey.SIZE_U) == "50 %"


def test_l_etiquette_de_la_vue_porte_le_texte_relatif() -> None:
    edit, _document = editeur()
    edit.type_text(DimKey.SIZE_V, "25 %")
    layout = edit.layout()
    assert layout is not None
    assert dict(layout.dims)[DimKey.SIZE_V].text == "25 %"
    assert dict(layout.dims)[DimKey.SIZE_U].text == "100"


def test_un_nombre_tape_retire_l_expression() -> None:
    edit, document = editeur()
    edit.type_text(DimKey.LEFT, "1/3")
    assert "UOffset" in document.expressions
    edit.type_value(DimKey.LEFT, 120.0)
    assert "UOffset" not in document.expressions and edit.values["UOffset"] == 120.0


def test_une_saisie_en_mm_n_est_pas_prise_pour_une_part() -> None:
    edit, document = editeur()
    assert not edit.type_text(DimKey.LEFT, "120")
    assert not edit.type_text(DimKey.LEFT, "abc")
    assert document.expressions == {}


@pytest.mark.parametrize("text", ["1/0", "1/101", "150 %", "-1/3"])
def test_une_part_refusee_laisse_la_forme_et_dit_pourquoi(text: str) -> None:
    edit, document = editeur()
    before = dict(edit.values)
    assert edit.type_text(DimKey.LEFT, text)  # lue comme une part, donc consommée
    assert edit.values == before and document.expressions == {} and edit.message


def test_refus_du_diametre_de_l_angle_et_d_une_cote_qui_suit_une_autre_piece() -> None:
    edit, document = editeur(default_values(Mode.DRILL))
    assert edit.type_text(DimKey.SIZE_U, "1/3") and "pourcentage" in edit.message
    edit, document = editeur()
    edit.type_text(DimKey.ANGLE, "1/3")
    assert "pourcentage" in edit.message
    document.refused["UOffset"] = "Cette cote suit une autre pièce."
    before = dict(edit.values)
    edit.type_text(DimKey.LEFT, "1/3")
    assert edit.message == "Cette cote suit une autre pièce." and edit.values == before
    assert document.expressions == {}
