# SPDX-License-Identifier: LGPL-2.1-or-later
"""Série répartie entre deux marges, déplacée dans la vue 3D (retour de jv du 2026-12-10 :
« avec une série, le déplacement ne fonctionne que sur 1 axe »)."""

from __future__ import annotations

from typing import Any

from freecad.menuiserie.core.machining import DimKey, Mode, PartSize, ShapeEditor, default_values
from freecad.menuiserie.core.machining._shape_box import shape_box

SIZE = PartSize(600.0, 400.0, 18.0)


class Dessus:
    """Vue de dessus simulée : 1 pixel par mm, origine au coin (0, 0) de la face."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel

    def mm(self, pixels: float) -> float:
        return pixels


def serie(**values: Any) -> dict[str, Any]:
    """Trois lumières 100 x 50 réparties sur u (marges automatiques) : centres 125, 300, 475."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(SeriesKind="line", SeriesDirection="u", CountU=3, StepU=0.0)
    base.update(MarginStartU=0.0, MarginEndU=0.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any]) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values, SIZE, written.append), written


def test_la_boite_couvre_toute_la_serie() -> None:
    box = shape_box(serie(), SIZE)
    assert box is not None
    assert box.centre == (125.0, 250.0) and box.span == (350.0, 0.0)
    assert (box.edge(0, False), box.edge(0, True)) == (75.0, 525.0)
    assert box.size(0) == 100.0


def test_cotes_vont_au_premier_et_au_dernier_element() -> None:
    edit, _written = editeur(serie())
    assert edit.value(DimKey.LEFT) == 125.0 and edit.value(DimKey.RIGHT) == 125.0
    edit.set_from_center(False)
    assert edit.value(DimKey.LEFT) == 75.0 and edit.value(DimKey.RIGHT) == 75.0


def test_glisser_deplace_la_serie_sur_les_deux_axes() -> None:
    edit, written = editeur(serie())
    vue = Dessus()
    assert edit.press(vue, (125.0, 250.0))
    assert edit.move(vue, (145.0, 180.0))
    assert edit.release()
    last = written[-1]
    assert (last["MarginStartU"], last["MarginEndU"]) == (145.0, 105.0)
    assert last["VOffset"] == 180.0
    box = shape_box(last, SIZE)
    assert box is not None
    assert box.centre == (145.0, 180.0) and box.span == (350.0, 0.0)


def test_glisser_aimante_la_serie_au_milieu_et_contre_un_bord() -> None:
    edit, written = editeur(serie(MarginStartU=150.0, MarginEndU=100.0))
    vue = Dessus()
    edit.press(vue, (150.0, 250.0))
    edit.move(vue, (127.0, 250.0))  # série centrée : premier élément à 125
    assert (written[-1]["MarginStartU"], written[-1]["MarginEndU"]) == (125.0, 125.0)
    edit.move(vue, (53.0, 250.0))  # contre le bord du début
    assert written[-1]["MarginStartU"] == 50.0


def test_cote_de_fin_tapee_place_le_dernier_element() -> None:
    edit, written = editeur(serie())
    assert edit.type_value(DimKey.RIGHT, 100.0)
    assert (written[-1]["MarginStartU"], written[-1]["MarginEndU"]) == (150.0, 100.0)
    assert written[-1]["UReference"] == "start"


def test_serie_a_pas_fixe_se_place_par_sa_cote() -> None:
    edit, written = editeur(serie(StepU=150.0))
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (240.0, 250.0))
    assert written[-1]["UOffset"] == 240.0 and written[-1]["MarginStartU"] == 0.0
