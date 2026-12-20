# SPDX-License-Identifier: LGPL-2.1-or-later
"""Une cote tapée sur un bord garde ce bord (retour de jv du 2026-12-18, issue #317) : le bord de
la forme du côté de l'étiquette devient le point posé (``ShapeAnchor``), le décalage stocké est la
valeur tapée ; un changement de taille, la souris et les poignées restent cohérents."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
    fitted_on_face,
)
from freecad.menuiserie.core.machining._shape_anchor import centred, side_anchor
from freecad.menuiserie.core.machining._shape_box import shape_box
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(600.0, 400.0, 18.0)


def lumiere(**values: Any) -> dict[str, Any]:
    """Lumière 100 x 50 posée par son centre à (220, 250) depuis le début."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    edit = ShapeEditor(values or lumiere(), SIZE, written.append)
    return edit, written


def right_edge(values: dict[str, Any]) -> float:
    box = shape_box(values, SIZE)
    assert box is not None
    return box.edge(0, True)


def test_exemple_de_jv_le_cote_droit_reste_a_300() -> None:
    """Rectangle de 100 de large, cote de droite tapée à 300, largeur passée à 120."""
    edit, written = editeur(lumiere(UReference="start", UOffset=0.0, ShapeLength=100.0))
    edit.set_from_center(False)
    assert edit.type_value(DimKey.RIGHT, 300.0)
    assert written[-1]["ShapeAnchor"] == "u+" and written[-1]["UOffset"] == 300.0
    assert written[-1]["UReference"] == "end" and right_edge(written[-1]) == 300.0
    assert right_edge({**written[-1], "ShapeLength": 120.0}) == 300.0
    assert edit.type_value(DimKey.SIZE_U, 120.0)  # taille tapée sur l'étiquette : même bord
    assert right_edge(written[-1]) == 300.0 and written[-1]["ShapeLength"] == 120.0


def test_depuis_le_centre_l_axe_repasse_au_centre() -> None:
    edit, written = editeur()
    edit.set_from_center(False)
    assert edit.type_value(DimKey.LEFT, 30.0) and written[-1]["ShapeAnchor"] == "u-"
    edit.set_from_center(True)
    assert edit.type_value(DimKey.LEFT, 150.0)
    assert written[-1]["ShapeAnchor"] == "center" and written[-1]["UOffset"] == 150.0


def test_l_autre_axe_garde_son_point_et_sa_place() -> None:
    edit, written = editeur()
    edit.set_from_center(False)
    edit.type_value(DimKey.RIGHT, 40.0)
    box = shape_box(written[-1], SIZE)
    assert box is not None and box.edge(1, False) == 225.0 and box.edge(1, True) == 275.0
    assert written[-1]["VOffset"] == 250.0


def test_la_part_tapee_sur_un_bord_n_a_plus_de_constante() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    assert side_anchor(values, 0, True, False).value == "u+"  # type: ignore[union-attr]
    assert side_anchor(values, 1, False, False).value == "u+v-"  # type: ignore[union-attr]
    assert side_anchor(values, 0, False, True).value == "center"  # type: ignore[union-attr]


@pytest.mark.parametrize("kind", ["rectangle", "oblong", "triangle", "round"])
def test_chaque_forme_pose_son_bord(kind: str) -> None:
    values = lumiere(ShapeKind=kind, ShapeDiameter=60.0)
    anchor = side_anchor(values, 0, False, False)
    assert anchor is not None
    box = shape_box({**values, "ShapeAnchor": anchor.value}, SIZE)
    assert box is not None and box.low[0] == pytest.approx(0.0)


def test_pas_d_ancrage_pour_un_percage_une_forme_tournee_ni_une_origine_decalee() -> None:
    assert side_anchor(default_values(Mode.DRILL), 0, False, False) is None
    assert side_anchor(lumiere(ShapeRotation=30.0), 0, False, False) is None
    biais = lumiere(ShapeKind="triangle", ShapeApexOffset=-100.0, ShapeAnchor="origin")
    assert side_anchor(biais, 0, False, False) is None  # l'origine est au tiers de la boîte
    assert side_anchor(lumiere(ShapeKind="round", ShapeAnchor="origin"), 0, True, False) is not None
    assert centred(lumiere(ShapeRotation=30.0), 0) == lumiere(ShapeRotation=30.0)


def test_l_origine_d_un_rectangle_est_son_coin() -> None:
    values = lumiere(ShapeAnchor="origin")
    assert side_anchor(values, 0, True, False).value == "u+v-"  # type: ignore[union-attr]


def test_cote_tapee_sur_une_serie_repartie_garde_l_ancrage() -> None:
    values = lumiere(SeriesKind="line", SeriesDirection="u", CountU=3, StepU=0.0)
    edit, written = editeur(values)
    edit.set_from_center(False)
    edit.type_value(DimKey.LEFT, 30.0)
    assert written and written[-1]["ShapeAnchor"] == "center"


# --- cohérence de la boîte, des poignées et de la souris --------------------------------------


def test_le_centre_de_la_boite_n_est_plus_le_point_de_pose() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    box = shape_box(values, SIZE)
    assert box is not None and box.centre == (300.0, 250.0) and box.middle == (250.0, 250.0)
    assert (box.edge(0, False), box.edge(0, True)) == (200.0, 300.0)
    edit, _ = editeur(values)
    assert edit.value(DimKey.LEFT) == 250.0 and edit.value(DimKey.RIGHT) == 350.0  # centre
    edit.set_from_center(False)
    assert edit.value(DimKey.LEFT) == 200.0 and edit.value(DimKey.RIGHT) == 300.0


def test_poignee_du_centre_au_centre_de_la_boite_et_cote_de_droite_au_bord() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    edit, _ = editeur(values)
    layout = edit.layout(Dessus())
    assert layout is not None
    assert layout.centre == (250.0, 250.0) and layout.box == ((200.0, 225.0), (300.0, 275.0))
    assert dict(layout.sides)[DimKey.RIGHT] == (300.0, 250.0)


def test_glisser_le_centre_deplace_le_point_de_pose_du_meme_ecart() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    edit, written = editeur(values)
    vue = Dessus()
    assert edit.press(vue, (250.0, 250.0))
    edit.move(vue, (260.0, 250.0))
    edit.release()
    assert written[-1]["UOffset"] == 290.0  # le bord droit avance de 10 : 10 mm de moins de la fin


def test_tirer_le_cote_oppose_au_bord_fixe_ne_le_deplace_pas() -> None:
    fixed = {FIXED_PROPERTY: ["UOffset"]}
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+", **fixed)
    edit, written = editeur(values)
    vue = Dessus()
    assert DimKey.LEFT not in edit.locked_handles()
    assert DimKey.RIGHT in edit.locked_handles()  # tirer le bord fixé est bloqué
    assert edit.press(vue, (200.0, 250.0))
    edit.move(vue, (180.0, 250.0))
    edit.release()
    assert written[-1]["UOffset"] == 300.0 and written[-1]["ShapeLength"] == pytest.approx(120.0)
    assert right_edge(written[-1]) == 300.0
    assert not edit.press(vue, (300.0, 250.0)) and not edit.dragging


def test_tirer_le_cote_du_bord_libre_le_deplace_avec_son_point_de_pose() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    edit, written = editeur(values)
    vue = Dessus()
    assert edit.press(vue, (300.0, 250.0))
    edit.move(vue, (330.0, 250.0))
    assert right_edge(written[-1]) == 330.0 and written[-1]["ShapeLength"] == pytest.approx(130.0)
    assert written[-1]["UOffset"] == pytest.approx(270.0)


def test_une_forme_posee_par_son_bord_et_ramenee_au_milieu_est_centree() -> None:
    values = lumiere(UReference="start", UOffset=900.0, ShapeAnchor="u-")
    fitted = fitted_on_face(values, SIZE)
    assert fitted["ShapeAnchor"] == "center" and fitted["UOffset"] == 0.0
    box = shape_box(fitted, SIZE)
    assert box is not None and box.middle[0] == 300.0


def test_l_angle_tourne_autour_du_point_de_pose() -> None:
    values = lumiere(UReference="end", UOffset=300.0, ShapeAnchor="u+")
    edit, written = editeur(values)
    layout = edit.layout(Dessus())
    assert layout is not None and layout.stem is not None
    vue = Dessus()
    assert edit.press(vue, layout.stem[1])
    edit.move(vue, (layout.stem[1][0] + 40.0, layout.stem[1][1]))
    assert written and written[-1]["ShapeRotation"] != 0.0  # tourne autour du point de pose
    assert written[-1]["UOffset"] == 300.0 and written[-1]["ShapeAnchor"] == "u+"
