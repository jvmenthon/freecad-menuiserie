# SPDX-License-Identifier: LGPL-2.1-or-later
"""Indicateur et vue 3D des cotes libres (lot C-c de l'issue #317, maquette A) : ligne d'état du
panneau, étiquettes grises des cotes libres, boîte de la forme à la couleur « entièrement
contraint » du Sketcher (préférence de FreeCAD, vert par défaut), clignotement."""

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
from freecad.menuiserie.core.machining.constraint import FREE_PROPERTY, Constraint
from tests.unit.aides_freecad import SHAPE_STUBS, Qt, imported_with_stubs, shape_handles_module
from tests.unit.aides_vue_forme import Dessus
from tests.unit.test_usinage_contour_edition import SIZE as CONTOUR_SIZE
from tests.unit.test_usinage_contour_edition import TopView, pentagon
from tests.unit.test_usinage_cotes_libres import SIZE, opening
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
    assert line.line_html(Constraint(("UOffset",))) == (
        '<a href="free">Sous-contraint : 1 cote libre</a>'
    )
    assert line.line_html(Constraint(("UOffset", "VOffset"))) == (
        '<a href="free">Sous-contraint : 2 cotes libres</a>'
    )
    assert "esquisse" in line.line_html(Constraint((), True))


def test_noms_lisibles_des_cotes(line: Any) -> None:
    assert line.dimension_text("UOffset") == "position sur la longueur"
    assert line.dimension_text("ShapeRotation") == "angle"
    assert line.dimension_text("ShapePoints[2].v") == "point 3 : largeur"
    assert line.dimension_text("Inconnue") == "Inconnue"


def test_etat_de_plusieurs_usinages_sans_doublon(line: Any) -> None:
    states = [Constraint(("UOffset",)), Constraint(("UOffset", "VOffset")), Constraint()]
    assert line.summed(states).free == ("UOffset", "VOffset")
    assert line.summed([Constraint(), Constraint((), True)]).sketch_loose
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


def test_etiquettes_des_cotes_libres(handles: Any) -> None:
    edit = editor(opening(**{FREE_PROPERTY: ["UOffset", "ShapeLength"]}))
    assert edit.free_keys() == {DimKey.LEFT, DimKey.RIGHT, DimKey.SIZE_U}
    layout = edit.layout(Dessus())
    assert layout is not None
    shown = handles.Shown(edit.free_keys())
    states = {
        key: handles.BadgeState.FREE if key in shown.free else handles.BadgeState.NORMAL
        for key, _dim in layout.dims
    }
    drawing = handles.shape_drawing(layout, Port(), shown)
    by_key = {
        key: badge.state for (key, _dim), badge in zip(layout.dims, drawing.badges, strict=True)
    }
    assert by_key == states and handles.BadgeState.FREE in by_key.values()


def test_cote_libre_allumee_pendant_le_clignotement(handles: Any) -> None:
    edit = editor(opening(**{FREE_PROPERTY: ["ShapeLength"]}))
    layout = edit.layout(Dessus())
    assert layout is not None
    lit = handles.shape_drawing(layout, Port(), handles.Shown(edit.free_keys(), True))
    assert handles.BadgeState.HOVER in {badge.state for badge in lit.badges}
    assert handles.BadgeState.FREE not in {badge.state for badge in lit.badges}


def test_sans_cote_libre_le_dessin_reste_orange(handles: Any) -> None:
    edit = editor()
    layout = edit.layout(Dessus())
    assert layout is not None
    drawing = handles.shape_drawing(layout, Port())
    assert {badge.state for badge in drawing.badges} == {handles.BadgeState.NORMAL}
    assert drawing.strokes[-2].color == handles.BOX_COLOR


def test_boite_a_la_couleur_du_sketcher_quand_tout_est_fixe(handles: Any) -> None:
    edit = editor()
    layout = edit.layout(Dessus())
    assert layout is not None
    drawing = handles.shape_drawing(layout, Port(), handles.Shown(box_color=GREEN))
    assert drawing.strokes[-2].color == GREEN


def test_l_etat_du_document_remplace_le_calcul(handles: Any) -> None:
    edit = editor(opening(**{FREE_PROPERTY: ["UOffset"]}))
    assert edit.constraint().free == ("UOffset",)
    edit.state = lambda: Constraint()  # une expression pilote la cote : elle n'est plus libre
    assert edit.constraint().fully and edit.free_keys() == frozenset()


# --- dessin du contour ------------------------------------------------------------------------


def test_points_libres_du_contour(contour_module: Any) -> None:
    edit = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)
    edit.free = ("ShapePoints[0].u", "ShapePoints[2].v")
    assert edit.free_axes() == {(0, 0), (2, 1)}
    assert not edit.constraint().fully
    layout = edit.layout()
    grey = contour_module.Shown(edit.free_axes())
    drawing = contour_module.contour_drawing(layout, Port(), grey)
    colors = [label.color for label in drawing.labels]
    assert colors.count(contour_module.GUIDE_COLOR) == 1  # le point actif (0) : sa cote u
    lit = contour_module.contour_drawing(
        layout, Port(), contour_module.Shown(edit.free_axes(), True)
    )
    assert [label.color for label in lit.labels].count(contour_module.ACTIVE_COLOR) == 1


def test_contour_entierement_contraint_a_la_couleur_du_sketcher(contour_module: Any) -> None:
    edit = ContourEditor(pentagon(), CONTOUR_SIZE, lambda _cut: None)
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
    assert not edit.constraint().fully and edit.constraint().count == 2
    edit.free = ()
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
