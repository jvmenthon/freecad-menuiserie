# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes libres d'un usinage (spécification « Cotes relatives et contraintes » § 3, lot C-b de
l'issue #317) : cotes qui comptent par famille, état contraint ou sous-contraint, ce que la
souris pose et ce que la saisie fixe, suivi des points du contour, lecture dans le document."""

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
from freecad.menuiserie.core.machining._shape_free import drag_marks, typed_names, updated_free
from freecad.menuiserie.core.machining.constraint import (
    FREE_PROPERTY,
    constraint_of,
    counted_dimensions,
    fixed_by_typing,
    merged_free,
    point_name,
    points_inserted,
    points_removed,
    without_changed,
)
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import TopView, pentagon
from tests.unit.test_usinage_objet import FakeObject, board

SIZE = PartSize(600.0, 400.0, 18.0)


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


def test_une_lumiere_compte_position_tailles_et_angle() -> None:
    assert counted_dimensions(opening()) == (
        "UOffset",
        "VOffset",
        "ShapeLength",
        "ShapeWidth",
        "ShapeRotation",
    )


def test_une_forme_ronde_n_a_pas_d_angle() -> None:
    names = counted_dimensions(opening(ShapeKind="round"))
    assert "ShapeRotation" not in names and names[:2] == ("UOffset", "VOffset")


def test_un_contour_compte_u_et_v_de_chaque_point() -> None:
    values = {"Family": "contour", "ShapePoints": [(0, 0, 0)] * 3}
    assert counted_dimensions(values) == tuple(point_name(i, a) for i in range(3) for a in (0, 1))
    assert point_name(3, 1) == "ShapePoints[3].v"


@pytest.mark.parametrize("family", ["footprint", "sketch"])
def test_empreinte_et_esquisse_n_ont_pas_de_cote_a_elles(family: str) -> None:
    assert counted_dimensions({"Family": family}) == ()


# --- état -------------------------------------------------------------------------------------


def test_sans_cote_libre_l_usinage_est_entierement_contraint() -> None:
    state = constraint_of(opening(), [])
    assert state.fully and state.count == 0


def test_les_cotes_libres_se_comptent_sans_doublon() -> None:
    state = constraint_of(opening(), ["UOffset", "UOffset", "ShapeLength"])
    assert not state.fully and state.free == ("UOffset", "ShapeLength")
    assert state.count == 2


def test_une_cote_qui_ne_compte_pas_n_est_jamais_libre() -> None:
    assert constraint_of(default_values(Mode.DRILL), ["ShapeLength", "UOffset"]).free == (
        "UOffset",
    )


def test_une_expression_ou_une_reference_fixe_la_cote() -> None:
    state = constraint_of(opening(), ["UOffset", "VOffset"], pinned=["UOffset"])
    assert state.free == ("VOffset",)


def test_l_empreinte_est_toujours_contrainte() -> None:
    assert constraint_of({"Family": "footprint"}, ["UOffset"]).fully


@pytest.mark.parametrize(("sketch", "fully"), [(False, False), (True, True), (None, True)])
def test_la_decoupe_par_esquisse_suit_l_esquisse(sketch: bool | None, fully: bool) -> None:
    state = constraint_of({"Family": "sketch"}, [], sketch_fully=sketch)
    assert state.fully is fully and state.count == 0


# --- listes -----------------------------------------------------------------------------------


def test_fusion_et_cotes_changees() -> None:
    assert merged_free(["a", "b"], ["b", "c"]) == ["a", "b", "c"]
    assert without_changed(["a", "b"], {"a": 1, "b": 2}, {"a": 1, "b": 3}) == ["a"]


def test_une_valeur_tapee_fixe_la_cote_changee() -> None:
    before = opening(**{FREE_PROPERTY: ["UOffset", "VOffset"]})
    typed = {**before, "UOffset": 100.0}
    assert fixed_by_typing(typed, before)[FREE_PROPERTY] == ["VOffset"]
    assert fixed_by_typing(before, before)[FREE_PROPERTY] == ["UOffset", "VOffset"]


def test_points_inseres_et_supprimes_decalent_les_suivants() -> None:
    stored = ["ShapePoints[1].u", "ShapePoints[3].v"]
    inserted = points_inserted(stored, 2)
    assert inserted == [
        "ShapePoints[1].u",
        "ShapePoints[4].v",
        "ShapePoints[2].u",
        "ShapePoints[2].v",
    ]
    assert points_removed(stored, 1) == ["ShapePoints[2].v"]
    assert points_removed(stored, 5) == stored


# --- gestes de la forme -----------------------------------------------------------------------


def test_marques_de_chaque_geste() -> None:
    box = box_of(opening())
    assert drag_marks(None, box) == ("UOffset", "VOffset")
    assert drag_marks(DimKey.RIGHT, box) == ("ShapeLength", "UOffset")
    assert drag_marks(DimKey.TOP, box) == ("ShapeWidth", "VOffset")
    assert drag_marks(DimKey.ANGLE, box) == ("ShapeRotation",)
    assert drag_marks(DimKey.RIGHT, None) == ("UOffset",)


def test_cotes_fixees_par_la_saisie() -> None:
    box = box_of(opening())
    assert typed_names(DimKey.ANGLE, box) == ("ShapeRotation",)
    assert typed_names(DimKey.SIZE_U, box) == ("ShapeLength",)
    assert typed_names(DimKey.SIZE_V, box) == ("ShapeWidth",)
    assert typed_names(DimKey.LEFT, box) == ("UOffset",)
    assert typed_names(DimKey.SIZE_U, None) == ()


def test_seule_une_cote_vraiment_changee_devient_libre() -> None:
    before, after = {"UOffset": 1.0, "VOffset": 2.0}, {"UOffset": 5.0, "VOffset": 2.0}
    assert updated_free([], before, after, ("UOffset", "VOffset"), ()) == ["UOffset"]
    assert updated_free(["UOffset"], before, after, (), ["UOffset"]) == []


def editor(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values or opening(), SIZE, written.append), written


def test_glisser_la_forme_libere_sa_position() -> None:
    edit, written = editor()
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (250.0, 180.0))
    edit.release()
    assert written[-1][FREE_PROPERTY] == ["UOffset", "VOffset"]


def test_tirer_un_cote_libere_la_taille_et_la_position() -> None:
    edit, written = editor()
    vue = Dessus()
    assert edit.press(vue, (270.0, 250.0))
    edit.move(vue, (320.0, 250.0))
    assert set(written[-1][FREE_PROPERTY]) == {"ShapeLength", "UOffset"}


def test_taper_une_taille_la_fixe() -> None:
    edit, written = editor(opening(**{FREE_PROPERTY: ["ShapeLength", "UOffset"]}))
    assert edit.type_value(DimKey.SIZE_U, 80.0)
    assert written[-1][FREE_PROPERTY] == ["UOffset"]


def test_taper_la_position_fixe_la_position() -> None:
    edit, written = editor(opening(**{FREE_PROPERTY: ["ShapeLength", "UOffset"]}))
    assert edit.type_value(DimKey.LEFT, 90.0)
    assert written[-1][FREE_PROPERTY] == ["ShapeLength"]


# --- contour ----------------------------------------------------------------------------------


def contour() -> ContourEditor:
    return ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)


def pixel(u: float, v: float) -> tuple[float, float]:
    return TopView().to_screen((u, v))


def test_glisser_un_point_le_libere() -> None:
    edit, vue = contour(), TopView()
    assert edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    edit.release()
    assert edit.free == ("ShapePoints[1].u", "ShapePoints[1].v")


def test_echap_rend_aussi_les_cotes_libres() -> None:
    edit, vue = contour(), TopView()
    edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    assert edit.escape()
    assert edit.free == ()


def test_un_geste_refuse_ne_libere_rien() -> None:
    def refuse(_cut: Any) -> None:
        raise ValueError("refusé")

    edit, vue = ContourEditor(pentagon(), CONTOUR_SIZE, refuse), TopView()
    edit.press(vue, pixel(600, 0))
    edit.move(vue, pixel(550, 20))
    assert edit.free == ()


def test_point_ajoute_libre_et_suivants_decales() -> None:
    edit = contour()
    edit.free = ("ShapePoints[2].u",)
    assert edit.double_click(TopView(), pixel(600, 150))  # côté entre les points 1 et 2
    assert set(edit.free) == {"ShapePoints[3].u", "ShapePoints[2].u", "ShapePoints[2].v"}


def test_point_supprime_perd_ses_cotes() -> None:
    edit = contour()
    edit.free = ("ShapePoints[0].u", "ShapePoints[1].u")
    edit.active = 0
    assert edit.delete_active()
    assert list(edit.free) == ["ShapePoints[0].u"]


# --- document ---------------------------------------------------------------------------------


@pytest.fixture
def free_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    with simulated_freecad(monkeypatch):
        yield importlib.import_module("freecad.menuiserie.features.part_machining_free")


def test_cotes_libres_lues_dans_l_usinage(free_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening", **{FREE_PROPERTY: ["UOffset", "VOffset"]})
    obj.__dict__["ExpressionEngine"] = [("VOffset", "Part.Length / 2")]
    state = free_module.constraint_of_machining(obj)
    assert state.free == ("UOffset",)


def test_usinage_sans_la_propriete_est_contraint(free_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening")
    obj.__dict__["PropertiesList"].remove(FREE_PROPERTY)
    assert free_module.stored_free(obj) == []
    assert free_module.constraint_of_machining(obj).fully


def test_ecriture_seulement_si_la_liste_change(free_module: ModuleType) -> None:
    obj = FakeObject(board(), Family="opening")
    free_module.write_free(obj, ["UOffset", "UOffset"])
    assert obj.__dict__[FREE_PROPERTY] == ["UOffset"]
    obj.__dict__["written"].clear()
    free_module.write_free(obj, ["UOffset"])
    assert obj.__dict__["written"] == []


def test_etat_de_l_esquisse_repli_sans_propriete(free_module: ModuleType) -> None:
    sketch = SimpleNamespace(PropertiesList=["FullyConstrained"], FullyConstrained=False)
    obj = FakeObject(board(), Family="sketch")
    obj.__dict__["Sketch"] = sketch
    assert free_module.sketch_fully_constrained(obj) is False
    assert not free_module.constraint_of_machining(obj).fully
    sketch.PropertiesList = []
    assert free_module.sketch_fully_constrained(obj) is None
    assert free_module.constraint_of_machining(obj).fully
