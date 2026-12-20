# SPDX-License-Identifier: LGPL-2.1-or-later
"""Quelle cote absorbe un changement (retour de jv du 2026-12-20 à 11 h 36, issue #317, ADR 0088) :
« si la cote de positionnement est fixée mais pas la taille, je dois pouvoir modifier la taille à la
souris ou la cote opposée ; toujours pouvoir modifier tant qu'au moins deux des dimensions d'un même
axe sont libres ». Règle pure (:meth:`AxisRule.pull`, :meth:`AxisRule.can_slide`), puis gestes du
contrôleur sur les deux axes, depuis le bord et depuis le centre."""

from __future__ import annotations

from typing import Any, NamedTuple

import pytest

from freecad.menuiserie.core.machining import DimKey, PartSize, ShapeEditor
from freecad.menuiserie.core.machining.axis_rule import AxisRule, Keep, Pull, Slot
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_cotes_fixees import opening

SIZE = PartSize(600.0, 400.0, 18.0)  # face Z+ : u = 600, v = 400
START, END, SIZE_SLOT = Slot.START, Slot.END, Slot.SIZE


def rule(*fixed: Slot, mutual: bool = False) -> AxisRule:
    return AxisRule(frozenset(fixed), True, mutual)


# --- la décision, pure ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fixed", "side", "on_pose", "expected"),
    [
        ((), START, (), Pull(Keep.EDGE)),  # rien de fixé : tout est libre
        ((), END, (), Pull(Keep.EDGE)),
        ((START,), END, (START,), Pull(Keep.POSE)),  # jv : début fixé, tirer la fin
        ((START,), START, (START,), None),  # tirer le début bougerait le début fixé
        ((END,), START, (END,), Pull(Keep.POSE)),
        ((END,), END, (END,), None),
        ((SIZE_SLOT,), START, (), None),  # taille fixée : un côté changerait la taille
        ((SIZE_SLOT,), END, (), None),
        ((START, END), START, (START,), None),  # deux fixées : la taille est calculée
        ((START, SIZE_SLOT), END, (START,), None),  # la fin est calculée
        ((END, SIZE_SLOT), START, (END,), None),
        ((START,), END, (), None),  # point de pose ailleurs que sur le bord fixé : refusé
    ],
)
def test_cote_tiree_depuis_le_bord(
    fixed: tuple[Slot, ...], side: Slot, on_pose: tuple[Slot, ...], expected: Pull | None
) -> None:
    assert rule(*fixed).pull(side, on_pose) == expected
    if expected is not None:
        assert expected.absorbed_by is Slot.SIZE


@pytest.mark.parametrize(
    ("fixed", "side", "on_pose", "expected"),
    [
        ((), START, (), Pull(Keep.EDGE)),
        ((START,), START, (), Pull(Keep.POSE)),  # centre fixé : la taille change autour de lui
        ((END,), END, (), Pull(Keep.POSE)),
        ((START,), END, (START,), Pull(Keep.POSE)),  # posée par un bord fixé : l'autre se tire
        ((START,), START, (START,), None),
        ((START, SIZE_SLOT), START, (), None),  # taille fixée : côtés bloqués
        ((SIZE_SLOT,), END, (), None),
    ],
)
def test_cote_tiree_depuis_le_centre(
    fixed: tuple[Slot, ...], side: Slot, on_pose: tuple[Slot, ...], expected: Pull | None
) -> None:
    assert rule(*fixed, mutual=True).pull(side, on_pose) == expected


@pytest.mark.parametrize("mutual", [False, True])
def test_la_taille_et_une_forme_sans_taille(mutual: bool) -> None:
    assert rule(mutual=mutual).pull(SIZE_SLOT) is None  # la taille n'est pas un côté
    assert AxisRule(frozenset({START}), False, True).pull(END) == Pull(Keep.POSE)  # perçage


@pytest.mark.parametrize("mutual", [False, True])
@pytest.mark.parametrize(
    ("fixed", "slides"),
    [
        ((), True),
        ((SIZE_SLOT,), True),  # la taille reste, début et fin changent
        ((START,), False),
        ((END,), False),
        ((START, END), False),
        ((START, SIZE_SLOT), False),
    ],
)
def test_forme_glissee(mutual: bool, fixed: tuple[Slot, ...], slides: bool) -> None:
    assert rule(*fixed, mutual=mutual).can_slide() is slides


# --- les gestes, sur les deux axes ------------------------------------------------------------


class Axis(NamedTuple):
    offset: str
    size: str
    low: DimKey
    high: DimKey
    anchors: tuple[str, str]  # point posé : bord du début, bord de la fin
    reference: str
    cross: str  # propriété de position de l'autre axe


AXES = {
    "u": Axis("UOffset", "ShapeLength", DimKey.LEFT, DimKey.RIGHT, ("u-", "u+"), "UReference", "V"),
    "v": Axis("VOffset", "ShapeWidth", DimKey.BOTTOM, DimKey.TOP, ("v-", "v+"), "VReference", "U"),
}


def shape(axis: str, anchor: int | None, fixed: list[str], **extra: Any) -> dict[str, Any]:
    """Forme de 100 sur 50 ; ``anchor`` : 0 posée par le bord du début à 100, 1 par le bord de la
    fin à 100 de la fin (``None`` : par son centre à 300)."""
    names = AXES[axis]
    values = opening(**{FIXED_PROPERTY: fixed, **extra})
    if anchor is None:
        return {**values, names.offset: 300.0}
    edge = {names.reference: "start" if anchor == 0 else "end", names.offset: 100.0}
    return {**values, **edge, "ShapeAnchor": names.anchors[anchor]}


def editor(values: dict[str, Any], from_center: bool) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    edit = ShapeEditor(values, SIZE, written.append)
    edit.set_from_center(from_center)
    return edit, written


def handle(edit: ShapeEditor, key: DimKey | None) -> tuple[float, float]:
    layout = edit.layout(Dessus())
    assert layout is not None
    return layout.centre if key is None else dict(layout.sides)[key]


def drag(edit: ShapeEditor, key: DimKey | None, to: tuple[float, float]) -> bool:
    """Glisse la poignée ``key`` en ``to`` ; faux si elle n'est pas saisie."""
    vue = Dessus()
    if not edit.press(vue, handle(edit, key)):
        return False
    edit.move(vue, to)
    edit.release()
    return True


def target(axis: str, at: float) -> tuple[float, float]:
    return (at, 200.0) if axis == "u" else (300.0, at)


@pytest.mark.parametrize("axis", ["u", "v"])
def test_position_fixee_la_souris_change_la_taille(axis: str) -> None:
    """L'exemple de jv : début fixé, taille et fin libres."""
    names = AXES[axis]
    edit, written = editor(shape(axis, 0, [names.offset]), False)
    assert names.high not in edit.locked_handles() and names.low in edit.locked_handles()
    assert drag(edit, names.high, target(axis, 260.0))
    assert written[-1][names.offset] == 100.0 and written[-1][names.reference] == "start"
    assert written[-1][names.size] == pytest.approx(160.0)  # le bord du début reste à 100
    assert not drag(edit, names.low, target(axis, 40.0))  # tirer le début bougerait le début fixé


@pytest.mark.parametrize("axis", ["u", "v"])
def test_position_fixee_la_cote_opposee_change_la_taille(axis: str) -> None:
    names = AXES[axis]
    edit, written = editor(shape(axis, 0, [names.offset]), False)
    assert edit.type_value(names.high, 50.0)  # fin tapée : début et fin fixés
    assert written[-1][names.offset] == 100.0
    assert written[-1][names.size] == pytest.approx(450.0 if axis == "u" else 250.0)
    assert {names.low, names.high} <= edit.locked_handles()  # la taille est calculée


@pytest.mark.parametrize("axis", ["u", "v"])
def test_fin_fixee_la_souris_tire_le_debut(axis: str) -> None:
    names = AXES[axis]
    edit, written = editor(shape(axis, 1, [names.offset]), False)
    assert names.low not in edit.locked_handles() and names.high in edit.locked_handles()
    extent = 600.0 if axis == "u" else 400.0
    assert drag(edit, names.low, target(axis, 40.0))
    assert written[-1][names.offset] == 100.0 and written[-1][names.reference] == "end"
    assert written[-1][names.size] == pytest.approx(extent - 100.0 - 40.0)


@pytest.mark.parametrize("axis", ["u", "v"])
@pytest.mark.parametrize("from_center", [False, True])
def test_taille_fixee_la_forme_glisse_les_cotes_sont_bloquees(axis: str, from_center: bool) -> None:
    names = AXES[axis]
    edit, written = editor(shape(axis, None, [names.size]), from_center)
    assert {names.low, names.high} <= edit.locked_handles()
    assert not drag(edit, names.high, target(axis, 400.0))
    assert drag(edit, None, target(axis, 350.0))  # le centre glisse
    assert written[-1][names.offset] == pytest.approx(350.0)
    assert written[-1][names.size] == opening()[names.size]


@pytest.mark.parametrize("axis", ["u", "v"])
@pytest.mark.parametrize("from_center", [False, True])
def test_rien_de_fixe_tout_est_libre(axis: str, from_center: bool) -> None:
    names = AXES[axis]
    edit, written = editor(shape(axis, None, []), from_center)
    assert not {names.low, names.high} & edit.locked_handles()
    assert drag(edit, names.high, target(axis, 400.0))
    assert written[-1][names.size] != opening()[names.size]


@pytest.mark.parametrize("axis", ["u", "v"])
def test_depuis_le_centre_le_centre_fixe_la_taille_change_autour_de_lui(axis: str) -> None:
    names = AXES[axis]
    edit, written = editor(shape(axis, None, [names.offset]), True)
    assert not {names.low, names.high} & edit.locked_handles()
    assert drag(edit, names.high, target(axis, 400.0))  # centre en 300, côté de fin en 400
    assert written[-1][names.offset] == 300.0
    assert written[-1][names.size] == pytest.approx(200.0)  # symétrique : 200 à 400
    assert drag(edit, names.low, target(axis, 280.0))
    assert written[-1][names.offset] == 300.0
    assert written[-1][names.size] == pytest.approx(40.0)
    assert drag(edit, None, (350.0, 350.0))  # l'autre axe glisse, celui-ci reste centré
    assert written[-1][names.offset] == 300.0


@pytest.mark.parametrize("axis", ["u", "v"])
def test_deux_fixees_la_troisieme_est_calculee_rien_ne_se_tire(axis: str) -> None:
    names = AXES[axis]
    edit, _written = editor(shape(axis, 0, [names.offset]), False)
    assert edit.type_value(names.high, 50.0)
    assert {names.low, names.high} <= edit.locked_handles()
    assert not drag(edit, names.high, target(axis, 300.0))
    assert not drag(edit, names.low, target(axis, 30.0))
