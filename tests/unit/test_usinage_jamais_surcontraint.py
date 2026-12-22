# SPDX-License-Identifier: LGPL-2.1-or-later
"""Jamais surcontraint (règle de jv du 2026-12-18, issue #317, ADR 0088) : sur chaque axe, début,
fin et taille de la forme ne sont jamais fixés tous les trois ; la troisième cote est calculée
(grise, sans cadenas) ; début et fin fixés calculent la taille par une expression native ; depuis le
centre, perçage et rond : au plus un des deux côtés."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    ContourEditor,
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
)
from freecad.menuiserie.core.machining._errors import COMPUTED_AXIS, COMPUTED_POSITION
from freecad.menuiserie.core.machining._shape_axes import key_status, key_statuses
from freecad.menuiserie.core.machining._shape_box import shape_box
from freecad.menuiserie.core.machining.axis_rule import (
    AxisRule,
    Slot,
    Status,
    computed_sizes,
    fixed_slots,
    position_side,
)
from freecad.menuiserie.core.machining.constraint import (
    FIXED_PROPERTY,
    Constraint,
    constraint_of,
    fixed_by_typing,
    point_name,
)
from freecad.menuiserie.core.machining.relative import (
    Relative,
    RelativeHooks,
    SizeExpression,
    is_size_expression,
    read_relative,
    size_expression_text,
)
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import pentagon
from tests.unit.test_usinage_cotes_fixees import opening
from tests.unit.test_usinage_objet import FakeObject, board

SIZE = PartSize(600.0, 400.0, 18.0)  # face Z+ : u = 600 (Length), v = 400 (Width)
OPENING = opening(UOffset=0.0, VOffset=0.0)  # rectangle de 100 sur 50 posé par son centre


class Recorder:
    """Valeurs écrites par le contrôleur et expressions posées sur le document."""

    def __init__(self, values: dict[str, Any]) -> None:
        self.written: list[dict[str, Any]] = []
        self.sizes: list[tuple[SizeExpression | None, str]] = []
        self.relatives: list[tuple[str, Any]] = []
        self.editor = ShapeEditor(values, SIZE, self.written.append)
        self.editor.set_from_center(False)  # cotes depuis le bord
        self.editor.relative = RelativeHooks(
            write=lambda prop, plan: self.relatives.append((prop, plan)),
            write_size=lambda expression, prop: self.sizes.append((expression, prop)),
        )

    def last(self) -> dict[str, Any]:
        return self.written[-1]

    def status(self, key: DimKey) -> Status | None:
        return self.editor.key_status(key)


def start(**values: Any) -> Recorder:
    return Recorder({**opening(UReference="start", UOffset=100.0), **values})


def two_sided() -> Recorder:
    """Début 100 puis fin 50 fixés : la longueur devient 450."""
    found = start(**{FIXED_PROPERTY: ["UOffset"], "ShapeAnchor": "u-"})
    assert found.editor.type_value(DimKey.RIGHT, 50.0)
    return found


# --- la règle, pure ---------------------------------------------------------------------------


def test_les_trois_cotes_d_un_axe_libre_sont_libres() -> None:
    rule = AxisRule(frozenset(), True, False)
    assert {rule.status(slot) for slot in Slot} == {Status.FREE}
    assert all(rule.refusal(slot) is None for slot in Slot)


@pytest.mark.parametrize(
    ("fixed", "computed"),
    [
        ({Slot.START, Slot.SIZE}, Slot.END),
        ({Slot.END, Slot.SIZE}, Slot.START),
        ({Slot.START, Slot.END}, Slot.SIZE),
    ],
)
def test_deux_cotes_fixees_la_troisieme_est_calculee(fixed: set[Slot], computed: Slot) -> None:
    rule = AxisRule(frozenset(fixed), True, False)
    assert rule.status(computed) is Status.COMPUTED
    assert rule.refusal(computed) == COMPUTED_AXIS
    assert all(rule.status(slot) is Status.FIXED for slot in fixed)
    assert all(rule.refusal(slot) is None for slot in fixed)  # une cote fixée se resaisit


@pytest.mark.parametrize("side", [Slot.START, Slot.END])
def test_depuis_le_centre_un_seul_cote_est_fixe(side: Slot) -> None:
    rule = AxisRule(frozenset({side}), True, True)
    assert rule.status(side.other) is Status.COMPUTED
    assert rule.refusal(side.other) == COMPUTED_POSITION
    assert rule.status(Slot.SIZE) is Status.FREE  # la taille est indépendante
    assert AxisRule(frozenset({side, Slot.SIZE}), True, True).status(side.other) is Status.COMPUTED


def test_une_forme_sans_taille_n_a_que_deux_cotes() -> None:
    rule = AxisRule(frozenset({Slot.START}), False, True)
    assert rule.status(Slot.SIZE) is None and rule.status(Slot.END) is Status.COMPUTED


def test_cotes_fixees_d_un_axe() -> None:
    names = {"UOffset", "ShapeLength"}
    assert fixed_slots(names, 0, Slot.START, "ShapeLength") == {Slot.START, Slot.SIZE}
    assert fixed_slots(names, 0, Slot.END, "ShapeLength") == {Slot.END, Slot.SIZE}
    assert fixed_slots(names, 1, Slot.START, "ShapeWidth") == frozenset()
    both = {"UOffset", "UOpposite", "ShapeLength"}  # taille calculée : jamais fixée
    assert fixed_slots(both, 0, Slot.START, "ShapeLength") == {Slot.START, Slot.END}
    assert fixed_slots({"UOpposite"}, 0, Slot.START, None) == frozenset()  # sans position : rien


def test_cote_mesuree_par_la_position() -> None:
    assert position_side({"UReference": "end"}, 0) is Slot.END
    assert position_side({"UReference": "start"}, 0) is Slot.START
    assert position_side({"VReference": "center"}, 1) is Slot.START
    assert position_side({}, 0) is Slot.START


def test_etat_du_document_taille_calculee() -> None:
    values = opening()
    held = {"UOffset", "UOpposite", "ShapeLength"}  # l'expression de la taille la « fixe » aussi
    assert computed_sizes(values, held) == {"ShapeLength": "UOpposite"}
    state = constraint_of(values, ["UOffset", "UOpposite"], ["ShapeLength"])
    assert state.computed == ("ShapeLength",)
    assert state.fixed == ("UOffset", "UOpposite") and state.free == ("VOffset", "ShapeWidth")
    assert not state.fully
    assert constraint_of(values, ["UOffset", "ShapeLength"]).computed == ()


def test_une_taille_calculee_n_est_jamais_fixee_par_la_saisie() -> None:
    values = opening(ShapeLength=300.0, **{FIXED_PROPERTY: ["UOffset", "UOpposite"]})
    typed = fixed_by_typing(values, opening())
    assert "ShapeLength" not in typed[FIXED_PROPERTY]


def test_expression_de_la_taille_calculee() -> None:
    expression = SizeExpression("ShapeLength", "Length", "UOffset", 50.0)
    assert size_expression_text("Part003", expression) == "Part003.Length - UOffset - 50 mm"
    part = read_relative("1/3")
    assert isinstance(part, Relative)
    third = SizeExpression("ShapeWidth", "Width", "VOffset", part, 10.0)
    assert size_expression_text("Part003", third) == (
        "Part003.Width - VOffset - (Part003.Width * 1 / 3 + 10 mm)"
    )
    assert is_size_expression("Part003.Length - UOffset - 50 mm")
    assert not is_size_expression("Part003.Length * 1 / 3")  # une part relative
    assert not is_size_expression("Part003.Length - 20 mm")  # formule de l'utilisateur


# --- le contrôleur : début, fin, taille -------------------------------------------------------


def test_un_axe_neuf_a_trois_cotes_libres_et_l_autre_aussi() -> None:
    found = start(**{FIXED_PROPERTY: []})
    keys = (DimKey.LEFT, DimKey.RIGHT, DimKey.SIZE_U, DimKey.BOTTOM, DimKey.TOP, DimKey.SIZE_V)
    assert {found.status(key) for key in keys} == {Status.FREE}
    assert found.status(DimKey.ANGLE) is None  # l'angle est hors règle


def test_debut_et_taille_fixes_la_fin_est_calculee() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]})
    assert found.status(DimKey.LEFT) is Status.FIXED
    assert found.status(DimKey.SIZE_U) is Status.FIXED
    assert found.status(DimKey.RIGHT) is Status.COMPUTED
    assert found.status(DimKey.BOTTOM) is Status.FREE  # l'autre axe est indépendant


def test_fin_et_taille_fixes_le_debut_est_calcule() -> None:
    found = start(
        UReference="end", ShapeAnchor="u+", **{FIXED_PROPERTY: ["UOffset", "ShapeLength"]}
    )
    assert found.status(DimKey.RIGHT) is Status.FIXED
    assert found.status(DimKey.LEFT) is Status.COMPUTED


@pytest.mark.parametrize("key", [DimKey.RIGHT, DimKey.LEFT])
def test_taper_une_cote_calculee_est_refuse(key: DimKey) -> None:
    fixed = ["UOffset", "ShapeLength"]
    found = (
        start(**{FIXED_PROPERTY: fixed})
        if key is DimKey.RIGHT
        else start(UReference="end", ShapeAnchor="u+", **{FIXED_PROPERTY: fixed})
    )
    assert not found.editor.type_value(key, 20.0)
    assert "Cote calculée" in found.editor.message and "libérez-en une" in found.editor.message
    assert found.editor.type_text(key, "1/3")  # lu comme une part, puis refusé
    assert "Cote calculée" in found.editor.message
    assert not found.editor.fix_dimension(key)
    assert found.written == [] and found.sizes == []  # rien n'a été écrit


def test_fixer_une_cote_calculee_par_une_part_est_refuse() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]})
    assert not found.editor.type_relative(DimKey.RIGHT, Relative(0.5, 1, 2))
    assert "Cote calculée" in found.editor.message and found.written == []


def test_debut_puis_fin_la_taille_devient_calculee_par_une_expression() -> None:
    found = two_sided()
    values = found.last()
    assert values["UOffset"] == 100.0 and values["UReference"] == "start"
    assert values["ShapeLength"] == 450.0 and values["ShapeAnchor"] == "u-"
    assert values[FIXED_PROPERTY] == ["UOffset", "UOpposite"]  # la taille n'est pas fixée
    expression, prop = found.sizes[-1]
    assert prop == "ShapeLength"
    assert expression == SizeExpression("ShapeLength", "Length", "UOffset", 50.0)
    assert found.editor.constraint().computed == ("ShapeLength",)
    states = {key: found.status(key) for key in (DimKey.LEFT, DimKey.RIGHT, DimKey.SIZE_U)}
    assert states == {
        DimKey.LEFT: Status.FIXED,
        DimKey.RIGHT: Status.FIXED,
        DimKey.SIZE_U: Status.COMPUTED,
    }
    assert found.editor.computed_keys() == {DimKey.SIZE_U}


def test_taper_la_taille_calculee_est_refuse() -> None:
    found = two_sided()
    count = len(found.written)
    assert not found.editor.type_value(DimKey.SIZE_U, 80.0)
    assert "Cote calculée" in found.editor.message and len(found.written) == count


def test_la_taille_calculee_n_est_pas_tirable_a_la_souris() -> None:
    found = two_sided()
    locked = found.editor.locked_handles()
    assert DimKey.SIZE_U not in locked  # clé de poignée de côté :
    assert DimKey.RIGHT in locked and DimKey.LEFT in locked  # les côtés de u changeraient la taille
    assert None not in locked  # le centre glisse encore sur v (position sur v libre)


def test_fin_tapee_en_part_de_la_piece() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"], "ShapeAnchor": "u-"})
    assert found.editor.type_text(DimKey.RIGHT, "1/3")
    assert found.last()["ShapeLength"] == pytest.approx(300.0)  # 600 - 100 - 200
    expression, _prop = found.sizes[-1]
    assert expression is not None and isinstance(expression.end, Relative)
    assert size_expression_text("Part003", expression) == (
        "Part003.Length - UOffset - (Part003.Length * 1 / 3)"
    )


def test_fin_puis_debut_le_debut_devient_l_ancrage() -> None:
    found = start(
        UReference="end",
        UOffset=50.0,
        ShapeAnchor="u+",
        **{FIXED_PROPERTY: ["UOffset"]},
    )
    assert found.editor.type_value(DimKey.LEFT, 100.0)
    values = found.last()
    assert values["ShapeAnchor"] == "u-" and values["UReference"] == "start"
    assert values["UOffset"] == 100.0 and values["ShapeLength"] == 450.0
    assert found.sizes[-1][0] == SizeExpression("ShapeLength", "Length", "UOffset", 50.0)
    assert found.relatives[-1] == ("UOffset", None)  # l'ancienne position n'a plus d'expression


def test_taille_trop_petite_refusee() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"], "ShapeAnchor": "u-"})
    assert not found.editor.type_value(DimKey.RIGHT, 500.0)  # 600 - 100 - 500 < 1 mm
    assert "ne laisseraient pas 1 mm" in found.editor.message and found.written == []


def test_cote_negative_refusee_pour_le_deuxieme_cote() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"], "ShapeAnchor": "u-"})
    assert not found.editor.type_value(DimKey.RIGHT, -5.0)
    assert not found.editor.type_value(DimKey.RIGHT, float("inf"))
    assert found.written == [] and found.sizes == []


def test_le_cadenas_ouvert_de_la_fin_la_fixe_a_sa_valeur() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"], "ShapeAnchor": "u-"})
    assert found.editor.fix_dimension(DimKey.RIGHT)  # fin du moment : 600 - 100 - 100 = 400
    assert found.last()["ShapeLength"] == pytest.approx(100.0)
    expression, _prop = found.sizes[-1]
    assert expression is not None and expression.end == pytest.approx(400.0)
    assert found.last()[FIXED_PROPERTY] == ["UOffset", "UOpposite"]


def test_retaper_la_fin_met_a_jour_l_expression() -> None:
    found = two_sided()
    assert found.editor.type_value(DimKey.RIGHT, 80.0)
    assert found.last()["ShapeLength"] == 420.0
    assert found.sizes[-1][0] == SizeExpression("ShapeLength", "Length", "UOffset", 80.0)


def test_retaper_le_debut_garde_l_expression_de_la_taille() -> None:
    found = two_sided()
    assert found.editor.type_value(DimKey.LEFT, 120.0)
    assert found.last()["UOffset"] == 120.0 and found.last()[FIXED_PROPERTY] == [
        "UOffset",
        "UOpposite",
    ]
    assert len(found.sizes) == 1  # l'expression suit UOffset d'elle-même


def test_liberer_la_fin_retire_l_expression() -> None:
    found = two_sided()
    assert found.editor.release_dimension(DimKey.RIGHT)
    assert found.last()[FIXED_PROPERTY] == ["UOffset"]
    assert found.sizes[-1] == (None, "ShapeLength")
    assert found.last()["ShapeLength"] == 450.0  # la taille garde sa valeur
    assert found.status(DimKey.SIZE_U) is Status.FREE and found.status(DimKey.RIGHT) is Status.FREE


def test_liberer_le_debut_garde_la_fin_comme_position() -> None:
    found = two_sided()
    assert found.editor.release_dimension(DimKey.LEFT)
    values = found.last()
    assert values["ShapeAnchor"] == "u+" and values["UReference"] == "end"
    assert values["UOffset"] == 50.0 and values["ShapeLength"] == 450.0
    assert values[FIXED_PROPERTY] == ["UOffset"]
    assert found.sizes[-1] == (None, "ShapeLength")
    assert found.relatives[-1] == ("UOffset", None)
    assert found.status(DimKey.RIGHT) is Status.FIXED and found.status(DimKey.LEFT) is Status.FREE


def test_deux_cotes_fixees_puis_la_taille_se_libere_seule() -> None:
    """Début et taille fixés, la fin est calculée ; libérer la taille rend la fin libre."""
    found = start(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"], "ShapeAnchor": "u-"})
    assert found.editor.release_dimension(DimKey.SIZE_U)
    assert found.status(DimKey.RIGHT) is Status.FREE and found.status(DimKey.LEFT) is Status.FIXED


# --- depuis le centre, perçage et rond --------------------------------------------------------


def test_depuis_le_centre_un_seul_cote_peut_etre_fixe() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"]})
    found.editor.set_from_center(True)
    assert found.status(DimKey.LEFT) is Status.FIXED
    assert found.status(DimKey.RIGHT) is Status.COMPUTED  # début + fin = longueur de la face
    assert found.status(DimKey.SIZE_U) is Status.FREE  # la taille est indépendante
    assert not found.editor.type_value(DimKey.RIGHT, 100.0)
    assert "l'autre cote de position est déjà fixée" in found.editor.message
    assert found.written == [] and found.sizes == []
    assert found.editor.type_value(DimKey.SIZE_U, 80.0)  # la taille se fixe
    assert found.last()[FIXED_PROPERTY] == ["UOffset", "ShapeLength"]


def test_depuis_le_centre_la_saisie_du_cote_fixe_reste_possible() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"]})
    found.editor.set_from_center(True)
    assert found.editor.type_value(DimKey.LEFT, 200.0)
    assert found.last()["UOffset"] == 200.0 and found.sizes == []


def test_percage_au_plus_un_cote_fixe() -> None:
    values = default_values(Mode.DRILL)
    found = Recorder(
        {**values, "UReference": "start", "UOffset": 100.0, FIXED_PROPERTY: ["UOffset"]}
    )
    assert found.status(DimKey.LEFT) is Status.FIXED
    assert found.status(DimKey.RIGHT) is Status.COMPUTED
    assert found.status(DimKey.SIZE_U) is None  # le diamètre n'est pas une cote comptée
    assert not found.editor.type_value(DimKey.RIGHT, 50.0)
    assert "elles mesurent le même point" in found.editor.message


def test_rond_au_plus_un_cote_fixe_et_son_diametre_independant() -> None:
    found = start(ShapeKind="round", **{FIXED_PROPERTY: ["UOffset"]})
    assert found.status(DimKey.LEFT) is Status.FIXED
    assert found.status(DimKey.RIGHT) is Status.COMPUTED
    assert found.status(DimKey.SIZE_U) is Status.FREE
    assert not found.editor.type_value(DimKey.RIGHT, 50.0) and found.sizes == []


def test_forme_tournee_pas_d_expression_de_taille() -> None:
    found = start(ShapeRotation=30.0, **{FIXED_PROPERTY: ["UOffset", "ShapeRotation"]})
    box = found.editor.box()
    assert box is not None and box.turned
    assert found.status(DimKey.RIGHT) is Status.COMPUTED  # un seul côté
    assert found.status(DimKey.ANGLE) is Status.FIXED  # l'angle est hors règle


def test_angle_hors_regle() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset", "ShapeLength", "ShapeRotation"]})
    assert found.status(DimKey.ANGLE) is Status.FIXED
    assert found.editor.type_value(DimKey.ANGLE, 15.0)  # jamais refusé par la règle
    free = start(ShapeRotation=30.0)
    assert free.status(DimKey.ANGLE) is Status.FREE
    assert free.editor.fix_dimension(DimKey.ANGLE)
    assert free.last()[FIXED_PROPERTY][-1] == "ShapeRotation"


def test_le_contour_est_hors_regle() -> None:
    edit = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)
    edit.fixed = (point_name(0, 0), point_name(0, 1))  # u et v d'un point : rien n'est calculé
    assert edit.fixed_axes() >= {(0, 0), (0, 1)} and edit.constraint().computed == ()
    edit.active = 1  # le cadenas ouvert d'un autre point le fixe sans rien refuser
    assert edit.fix_axis(1)
    assert point_name(1, 1) in edit.fixed and edit.constraint().computed == ()


# --- cas limites de l'état --------------------------------------------------------------------


def test_etat_sans_forme_ni_position() -> None:
    assert key_statuses(OPENING, None, Constraint(), False) == {}
    box = shape_box(OPENING, SIZE)
    assert box is not None
    assert (
        key_status(DimKey.LEFT, OPENING, box, Constraint(), False) is None
    )  # position non comptée


# --- le document ------------------------------------------------------------------------------


@pytest.fixture
def fixed_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.part_machining_fixed")


def two_sided_object() -> Any:
    obj = FakeObject(
        board(),
        Family="opening",
        **{FIXED_PROPERTY: ["UOffset", "UOpposite"], "ShapeLength": 450.0},
    )
    obj.Part.Name = "Part003"
    return obj


def test_pose_de_l_expression_de_la_taille(fixed_module: ModuleType) -> None:
    obj = two_sided_object()
    fixed_module.set_size_expression(obj, SizeExpression("ShapeLength", "Length", "UOffset", 50.0))
    assert obj.__dict__["ExpressionEngine"] == [("ShapeLength", "Part003.Length - UOffset - 50 mm")]
    state = fixed_module.constraint_of_machining(obj)
    assert state.computed == ("ShapeLength",) and "UOpposite" in state.fixed
    assert "ShapeLength" not in state.free and "ShapeLength" not in state.fixed


def test_sans_piece_l_expression_est_refusee(fixed_module: ModuleType) -> None:
    obj = two_sided_object()
    obj.__dict__["Part"] = None
    with pytest.raises(ValueError, match="taille calculée"):
        fixed_module.set_size_expression(obj, SizeExpression("ShapeLength", "Length", "UOffset", 5))


def test_retrait_de_l_expression_de_la_taille(fixed_module: ModuleType) -> None:
    obj = two_sided_object()
    obj.__dict__["ExpressionEngine"] = [("ShapeLength", "Part003.Length - UOffset - 50 mm")]
    fixed_module.clear_size_expression(obj, "ShapeLength")
    assert obj.__dict__["ExpressionEngine"] == []
    obj.__dict__["ExpressionEngine"] = [("ShapeLength", "Part003.Length - 20 mm")]
    fixed_module.clear_size_expression(obj, "ShapeLength")  # formule de l'utilisateur : gardée
    assert obj.__dict__["ExpressionEngine"] == [("ShapeLength", "Part003.Length - 20 mm")]


@pytest.mark.parametrize("released", ["UOffset", "UOpposite"])
def test_liberer_un_cote_libere_aussi_l_expression(fixed_module: ModuleType, released: str) -> None:
    obj = two_sided_object()
    obj.__dict__["ExpressionEngine"] = [("ShapeLength", "Part003.Length - UOffset - 50 mm")]
    fixed_module.release_dimensions(obj, [released])
    assert obj.__dict__["ExpressionEngine"] == []
    assert obj.__dict__[FIXED_PROPERTY] == ([] if released == "UOffset" else ["UOffset"])
    assert obj.__dict__["ShapeLength"].Value == 450.0  # la taille garde sa valeur
