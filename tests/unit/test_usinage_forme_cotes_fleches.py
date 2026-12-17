# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes de la forme avec flèches et traits à la couleur de l'axe, et clic sur une cote qui
marche dès l'ouverture (retours de jv du 2026-12-10) : ``gui.shape_handles`` importé avec FreeCAD
et PySide remplacés par des doublures."""

from __future__ import annotations

import math
import sys
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import DimKey, Mode, PartSize, ShapeEditor, default_values
from tests.unit.aides_freecad import Qt as _Qt
from tests.unit.aides_freecad import mouse_event, shape_handles, shape_handles_module
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)


@pytest.fixture(scope="module")
def handles_module() -> Iterator[Any]:
    with shape_handles_module() as module:
        yield module


class Port:
    """Face vue de dessus, 1 pixel par mm ; u porte la longueur (X), v la largeur (Y)."""

    axes = (0, 1)

    def to_global(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    @staticmethod
    def scale() -> float:
        return 1.0

    @staticmethod
    def mm(pixels: float) -> float:
        return pixels


def layout_of(**values: Any) -> Any:
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=100.0, VReference="center", VOffset=0.0)
    base.update(ShapeLength=50.0, ShapeWidth=20.0)
    base.update(values)
    layout = ShapeEditor(base, SIZE, lambda _v: None).layout(Dessus())
    assert layout is not None
    return layout


# --- Flèches ---------------------------------------------------------------------------------


def test_fleche_pleine_fine_pointe_sur_le_bout(handles_module: Any) -> None:
    left, tip, right = handles_module._arrow((0.0, 0.0), (100.0, 0.0), Port(), 1.0)
    assert tip == (0.0, 0.0)
    assert left[0] == right[0] == pytest.approx(handles_module.ARROW_PX)
    assert left[1] == pytest.approx(-right[1]) and abs(left[1]) == pytest.approx(
        handles_module.ARROW_HALF_PX
    )


def test_fleche_a_l_echelle_de_l_ecran(handles_module: Any) -> None:
    port = SimpleNamespace(mm=lambda pixels: pixels, scale=lambda: 1.5)
    left, tip, _right = handles_module._arrow((0.0, 0.0), (100.0, 0.0), port, 1.5)
    assert left[0] - tip[0] == pytest.approx(handles_module.ARROW_PX * 1.5)


def test_fleches_plus_petites_qu_avant(handles_module: Any) -> None:
    """jv (2026-12-14) : maquette A, « les flèches doivent être plus petites qu'avant » (10 px de
    long et 4 px de demi-base auparavant)."""
    assert handles_module.ARROW_PX < 10.0
    assert handles_module.ARROW_HALF_PX < 4.0


def test_fleche_de_longueur_nulle_ne_divise_pas_par_zero(handles_module: Any) -> None:
    assert handles_module._arrow((5.0, 5.0), (5.0, 5.0), Port(), 1.0) == ((5.0, 5.0),) * 3


def test_fleche_en_diagonale_garde_sa_longueur(handles_module: Any) -> None:
    left, tip, _right = handles_module._arrow((0.0, 0.0), (30.0, 40.0), Port(), 1.0)
    assert math.hypot(left[0] - tip[0], left[1] - tip[1]) == pytest.approx(
        math.hypot(handles_module.ARROW_PX, handles_module.ARROW_HALF_PX)
    )


# --- Traits d'une cote -----------------------------------------------------------------------


def test_cote_de_taille_a_une_ligne_et_deux_traits_de_rappel(handles_module: Any) -> None:
    layout = layout_of()
    dim = dict(layout.dims)[DimKey.SIZE_U]
    lines = handles_module._dimension_lines(DimKey.SIZE_U, dim, layout, Port(), 1.0)
    assert lines[0] == (dim.start, dim.end)
    assert len(lines) == 1 + 2 + (dim.at is not None)


def test_pointes_pleines_aux_deux_bouts_de_chaque_cote(handles_module: Any) -> None:
    layout = layout_of(Angle=30.0)
    solids = handles_module._dimension_heads(layout, Port())
    colors = handles_module.AXIS_COLORS
    assert {s.color for s in solids} == {colors[0], colors[1]}
    measured = [key for key, _dim in layout.dims if key is not DimKey.ANGLE]
    assert sum(len(s.faces) for s in solids) == 2 * len(measured)
    assert all(len(face) == 3 for s in solids for face in s.faces)


def test_dessin_avec_les_pointes(handles_module: Any) -> None:
    drawing = handles_module.shape_drawing(layout_of(), Port())
    assert drawing.solids == handles_module._dimension_heads(layout_of(), Port())


def test_cote_de_position_n_a_pas_de_trait_de_rappel(handles_module: Any) -> None:
    layout = layout_of()
    dim = dict(layout.dims)[DimKey.LEFT]
    lines = handles_module._dimension_lines(DimKey.LEFT, dim, layout, Port(), 1.0)
    assert len(lines) == 1 + (dim.at is not None)


# --- Couleurs et épaisseurs ------------------------------------------------------------------


def test_traits_a_la_couleur_de_l_axe_mesure(handles_module: Any) -> None:
    colors = handles_module.AXIS_COLORS
    strokes = handles_module._dimension_strokes(layout_of(), Port())
    assert {s.color for s in strokes} == {colors[0], colors[1]}
    for stroke in strokes:
        assert stroke.lines


def test_cote_de_reference_plus_epaisse_que_les_autres(handles_module: Any) -> None:
    layout = layout_of()  # UReference=start : la cote de gauche est la référence en u
    assert DimKey.LEFT in layout.references
    widths = {(s.color, s.width) for s in handles_module._dimension_strokes(layout, Port())}
    red = handles_module.AXIS_COLORS[0]
    assert (red, handles_module.REFERENCE_WIDTH) in widths
    assert (red, handles_module.LINE_WIDTH) in widths
    assert handles_module.REFERENCE_WIDTH > handles_module.LINE_WIDTH


def test_cote_d_angle_n_est_pas_tracee(handles_module: Any) -> None:
    layout = layout_of(Angle=30.0)
    assert any(key is DimKey.ANGLE for key, _dim in layout.dims)
    total = sum(len(s.lines) for s in handles_module._dimension_strokes(layout, Port()))
    without = [kd for kd in layout.dims if kd[0] is not DimKey.ANGLE]
    expected = sum(
        len(handles_module._dimension_lines(k, d, layout, Port(), 1.0)) for k, d in without
    )
    assert total == expected


def test_dessin_complet_contient_les_cotes_et_la_boite(handles_module: Any) -> None:
    drawing = handles_module.shape_drawing(layout_of(), Port())
    colors = [s.color for s in drawing.strokes]
    assert handles_module.BOX_COLOR in colors and handles_module.ROTATION_COLOR in colors
    assert handles_module.AXIS_COLORS[0] in colors


# --- Clic consommé : le relâchement est gardé -----------------------------------------------


def make_handles(handles_module: Any, *, consumes: bool, releases: bool = False) -> Any:
    return shape_handles(handles_module, SIZE, lambda _port, _at: consumes, releases=releases)


def mouse(kind: str, button: int = _Qt.LeftButton, modifiers: int = 0) -> Any:
    return mouse_event(kind, button, modifiers)


def send(shape: Any, event: Any) -> bool:
    at = (event.position().x(), event.position().y())
    return bool(shape._mouse(event.type(), event, object(), at))  # pylint: disable=protected-access


def test_relachement_d_un_clic_consomme_est_garde(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=True)
    assert send(shape, mouse(_Qt.MouseButtonPress)) is True
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is True


def test_double_clic_traite_comme_un_clic(handles_module: Any) -> None:
    """Un second clic rapide arrive en double-clic : il saisit l'étiquette comme un clic, au lieu
    de passer à la vue (qui refermait la saisie, retour de jv du 2026-12-10)."""
    shape = make_handles(handles_module, consumes=True)
    shape._port = object()  # pylint: disable=protected-access
    assert shape.handle(object(), mouse(_Qt.MouseButtonPress)) is True
    assert shape.handle(object(), mouse(_Qt.MouseButtonRelease)) is True
    assert shape.handle(object(), mouse(_Qt.MouseButtonDblClick)) is True
    assert shape.handle(object(), mouse(_Qt.MouseButtonRelease)) is True


def test_relachement_n_est_garde_qu_une_fois(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=True)
    send(shape, mouse(_Qt.MouseButtonPress))
    send(shape, mouse(_Qt.MouseButtonRelease))
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_relachement_d_un_clic_non_consomme_revient_a_la_vue(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=False)
    assert send(shape, mouse(_Qt.MouseButtonPress)) is False
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_clic_non_consomme_apres_un_clic_consomme_ne_garde_pas_le_relachement(
    handles_module: Any,
) -> None:
    shape = make_handles(handles_module, consumes=True)
    send(shape, mouse(_Qt.MouseButtonPress))
    shape.editor.press = lambda _port, _at: False
    send(shape, mouse(_Qt.MouseButtonRelease))
    send(shape, mouse(_Qt.MouseButtonPress))
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_relachement_d_un_glissement_est_consomme(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=False, releases=True)
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is True


def test_clic_droit_ou_avec_alt_n_est_pas_consomme(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=True)
    assert send(shape, mouse(_Qt.MouseButtonPress, _Qt.RightButton)) is False
    assert send(shape, mouse(_Qt.MouseButtonPress, modifiers=_Qt.AltModifier)) is False
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_clic_alt_apres_un_relachement_perdu_rend_son_relachement(handles_module: Any) -> None:
    """Revue sécurité : un relâchement perdu ne doit pas bloquer la navigation suivante."""
    shape = make_handles(handles_module, consumes=True)
    send(shape, mouse(_Qt.MouseButtonPress))  # relâchement jamais vu
    assert send(shape, mouse(_Qt.MouseButtonPress, modifiers=_Qt.AltModifier)) is False
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_annuler_oublie_le_clic_garde(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=True)
    shape.editor.escape = lambda: False
    send(shape, mouse(_Qt.MouseButtonPress))
    shape.cancel()
    assert send(shape, mouse(_Qt.MouseButtonRelease)) is False


def test_fleche_non_finie_sans_erreur(handles_module: Any) -> None:
    port = SimpleNamespace(mm=lambda pixels: pixels, scale=lambda: 1.0)
    tip = (float("nan"), 0.0)
    assert handles_module._arrow(tip, (1.0, 0.0), port, 1.0) == (tip, tip, tip)  # pylint: disable=protected-access


# --- Champ de saisie : focus différé ---------------------------------------------------------


def test_focus_differe_sans_champ_ne_fait_rien(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=False)
    shape._focus_field()  # pylint: disable=protected-access


def test_focus_differe_donne_le_focus_au_champ(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=False)
    shape._field = MagicMock()  # pylint: disable=protected-access
    shape._focus_field()  # pylint: disable=protected-access
    shape._field.setFocus.assert_called_once_with()  # pylint: disable=protected-access


def test_focus_differe_sur_champ_detruit_est_ignore(handles_module: Any) -> None:
    shape = make_handles(handles_module, consumes=False)
    field = MagicMock()
    field.setFocus.side_effect = RuntimeError("détruit")
    shape._field = field  # pylint: disable=protected-access
    shape._focus_field()  # pylint: disable=protected-access


def test_geste_dans_une_autre_vue_n_est_pas_pour_les_poignees(handles_module: Any) -> None:
    zone, autre = object(), object()
    port = SimpleNamespace(
        view=SimpleNamespace(graphicsView=lambda: SimpleNamespace(viewport=lambda: zone))
    )
    assert sys.modules[handles_module.FaceHandles.__module__].in_view(port, zone)
    assert not sys.modules[handles_module.FaceHandles.__module__].in_view(port, autre)
    assert sys.modules[handles_module.FaceHandles.__module__].in_view(
        object(), autre
    )  # vue inconnue : accepté


def test_cote_courte_pointes_au_dehors(handles_module: Any) -> None:
    """Une cote plus courte que ses deux pointes les porte au-dehors, sur la ligne prolongée :
    vu par le dessin de la forme (trait prolongé, pointes tournées vers le dehors)."""
    layout = layout_of(ShapeLength=8.0)
    dim = dict(layout.dims)[DimKey.SIZE_U]
    drawing = handles_module.shape_drawing(layout, Port())
    lines = [line for stroke in drawing.strokes for line in stroke.lines]
    assert (dim.start, (dim.start[0] - 12.0, dim.start[1])) in lines  # prolongée de 2 pointes
    assert (dim.end, (dim.end[0] + 12.0, dim.end[1])) in lines
    heads = [face for solid in drawing.solids for face in solid.faces]
    start_head = next(face for face in heads if face[1] == dim.start)
    end_head = next(face for face in heads if face[1] == dim.end)
    assert start_head[0][0] < dim.start[0] and start_head[2][0] < dim.start[0]
    assert end_head[0][0] > dim.end[0] and end_head[2][0] > dim.end[0]


def test_poignees_de_face_abstraites_et_forme_concrete(handles_module: Any) -> None:
    with pytest.raises(TypeError):
        handles_module.FaceHandles(MagicMock(), "noeud")
    assert make_handles(handles_module, consumes=False) is not None  # ShapeHandles : complète
