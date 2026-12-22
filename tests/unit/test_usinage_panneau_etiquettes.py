# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau et étiquettes cohérents (retour de jv du 2026-12-20, 21 h 13, issue #317) : le champ de
position du panneau montre la cote de l'étiquette définie de son axe, dans les deux modes de la
case « Coter depuis le centre », et la saisie du champ est celle de l'étiquette : mêmes valeurs
écrites, même point posé, mêmes cotes fixées, mêmes refus."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    Anchor,
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
)
from freecad.menuiserie.core.machining._contour_edit import dimension_text
from freecad.menuiserie.core.machining._shape_box import shape_box
from freecad.menuiserie.core.machining._shape_layout import dim_value
from freecad.menuiserie.core.machining.axis_rule import Status
from freecad.menuiserie.core.machining.panel_position import (
    PanelPosition,
    middle_offset,
    reference_key,
    shown_offsets,
)
from freecad.menuiserie.core.machining.relative import RelativePlan

SIZE = PartSize(600.0, 400.0, 18.0)
KEYS = {
    ("start", 0): DimKey.LEFT,
    ("end", 0): DimKey.RIGHT,
    ("start", 1): DimKey.BOTTOM,
    ("end", 1): DimKey.TOP,
}
CASES = [(ref, centre) for ref in ("start", "end") for centre in (False, True)]


def forme(**values: Any) -> dict[str, Any]:
    """Lumière 100 x 50, posée par son centre à (220, 250) depuis le début."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


class Poste:
    """Un contrôleur de forme, les valeurs qu'il a écrites et les expressions qu'il a posées."""

    def __init__(self, values: dict[str, Any], from_center: bool) -> None:
        self.written: list[dict[str, Any]] = []
        self.plans: list[tuple[str, RelativePlan | None]] = []
        self.editor = ShapeEditor(values, SIZE, self.written.append)
        self.editor.set_from_center(from_center)
        self.editor.relative.write = lambda prop, plan: self.plans.append((prop, plan))
        self.panel = PanelPosition(self.editor)

    def result(self) -> tuple[dict[str, Any] | None, list[tuple[str, RelativePlan | None]]]:
        return (self.written[-1] if self.written else None), self.plans


def shown_by_label(values: dict[str, Any], key: DimKey, from_center: bool) -> str:
    box = shape_box(values, SIZE)
    assert box is not None
    return dimension_text(dim_value(box, key, from_center))


@pytest.mark.parametrize(("reference", "from_center"), CASES)
@pytest.mark.parametrize("axis", [0, 1])
def test_le_champ_montre_la_cote_de_l_etiquette_definie(
    reference: str, from_center: bool, axis: int
) -> None:
    prefix = "UV"[axis]
    values = forme(**{f"{prefix}Reference": reference, "ShapeAnchor": "u-v-"})
    shown = shown_offsets(values, SIZE, from_center)
    key = KEYS[(reference, axis)]
    assert reference_key(values, axis) is key
    assert f"{shown[f'{prefix}Offset']:g}" == shown_by_label(values, key, from_center)


def test_les_deux_modes_donnent_des_valeurs_differentes_sans_deplacer_la_forme() -> None:
    values = forme()
    edge = shown_offsets(values, SIZE, False)
    centre = shown_offsets(values, SIZE, True)
    assert centre["UOffset"] == 220.0 and edge["UOffset"] == 170.0  # centre, puis bord gauche
    assert centre["VOffset"] == 250.0 and edge["VOffset"] == 225.0
    assert shape_box(values, SIZE) == shape_box(dict(values), SIZE)  # rien n'a été écrit


def test_la_fin_se_mesure_du_bord_droit() -> None:
    values = forme(UReference="end", UOffset=380.0)
    assert shown_offsets(values, SIZE, False)["UOffset"] == 330.0  # 600 - bord droit (270)
    assert shown_offsets(values, SIZE, True)["UOffset"] == 380.0


def test_milieu_montre_la_distance_du_centre_au_milieu_de_la_face() -> None:
    values = forme(UReference="center", UOffset=-40.0)
    for from_center in (False, True):
        assert shown_offsets(values, SIZE, from_center)["UOffset"] == -40.0


def test_forme_tournee_meme_valeurs_que_les_etiquettes() -> None:
    values = forme(ShapeRotation=30.0, UReference="end", UOffset=80.0)
    box = shape_box(values, SIZE)
    assert box is not None and box.turned
    for from_center in (False, True):
        shown = shown_offsets(values, SIZE, from_center)
        assert f"{shown['UOffset']:g}" == shown_by_label(values, DimKey.RIGHT, from_center)


def test_les_tailles_sont_celles_des_etiquettes_meme_tournee() -> None:
    editor = ShapeEditor(forme(ShapeRotation=30.0, ShapeLength=120.0), SIZE, lambda _v: None)
    assert editor.value(DimKey.SIZE_U) == 120.0
    assert editor.value(DimKey.SIZE_V) == editor.values["ShapeWidth"]


def test_sans_forme_le_champ_garde_son_role() -> None:
    values = forme(Family="slot")  # rainure : pas de forme posée
    assert shown_offsets(values, SIZE, True) == {}
    poste = Poste(values, True)
    assert poste.panel.value(0, 10.0) is None and poste.panel.text(0, "1/3") is None
    assert poste.panel.reference(0, Anchor.END) is None and poste.written == []


@pytest.mark.parametrize(("reference", "from_center"), CASES)
@pytest.mark.parametrize("axis", [0, 1])
@pytest.mark.parametrize("typed", [30.0, 0.0, 250.0])
def test_taper_dans_le_champ_est_taper_sur_l_etiquette(
    reference: str, from_center: bool, axis: int, typed: float
) -> None:
    values = forme(**{f"{'UV'[axis]}Reference": reference})
    label, panel = Poste(values, from_center), Poste(values, from_center)
    assert label.editor.type_value(KEYS[(reference, axis)], typed)
    assert panel.panel.value(axis, typed) is True
    assert label.result() == panel.result()
    assert label.editor.values == panel.editor.values  # point posé et cotes fixées compris
    assert panel.written[-1]["FixedDimensions"] == [f"{'UV'[axis]}Offset"]


@pytest.mark.parametrize(("reference", "from_center"), CASES)
@pytest.mark.parametrize("text", ["1/3", "50 %", "25%"])
def test_taper_une_part_dans_le_champ_est_la_taper_sur_l_etiquette(
    reference: str, from_center: bool, text: str
) -> None:
    values = forme(UReference=reference)
    label, panel = Poste(values, from_center), Poste(values, from_center)
    assert label.editor.type_text(KEYS[(reference, 0)], text)
    assert panel.panel.text(0, text) is True
    assert label.result() == panel.result() and label.plans  # même expression relative
    assert label.editor.values["ShapeAnchor"] == panel.editor.values["ShapeAnchor"]


def test_une_part_tapee_pour_milieu_est_comptee_depuis_le_debut() -> None:
    values = forme(UReference="center", UOffset=0.0)
    label, panel = Poste(values, True), Poste(values, True)
    assert label.editor.type_text(DimKey.LEFT, "1/3") and panel.panel.text(0, "1/3") is True
    assert label.result() == panel.result()
    assert panel.editor.values["UReference"] == "start"


@pytest.mark.parametrize(("reference", "from_center"), CASES)
def test_memes_refus_que_l_etiquette(reference: str, from_center: bool) -> None:
    values = forme(UReference=reference)
    label, panel = Poste(values, from_center), Poste(values, from_center)
    for typed in (-5.0, float("inf")):
        assert not label.editor.type_value(KEYS[(reference, 0)], typed)
        assert panel.panel.value(0, typed) is False
        assert label.editor.message == panel.editor.message != ""
    assert label.editor.type_text(KEYS[(reference, 0)], "150 %")
    assert panel.panel.text(0, "150 %") is True and label.editor.message == panel.editor.message
    assert panel.written == []


def test_milieu_tape_pose_le_centre_et_fixe_la_cote() -> None:
    poste = Poste(forme(UReference="center", UOffset=0.0), False)
    assert poste.panel.value(0, 40.0) is True
    done = poste.written[-1]
    assert done["UReference"] == "center" and done["UOffset"] == 40.0
    assert done["ShapeAnchor"] == "center" and done["FixedDimensions"] == ["UOffset"]
    box = shape_box(done, SIZE)
    assert box is not None and middle_offset(box, 0) == 40.0
    assert poste.plans == [("UOffset", None)]


@pytest.mark.parametrize("from_center", [False, True])
@pytest.mark.parametrize("before", ["start", "center", "end"])
@pytest.mark.parametrize("after", [Anchor.START, Anchor.CENTER, Anchor.END])
def test_changer_la_liste_choisit_l_etiquette_sans_deplacer_la_forme(
    from_center: bool, before: str, after: Anchor
) -> None:
    poste = Poste(forme(UReference=before, UOffset=200.0), from_center)
    start = shape_box(poste.editor.values, SIZE)
    assert start is not None
    if before == after.value:
        return
    assert poste.panel.reference(0, after) is True
    done = poste.written[-1]
    moved = shape_box(done, SIZE)
    assert moved is not None and moved.middle == start.middle and moved.size(0) == start.size(0)
    assert done["UReference"] == after.value
    assert done.get("FixedDimensions", []) == []  # un choix de liste ne fixe rien
    shown = shown_offsets(done, SIZE, from_center)["UOffset"]
    if after is Anchor.CENTER:
        assert shown == middle_offset(moved, 0)
    else:
        assert f"{shown:g}" == shown_by_label(done, KEYS[(after.value, 0)], from_center)


def test_la_liste_change_l_etiquette_definie_et_retire_l_expression() -> None:
    poste = Poste(forme(UReference="start"), False)
    assert poste.panel.reference(0, Anchor.END) is True
    assert poste.plans == [("UOffset", None)]
    assert reference_key(poste.editor.values, 0) is DimKey.RIGHT


def test_changer_la_case_change_les_valeurs_montrees_pas_la_forme() -> None:
    poste = Poste(forme(), True)
    before = dict(poste.editor.values)
    assert poste.panel.shown(before)["UOffset"] == 220.0
    poste.editor.set_from_center(False)
    assert poste.panel.shown(before)["UOffset"] == 170.0
    assert poste.editor.values == before and poste.written == []


@pytest.mark.parametrize("from_center", [False, True])
@pytest.mark.parametrize("reference", ["start", "end"])
def test_cadenas_du_panneau_et_de_l_etiquette_sont_le_meme(
    reference: str, from_center: bool
) -> None:
    poste = Poste(forme(UReference=reference), from_center)
    key = poste.panel.status_key(0)
    assert key is KEYS[(reference, 0)] and poste.editor.key_status(key) is Status.FREE
    assert poste.panel.value(0, 30.0) is True
    assert poste.editor.key_status(key) is Status.FIXED
    assert poste.panel.fix(1) is True and poste.editor.key_status(poste.panel.status_key(1))


def test_cadenas_ouvert_du_panneau_fixe_comme_celui_de_l_etiquette() -> None:
    label, panel = Poste(forme(UReference="end"), False), Poste(forme(UReference="end"), False)
    assert label.editor.fix_dimension(DimKey.RIGHT) and panel.panel.fix(0) is True
    assert label.result() == panel.result()
    assert panel.written[-1]["FixedDimensions"] == ["UOffset"]


def test_le_cadenas_du_champ_est_celui_de_la_cote_definie_pas_de_la_calculee() -> None:
    """Depuis le centre, début + fin = longueur : la fin fixée rend le début calculé ;
    le champ (référence « De la fin ») a le cadenas fermé de l'étiquette de droite."""
    values = forme(UReference="end", FixedDimensions=["UOffset"])
    poste = Poste(values, True)
    assert poste.editor.key_status(DimKey.LEFT) is Status.COMPUTED
    assert poste.editor.key_status(poste.panel.status_key(0)) is Status.FIXED
