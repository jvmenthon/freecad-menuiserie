# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes fixées d'un usinage (spécification « Cotes relatives et contraintes » § 3, lot C-b de
l'issue #317, ADR 0088) : cotes qui comptent par famille, état contraint ou sous-contraint, ce que
la saisie fixe, ce que la souris ne change plus, cadenas qui libère, suivi des points du contour,
lecture dans le document."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import ModuleType, SimpleNamespace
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
from freecad.menuiserie.core.machining._shape_box import ShapeBox, shape_box
from freecad.menuiserie.core.machining._shape_fixed import (
    LockedHandle,
    drag_names,
    is_locked,
    typed_names,
)
from freecad.menuiserie.core.machining.constraint import (
    FIXED_PROPERTY,
    constraint_of,
    counted_dimensions,
    fixed_by_typing,
    merged_fixed,
    point_name,
    points_inserted,
    points_removed,
)
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import TopView, pentagon
from tests.unit.test_usinage_objet import FakeObject, board

SIZE = PartSize(600.0, 400.0, 18.0)
ALL = ("UOffset", "VOffset", "ShapeLength", "ShapeWidth")


def opening(**values: Any) -> dict[str, Any]:
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def box_of(values: dict[str, Any]) -> ShapeBox:
    box = shape_box(values, SIZE)
    assert box is not None
    return box


# --- cotes qui comptent -----------------------------------------------------------------------


def test_un_percage_ne_compte_que_sa_position() -> None:
    assert counted_dimensions(default_values(Mode.DRILL)) == ("UOffset", "VOffset")


def test_une_lumiere_compte_position_et_tailles() -> None:
    assert counted_dimensions(opening()) == ALL


def test_l_angle_zero_jamais_tape_ne_compte_pas() -> None:
    assert "ShapeRotation" not in counted_dimensions(opening(ShapeRotation=0.0))


def test_l_angle_tourne_ou_tape_compte() -> None:
    assert counted_dimensions(opening(ShapeRotation=30.0))[-1] == "ShapeRotation"
    assert counted_dimensions(opening(ShapeRotation=0.0), ["ShapeRotation"])[-1] == "ShapeRotation"


def test_une_forme_ronde_n_a_pas_d_angle() -> None:
    names = counted_dimensions(opening(ShapeKind="round", ShapeRotation=30.0), ["ShapeRotation"])
    assert "ShapeRotation" not in names and names[:2] == ("UOffset", "VOffset")


def test_un_contour_compte_u_et_v_de_chaque_point() -> None:
    values = {"Family": "contour", "ShapePoints": [(0, 0, 0)] * 3}
    assert counted_dimensions(values) == tuple(point_name(i, a) for i in range(3) for a in (0, 1))
    assert point_name(3, 1) == "ShapePoints[3].v"


@pytest.mark.parametrize("family", ["footprint", "sketch"])
def test_empreinte_et_esquisse_n_ont_pas_de_cote_a_elles(family: str) -> None:
    assert counted_dimensions({"Family": family}) == ()


# --- état -------------------------------------------------------------------------------------


def test_un_usinage_neuf_est_libre_sur_toutes_ses_cotes() -> None:
    state = constraint_of(opening(), [])
    assert not state.fully and state.free == ALL and state.fixed == () and state.count == 4


def test_les_cotes_fixees_se_comptent_sans_doublon() -> None:
    state = constraint_of(opening(), ["UOffset", "UOffset", "ShapeLength"])
    assert state.fixed == ("UOffset", "ShapeLength")
    assert state.free == ("VOffset", "ShapeWidth") and not state.fully


def test_tout_fixe_est_entierement_contraint() -> None:
    state = constraint_of(opening(), list(ALL))
    assert state.fully and state.count == 0 and state.fixed == ALL


def test_une_cote_qui_ne_compte_pas_n_est_jamais_fixee() -> None:
    state = constraint_of(default_values(Mode.DRILL), ["ShapeLength", "UOffset"])
    assert state.fixed == ("UOffset",) and state.free == ("VOffset",)


def test_une_expression_ou_une_reference_fixe_la_cote() -> None:
    state = constraint_of(opening(), [], pinned=["UOffset", "ShapeWidth"])
    assert state.fixed == ("UOffset", "ShapeWidth") and state.free == ("VOffset", "ShapeLength")


def test_l_angle_zero_n_est_ni_libre_ni_fixe() -> None:
    state = constraint_of(opening(), list(ALL))
    assert "ShapeRotation" not in state.free + state.fixed and state.fully


def test_l_angle_tourne_est_libre_puis_fixe_une_fois_tape() -> None:
    turned = opening(ShapeRotation=30.0)
    assert constraint_of(turned, list(ALL)).free == ("ShapeRotation",)
    assert constraint_of(turned, [*ALL, "ShapeRotation"]).fully


def test_l_empreinte_est_toujours_contrainte() -> None:
    assert constraint_of({"Family": "footprint"}, ["UOffset"]).fully


@pytest.mark.parametrize(("sketch", "fully"), [(False, False), (True, True), (None, True)])
def test_la_decoupe_par_esquisse_suit_l_esquisse(sketch: bool | None, fully: bool) -> None:
    state = constraint_of({"Family": "sketch"}, [], sketch_fully=sketch)
    assert state.fully is fully and state.count == 0


# --- listes -----------------------------------------------------------------------------------


def test_fusion_sans_doublon() -> None:
    assert merged_fixed(["a", "b"], ["b", "c"]) == ["a", "b", "c"]


def test_une_valeur_tapee_ou_un_prereglage_fixe_la_cote_changee() -> None:
    before = opening()
    typed = {**before, "UOffset": 100.0}
    assert fixed_by_typing(typed, before)[FIXED_PROPERTY] == ["UOffset"]
    assert fixed_by_typing(before, before)[FIXED_PROPERTY] == []
    again = {**typed, FIXED_PROPERTY: ["VOffset"]}
    assert fixed_by_typing({**again, "ShapeWidth": 9.0}, again)[FIXED_PROPERTY] == [
        "VOffset",
        "ShapeWidth",
    ]


def test_un_angle_tape_a_zero_est_fixe() -> None:
    before = opening(ShapeRotation=30.0)
    assert fixed_by_typing({**before, "ShapeRotation": 0.0}, before)[FIXED_PROPERTY] == [
        "ShapeRotation"
    ]


def test_une_cote_sans_rapport_avec_la_famille_n_est_pas_fixee() -> None:
    before = default_values(Mode.DRILL)
    typed = {**before, "Depth": 5.0, "ShapeLength": 9.0}
    assert fixed_by_typing(typed, before)[FIXED_PROPERTY] == []


def test_points_inseres_et_supprimes_decalent_les_suivants() -> None:
    stored = ["ShapePoints[1].u", "ShapePoints[3].v"]
    assert points_inserted(stored, 2) == ["ShapePoints[1].u", "ShapePoints[4].v"]
    assert points_removed(stored, 1) == ["ShapePoints[2].v"]
    assert points_removed(stored, 5) == stored


# --- gestes de la forme -----------------------------------------------------------------------


def test_cotes_changees_par_chaque_geste() -> None:
    box = box_of(opening())
    assert drag_names(None, box) == ("UOffset", "VOffset")
    assert drag_names(DimKey.RIGHT, box) == ("ShapeLength", "UOffset")
    assert drag_names(DimKey.TOP, box) == ("ShapeWidth", "VOffset")
    assert drag_names(DimKey.ANGLE, box) == ("ShapeRotation",)
    assert drag_names(DimKey.RIGHT, None) == ("UOffset",)


def test_cotes_fixees_par_la_saisie() -> None:
    box = box_of(opening())
    assert typed_names(DimKey.ANGLE, box) == ("ShapeRotation",)
    assert typed_names(DimKey.SIZE_U, box) == ("ShapeLength",)
    assert typed_names(DimKey.SIZE_V, box) == ("ShapeWidth",)
    assert typed_names(DimKey.LEFT, box) == ("UOffset",)
    assert typed_names(DimKey.SIZE_U, None) == ()


def test_poignees_grisees() -> None:
    box = box_of(opening())
    assert not is_locked(None, box, {"UOffset"})  # une position libre : le centre glisse encore
    assert is_locked(None, box, {"UOffset", "VOffset"})
    assert is_locked(DimKey.RIGHT, box, {"ShapeLength"})
    assert is_locked(DimKey.RIGHT, box, {"UOffset"})  # le côté déplacerait le centre
    assert not is_locked(DimKey.TOP, box, {"UOffset", "ShapeLength"})
    assert is_locked(DimKey.ANGLE, box, {"ShapeRotation"})


def editor(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values or opening(), SIZE, written.append), written


def drag_centre(edit: ShapeEditor, to: tuple[float, float]) -> None:
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, to)
    edit.release()


def test_glisser_une_forme_libre_ne_fixe_rien() -> None:
    edit, written = editor()
    drag_centre(edit, (250.0, 180.0))
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (250.0, 180.0)
    assert written[-1][FIXED_PROPERTY] == []


def test_une_position_fixee_ne_glisse_que_sur_l_autre_axe() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["UOffset"]}))
    drag_centre(edit, (250.0, 180.0))
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (220.0, 180.0)
    edit, written = editor(opening(**{FIXED_PROPERTY: ["VOffset"]}))
    drag_centre(edit, (250.0, 180.0))
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (250.0, 250.0)


def test_deux_positions_fixees_la_poignee_du_centre_n_est_pas_saisie() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["UOffset", "VOffset"]}))
    assert not edit.press(Dessus(), (220.0, 250.0)) and not edit.dragging
    assert written == [] and None in edit.locked_handles()
    assert edit.locked_at(Dessus(), (220.0, 250.0)) is LockedHandle.CENTRE


def test_un_cote_dont_la_taille_est_fixee_n_est_pas_tire() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["ShapeLength"]}))
    vue = Dessus()
    assert not edit.press(vue, (270.0, 250.0)) and not edit.dragging
    assert edit.locked_at(vue, (270.0, 250.0)) is LockedHandle.SIDE
    assert edit.press(vue, (220.0, 275.0))  # le côté du haut reste libre
    edit.move(vue, (220.0, 300.0))
    assert written and written[-1]["ShapeWidth"] != opening()["ShapeWidth"]


def test_la_rotation_fixee_n_est_pas_tiree() -> None:
    edit, _written = editor(opening(ShapeRotation=30.0, **{FIXED_PROPERTY: ["ShapeRotation"]}))
    layout = edit.layout(Dessus())
    assert layout is not None and layout.stem is not None
    assert not edit.press(Dessus(), layout.stem[1]) and DimKey.ANGLE in edit.locked_handles()
    assert edit.locked_at(Dessus(), layout.stem[1]) is LockedHandle.ANGLE


def test_la_rotation_non_fixee_se_tire() -> None:
    edit, _written = editor(opening(ShapeRotation=30.0))
    layout = edit.layout(Dessus())
    assert layout is not None and layout.stem is not None
    assert edit.press(Dessus(), layout.stem[1]) and edit.locked_at(Dessus(), layout.stem[1]) is None


def test_taper_une_taille_la_fixe() -> None:
    edit, written = editor()
    assert edit.type_value(DimKey.SIZE_U, 80.0)
    assert written[-1][FIXED_PROPERTY] == ["ShapeLength"]
    assert edit.fixed_keys() == {DimKey.SIZE_U}


def test_taper_la_position_fixe_la_position() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["ShapeLength"]}))
    assert edit.type_value(DimKey.LEFT, 90.0)
    assert written[-1][FIXED_PROPERTY] == ["ShapeLength", "UOffset"]
    assert edit.fixed_keys() == {DimKey.SIZE_U, DimKey.LEFT}
    assert edit.computed_keys() == {DimKey.RIGHT}  # début et taille fixés : la fin est calculée


def test_etiquettes_libres_et_fixees() -> None:
    edit, _written = editor(opening(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]}))
    assert edit.fixed_keys() == {DimKey.LEFT, DimKey.SIZE_U}
    assert edit.computed_keys() == {DimKey.RIGHT}
    assert edit.free_keys() == {DimKey.TOP, DimKey.BOTTOM, DimKey.SIZE_V}


def click_lock(edit: ShapeEditor, key: DimKey) -> bool:
    """Clic sur le cadenas de l'étiquette ``key`` (à gauche du centre de l'étiquette)."""
    layout = edit.layout(Dessus())
    assert layout is not None
    label = dict(layout.dims)[key].label
    edit.lock_span = lambda _key, _text: (-20.0, -4.0)
    return edit.press(Dessus(), (label[0] - 12.0, label[1]))


def test_le_cadenas_libere_la_cote() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["ShapeLength", "UOffset"]}))
    asked: list[DimKey] = []
    edit.edit = lambda key, _value: asked.append(key)
    assert click_lock(edit, DimKey.SIZE_U)
    assert written[-1][FIXED_PROPERTY] == ["UOffset"] and asked == []
    assert edit.fixed_keys() == {DimKey.LEFT}


def test_la_valeur_hors_du_cadenas_ouvre_la_saisie() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["ShapeLength"]}))
    asked: list[DimKey] = []
    edit.edit = lambda key, _value: asked.append(key)
    layout = edit.layout(Dessus())
    assert layout is not None
    label = dict(layout.dims)[DimKey.SIZE_U].label
    edit.lock_span = lambda _key, _text: (-20.0, -4.0)
    assert edit.press(Dessus(), (label[0] + 10.0, label[1]))
    assert asked == [DimKey.SIZE_U] and written == []


def test_le_cadenas_ouvert_fixe_la_cote_a_sa_valeur() -> None:
    edit, written = editor()
    asked: list[DimKey] = []
    edit.edit = lambda key, _value: asked.append(key)
    before = edit.value(DimKey.SIZE_U)
    assert click_lock(edit, DimKey.SIZE_U)
    assert asked == [] and written[-1][FIXED_PROPERTY] == ["ShapeLength"]
    assert written[-1]["ShapeLength"] == pytest.approx(before)  # sans retaper la valeur
    assert edit.fixed_keys() == {DimKey.SIZE_U}


def test_une_cote_sans_cadenas_ouvre_la_saisie() -> None:
    edit, written = editor()  # l'angle 0° jamais tapé ne compte pas : ni libre ni fixé
    asked: list[DimKey] = []
    edit.edit = lambda key, _value: asked.append(key)
    assert click_lock(edit, DimKey.ANGLE)
    assert asked == [DimKey.ANGLE] and written == []


def test_le_cadenas_passe_par_le_rappel_du_document() -> None:
    edit, written = editor(opening(**{FIXED_PROPERTY: ["UOffset"]}))
    seen: list[tuple[str, ...]] = []

    def refuse(names: tuple[str, ...]) -> str:
        seen.append(names)
        return "Cote liée à Montant : détacher"

    edit.unlock = refuse
    assert click_lock(edit, DimKey.LEFT)
    assert seen == [("UOffset",)] and written == []
    assert edit.message == "Cote liée à Montant : détacher"


def test_l_etat_du_document_remplace_le_calcul() -> None:
    from freecad.menuiserie.core.machining.constraint import Constraint

    edit, _written = editor(opening(**{FIXED_PROPERTY: ["UOffset"]}))
    assert edit.constraint().fixed == ("UOffset",)
    edit.state = lambda: Constraint((), ("VOffset",))  # une expression pilote la cote
    assert edit.fixed_keys() == {DimKey.BOTTOM} and edit.computed_keys() == {DimKey.TOP}
    assert None not in edit.locked_handles()


# --- contour ----------------------------------------------------------------------------------


def contour() -> ContourEditor:
    return ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)


def pixel(u: float, v: float) -> tuple[float, float]:
    return TopView().to_screen((u, v))


def test_glisser_un_point_ne_fixe_rien() -> None:
    edit, vue = contour(), TopView()
    assert edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    edit.release()
    assert edit.points()[1] == (550.0, 20.0) and edit.fixed == ()


def test_une_coordonnee_fixee_ne_bouge_pas() -> None:
    edit, vue = contour(), TopView()
    edit.fixed = (point_name(1, 0),)
    assert edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    assert edit.points()[1] == (600.0, 20.0)
    edit.release()
    edit.fixed = (point_name(1, 1),)
    edit.press(vue, pixel(600, 20))
    edit.move(vue, pixel(550, 60))
    assert edit.points()[1] == (550.0, 20.0)


def test_deux_coordonnees_fixees_le_point_n_est_pas_tire() -> None:
    edit, vue = contour(), TopView()
    edit.fixed = (point_name(1, 0), point_name(1, 1))
    assert edit.press(vue, pixel(600, 0)) and edit.active == 1 and not edit.dragging


def test_echap_rend_les_cotes_fixees() -> None:
    edit, vue = contour(), TopView()
    edit.fixed = (point_name(1, 1),)
    edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    assert edit.escape() and edit.fixed == (point_name(1, 1),)


def test_point_ajoute_libre_et_suivants_decales() -> None:
    edit = contour()
    edit.fixed = ("ShapePoints[2].u",)
    assert edit.double_click(TopView(), pixel(600, 150))  # côté entre les points 1 et 2
    assert edit.fixed == ("ShapePoints[3].u",)


def test_point_supprime_perd_ses_cotes() -> None:
    edit = contour()
    edit.fixed = ("ShapePoints[0].u", "ShapePoints[1].u")
    edit.active = 0
    assert edit.delete_active()
    assert list(edit.fixed) == ["ShapePoints[0].u"]


def test_cadenas_du_contour_libere_la_coordonnee() -> None:
    edit, vue = contour(), TopView()
    edit.active = 1
    edit.fixed = (point_name(1, 0), point_name(1, 1))
    edit.lock_span = lambda _text: (-20.0, -4.0)
    middle = edit.layout().point_dims[0].middle  # milieu de la cote u du point 2
    x, y = vue.to_screen(middle)
    assert edit.press(vue, (x - 12.0, y))
    assert list(edit.fixed) == [point_name(1, 1)]
    focused: list[int] = []
    edit.focus = focused.append
    assert edit.press(vue, (x + 10.0, y)) and focused == [0]
    assert list(edit.fixed) == [point_name(1, 1)]


# --- document ---------------------------------------------------------------------------------


@pytest.fixture
def fixed_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.part_machining_fixed")


def test_cotes_fixees_lues_dans_l_usinage(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening", **{FIXED_PROPERTY: ["UOffset"]})
    obj.__dict__["ExpressionEngine"] = [("VOffset", "Part.Length / 2")]
    state = fixed_module.constraint_of_machining(obj)
    assert state.fixed == ("UOffset", "VOffset") and state.free == ("ShapeLength", "ShapeWidth")


def test_usinage_sans_la_propriete_est_libre(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening")
    obj.__dict__["PropertiesList"].remove(FIXED_PROPERTY)
    assert fixed_module.stored_fixed(obj) == []
    assert fixed_module.constraint_of_machining(obj).count == 4


def test_ecriture_seulement_si_la_liste_change(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening")
    fixed_module.write_fixed(obj, ["UOffset", "UOffset"])
    assert obj.__dict__[FIXED_PROPERTY] == ["UOffset"]
    obj.__dict__["written"].clear()
    fixed_module.write_fixed(obj, ["UOffset"])
    assert obj.__dict__["written"] == []


def test_liberer_une_cote_la_retire_de_la_liste(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening", **{FIXED_PROPERTY: ["UOffset", "ShapeLength"]})
    fixed_module.release_dimensions(obj, ["UOffset"])
    assert obj.__dict__[FIXED_PROPERTY] == ["ShapeLength"]


def test_liberer_une_cote_en_expression_retire_l_expression(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening", **{FIXED_PROPERTY: ["UOffset"]})
    obj.__dict__["ExpressionEngine"] = [("UOffset", "Part.Length * 1 / 3")]
    fixed_module.release_dimensions(obj, ["UOffset"])
    assert obj.__dict__["ExpressionEngine"] == [] and obj.__dict__[FIXED_PROPERTY] == []
    assert fixed_module.constraint_of_machining(obj).free[0] == "UOffset"


def test_liberer_une_cote_liee_a_une_autre_piece_est_refuse(fixed_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening", **{FIXED_PROPERTY: ["UOffset"]})
    slots = importlib.import_module("freecad.menuiserie.features.part_machining_relative")
    refs = importlib.import_module("freecad.menuiserie.features.part_machining_refs")
    reference = SimpleNamespace(target=SimpleNamespace(Label="Montant"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(fixed_module, "active_slots", lambda _obj: [slots.RELATIVE_SLOTS["UOffset"]])
        patch.setattr(fixed_module, "reference_of", lambda _obj, _slot: reference)
        with pytest.raises(ValueError, match="Cote liée à Montant"):
            fixed_module.release_dimensions(obj, ["UOffset"])
        assert obj.__dict__[FIXED_PROPERTY] == ["UOffset"]  # rien n'est écrit
        patch.setattr(fixed_module, "reference_of", lambda _obj, _slot: None)
        with pytest.raises(ValueError, match="une autre pièce"):
            fixed_module.release_dimensions(obj, ["UOffset"])
    assert refs is not None


def test_etat_de_l_esquisse_repli_sans_propriete(fixed_module: ModuleType) -> None:
    sketch = SimpleNamespace(PropertiesList=["FullyConstrained"], FullyConstrained=False)
    obj = FakeObject(board(), Family="sketch")
    obj.__dict__["Sketch"] = sketch
    assert fixed_module.sketch_fully_constrained(obj) is False
    assert not fixed_module.constraint_of_machining(obj).fully
    sketch.PropertiesList = []
    assert fixed_module.sketch_fully_constrained(obj) is None
    assert fixed_module.constraint_of_machining(obj).fully
