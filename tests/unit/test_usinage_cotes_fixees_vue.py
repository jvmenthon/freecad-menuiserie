# SPDX-License-Identifier: LGPL-2.1-or-later
"""Indicateur et vue 3D des cotes fixées et libres (lot C-c de l'issue #317, maquettes A et C) :
ligne d'état du panneau, cadenas des cotes fixées, étiquettes grises des cotes libres, poignées
grisées, boîte de la forme à la couleur « entièrement contraint » du Sketcher (préférence de
FreeCAD, vert par défaut), clignotement."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import (
    ContourEditor,
    DimKey,
    ShapeEditor,
)
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY, Constraint, point_name
from tests.unit.aides_freecad import SHAPE_STUBS, Qt, imported_with_stubs, shape_handles_module
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import TopView, pentagon
from tests.unit.test_usinage_cotes_fixees import SIZE, opening
from tests.unit.test_usinage_forme_cotes_fleches import Port

GREEN = (0.0, 1.0, 0.0)


class RichQt(Qt):
    """Constantes Qt, plus le format de texte des étiquettes."""

    TextFormat = SimpleNamespace(RichText="rich")


def stubs() -> dict[str, Any]:
    found: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    found["FreeCAD"].Qt.translate = lambda _context, text: text
    found["PySide"].QtCore.Qt = RichQt
    found["PySide"].QtCore.QEvent = RichQt
    return found


@pytest.fixture(scope="module")
def handles() -> Iterator[Any]:
    with shape_handles_module() as module:
        yield module


@pytest.fixture
def line() -> Iterator[Any]:
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.constraint_line", stubs()) as m:
        yield m


@pytest.fixture
def contour_module() -> Iterator[Any]:
    with imported_with_stubs("freecad.menuiserie.gui.contour_handles", stubs()) as module:
        yield module


# --- ligne d'état -----------------------------------------------------------------------------


def test_texte_de_la_ligne(line: Any) -> None:
    assert line.line_html(Constraint()) == "Entièrement contraint"
    assert line.line_html(Constraint(("UOffset",), ("VOffset",))) == (
        '<a href="free">Sous-contraint : 1 cote libre</a>'
    )
    assert line.line_html(Constraint(("UOffset", "VOffset"))) == (
        '<a href="free">Sous-contraint : 2 cotes libres</a>'
    )
    assert "esquisse" in line.line_html(Constraint((), (), True))


def test_noms_lisibles_des_cotes(line: Any) -> None:
    assert line.dimension_text("UOffset") == "position sur la longueur"
    assert line.dimension_text("ShapeRotation") == "angle"
    assert line.dimension_text("ShapePoints[2].v") == "point 3 : largeur"
    assert line.dimension_text("Inconnue") == "Inconnue"


def test_etat_de_plusieurs_usinages_sans_doublon(line: Any) -> None:
    states = [Constraint(("UOffset",)), Constraint(("UOffset", "VOffset"), ("ShapeWidth",))]
    assert line.summed(states).free == ("UOffset", "VOffset")
    assert line.summed(states).fixed == ("ShapeWidth",)
    assert line.summed([Constraint(), Constraint((), (), True)]).sketch_loose
    calculees = [Constraint(computed=("ShapeLength",)), Constraint(computed=("ShapeLength",))]
    assert line.summed(calculees).computed == ("ShapeLength",)  # cadenas gris du panneau
    assert line.summed([]).fully


def test_la_ligne_est_posee_en_tete_et_son_lien_fait_clignoter(line: Any) -> None:
    layout, called = MagicMock(), []
    shown = line.ConstraintLine(layout, lambda: called.append(True))
    layout.insertWidget.assert_called_once_with(0, shown.label)
    shown.show(Constraint(("UOffset", "VOffset")))
    shown.label.setText.assert_called_with('<a href="free">Sous-contraint : 2 cotes libres</a>')
    tip = shown.label.setToolTip.call_args.args[0]
    assert "position sur la longueur" in tip and "position sur la largeur" in tip
    shown._clicked()  # pylint: disable=protected-access
    assert called == [True]
    shown.show(Constraint())
    shown.label.setText.assert_called_with("Entièrement contraint")


# --- couleur du Sketcher ----------------------------------------------------------------------


def style_with(value: Any) -> Any:
    found = stubs()
    if isinstance(value, Exception):
        found["FreeCAD"].ParamGet.side_effect = value
    else:
        found["FreeCAD"].ParamGet.return_value.GetUnsigned.return_value = value
    return imported_with_stubs("freecad.menuiserie.gui.constraint_style", found)


def test_couleur_lue_dans_les_preferences_du_sketcher() -> None:
    with style_with(0x336699FF) as style:
        assert style.fully_constrained_color() == pytest.approx((0.2, 0.4, 0.6))
        style.App.ParamGet.assert_called_with("User parameter:BaseApp/Preferences/View")
        key = style.App.ParamGet.return_value.GetUnsigned.call_args.args[0]
        assert key == "FullyConstrainedColor"


@pytest.mark.parametrize("value", [-5, 2**40, RuntimeError("préférences illisibles")])
def test_couleur_illisible_repli_vert(value: Any) -> None:
    with style_with(value) as style:
        assert style.fully_constrained_color() == GREEN


# --- dessin de la forme -----------------------------------------------------------------------


def editor(values: dict[str, Any] | None = None) -> ShapeEditor:
    return ShapeEditor(values or opening(), SIZE, lambda _values: None)


def states_of(handles: Any, edit: ShapeEditor, lit: bool = False) -> dict[DimKey, Any]:
    layout = edit.layout(Dessus())
    assert layout is not None
    shown = handles.Shown(
        edit.free_keys(),
        edit.fixed_keys(),
        edit.locked_handles(),
        lit,
        computed=edit.computed_keys(),
    )
    drawing = handles.shape_drawing(layout, Port(), shown)
    return {
        key: badge.state for (key, _dim), badge in zip(layout.dims, drawing.badges, strict=True)
    }


def test_etiquettes_des_cotes_fixees_et_libres(handles: Any) -> None:
    edit = editor(opening(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]}))
    states = states_of(handles, edit)
    badge = handles.BadgeState

    def of(state: Any) -> set[DimKey]:
        return {key for key, found in states.items() if found is state}

    assert of(badge.FIXED) == {DimKey.LEFT, DimKey.SIZE_U}  # cadenas fermé
    assert of(badge.COMPUTED) == {DimKey.RIGHT}  # début et taille fixés : la fin est calculée
    assert of(badge.OPEN) == {DimKey.TOP, DimKey.BOTTOM, DimKey.SIZE_V}  # cadenas ouvert
    assert of(badge.NORMAL) == {DimKey.ANGLE}  # l'angle 0° jamais tapé ne compte pas


def test_un_usinage_neuf_n_a_que_des_cotes_libres(handles: Any) -> None:
    states = states_of(handles, editor())
    states.pop(DimKey.ANGLE)  # l'angle 0° jamais tapé ne compte pas : ni libre ni fixé
    assert set(states.values()) == {handles.BadgeState.OPEN}  # cadenas ouverts : on peut les fixer


def test_cote_libre_allumee_pendant_le_clignotement(handles: Any) -> None:
    edit = editor(opening(**{FIXED_PROPERTY: ["ShapeLength"]}))
    lit = states_of(handles, edit, True)
    assert lit[DimKey.SIZE_V] is handles.BadgeState.OPEN_HOVER
    assert lit[DimKey.SIZE_U] is handles.BadgeState.FIXED  # un cadenas ne clignote pas


def test_poignees_grisees_dans_le_dessin(handles: Any) -> None:
    edit = editor(opening(**{FIXED_PROPERTY: ["ShapeLength", "UOffset", "VOffset"]}))
    layout = edit.layout(Dessus())
    assert layout is not None
    drawing = handles.shape_drawing(
        layout, Port(), handles.Shown(edit.free_keys(), edit.fixed_keys(), edit.locked_handles())
    )
    grey = handles.LOCKED_COLOR
    held = [dots for dots in drawing.dots if dots.color == grey]
    # centre, puis les deux côtés de u (taille fixée) ; ceux de v grandissent autour du centre fixé
    assert [len(dots.points) for dots in held] == [1, 2]


def test_sans_cote_fixee_aucune_poignee_grisee(handles: Any) -> None:
    edit = editor()
    layout = edit.layout(Dessus())
    assert layout is not None
    drawing = handles.shape_drawing(
        layout, Port(), handles.Shown(edit.free_keys(), edit.fixed_keys(), edit.locked_handles())
    )
    assert all(not dots.points for dots in drawing.dots if dots.color == handles.LOCKED_COLOR)


def test_boite_orange_sans_cote_fixee_puis_couleur_du_sketcher(handles: Any) -> None:
    edit = editor()
    layout = edit.layout(Dessus())
    assert layout is not None
    assert handles.shape_drawing(layout, Port()).strokes[-2].color == handles.BOX_COLOR
    drawing = handles.shape_drawing(layout, Port(), handles.Shown(box_color=GREEN))
    assert drawing.strokes[-2].color == GREEN


def test_l_etat_du_document_remplace_le_calcul(handles: Any) -> None:
    edit = editor(opening(**{FIXED_PROPERTY: ["UOffset"]}))
    assert edit.constraint().fixed == ("UOffset",)
    edit.state = lambda: Constraint(("UOffset",), ())  # l'expression a été retirée
    assert edit.fixed_keys() == frozenset() and DimKey.LEFT in edit.free_keys()


def test_largeur_et_zone_du_cadenas_des_etiquettes(handles: Any) -> None:
    edit = editor(opening(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]}))  # la fin est calculée
    layout = edit.layout(Dessus())
    assert layout is not None

    class FacePort(Port):
        @staticmethod
        def to_screen(at: tuple[float, float]) -> tuple[float, float]:
            return at

        @staticmethod
        def to_plane(pixel: tuple[float, float]) -> tuple[float, float]:
            return pixel

    port = FacePort()
    shape = handles.ShapeHandles(edit, MagicMock(), SIZE)
    shape._port = port  # pylint: disable=protected-access
    shape.drawing(port)
    plain = shape._label_size(DimKey.RIGHT, "50")  # pylint: disable=protected-access
    wide = shape._label_size(DimKey.LEFT, "50")  # pylint: disable=protected-access
    assert wide[0] == plain[0]  # calculée : son cadenas fermé l'élargit comme la fixée
    start, end = shape._lock_span(DimKey.LEFT, "50")  # pylint: disable=protected-access
    assert end - start == 16.0 and -wide[0] / 2 < start < end < wide[0] / 2


# --- dessin du contour ------------------------------------------------------------------------


def test_points_fixes_du_contour(contour_module: Any) -> None:
    edit = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)
    edit.fixed = (point_name(0, 0), point_name(2, 1), point_name(2, 0))
    assert edit.fixed_axes() == {(0, 0), (2, 1), (2, 0)} and edit.free_axes() >= {(0, 1)}
    assert not edit.constraint().fully
    layout = edit.layout()
    shown = contour_module.Shown(edit.free_axes(), edit.fixed_axes())
    drawing = contour_module.contour_drawing(layout, Port(), shown)
    states = [badge.state for badge in drawing.badges]  # cotes u et v du point actif (0)
    handles = contour_module.BadgeState
    assert states == [handles.FIXED, handles.OPEN]
    grey = [dots for dots in drawing.dots if dots.color == contour_module.LOCKED_COLOR]
    assert len(grey[0].points) == 1  # le point 2 : u et v fixés
    lit = contour_module.contour_drawing(
        layout, Port(), contour_module.Shown(edit.free_axes(), edit.fixed_axes(), True)
    )
    assert [badge.state for badge in lit.badges] == [handles.FIXED, handles.OPEN_HOVER]


def test_contour_entierement_contraint_a_la_couleur_du_sketcher(contour_module: Any) -> None:
    edit = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)
    edit.fixed = tuple(
        name for rank in range(5) for name in (point_name(rank, 0), point_name(rank, 1))
    )
    assert edit.constraint().fully and edit.free_axes() == frozenset()
    drawing = contour_module.contour_drawing(
        edit.layout(), Port(), contour_module.Shown(outline=GREEN)
    )
    assert drawing.strokes[-1].color == GREEN


def test_geste_libre_puis_tout_fixe() -> None:
    edit, vue = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None), TopView()
    edit.press(vue, vue.to_screen((600.0, 0.0)))
    edit.move(vue, vue.to_screen((560.0, 30.0)))
    edit.release()
    assert not edit.constraint().fully and edit.constraint().count == 10
    edit.fixed = tuple(
        name for rank in range(5) for name in (point_name(rank, 0), point_name(rank, 1))
    )
    assert edit.constraint().fully


# --- clignotement -----------------------------------------------------------------------------


def test_clignotement_allume_puis_eteint(handles: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    monkeypatch.setattr(handles.QtCore.QTimer, "singleShot", lambda _ms, call: calls.append(call))
    faces = handles.FaceHandles
    seen: list[bool] = []
    face = handles.ShapeHandles(editor(), MagicMock(), SIZE)
    monkeypatch.setattr(faces, "refresh", lambda self: seen.append(self.lit))
    face.flash(2)
    assert face.lit and seen == [True]
    calls.pop(0)()  # première extinction
    assert not face.lit and seen == [True, False]
    calls.pop(0)()  # second allumage
    assert face.lit
    calls.pop(0)()  # extinction finale : plus de minuterie
    assert not face.lit and not calls


def test_forme_tournee_traits_de_rappel_jusqu_aux_cotes_de_taille(handles: Any) -> None:
    """Une forme tournée : les traits de rappel vont des bouts de ses côtés à ceux des lignes de
    cote (retour de jv du 2026-12-18), pas de la boîte de la face."""
    edit = editor(opening(ShapeRotation=90.0))
    layout = edit.layout(Dessus())
    assert layout is not None and {key for key, _a, _b in layout.feet} == {
        DimKey.SIZE_U,
        DimKey.SIZE_V,
    }
    drawing = handles.shape_drawing(layout, Port(), handles.Shown())
    lines = [line for stroke in drawing.strokes for line in stroke.lines]
    dims = dict(layout.dims)
    for key, foot_start, foot_end in layout.feet:
        assert (foot_start, dims[key].start) in lines and (foot_end, dims[key].end) in lines
