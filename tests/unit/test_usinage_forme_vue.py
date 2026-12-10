# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contrôleur de la forme dans la vue 3D (retour de jv du 2026-12-10, maquette D) : poignée du
centre, poignées des côtés, cotes de position depuis le centre ou le bord, cotes tapées."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
)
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


def lumiere(**values: Any) -> dict[str, Any]:
    """Lumière rectangulaire 100 x 50 posée par son centre à (220, 250) depuis le début."""
    base = default_values(Mode.CUT)
    base.update(UReference="start", UOffset=220.0, VReference="start", VOffset=250.0)
    base.update(values)
    return base


def editeur(values: dict[str, Any] | None = None) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []
    return ShapeEditor(values or lumiere(), SIZE, written.append), written


def test_boite_de_la_forme() -> None:
    box = shape_box(lumiere(), SIZE)
    assert box is not None
    assert box.centre == (220.0, 250.0) and box.extents == (600.0, 400.0)
    assert (box.edge(0, False), box.edge(0, True)) == (170.0, 270.0)
    assert box.sizes == ("ShapeLength", "ShapeWidth")


def test_cotes_depuis_le_centre_par_defaut() -> None:
    edit, _written = editeur()
    assert edit.from_center
    values = {key: edit.value(key) for key in DimKey}
    assert values[DimKey.LEFT] == 220.0 and values[DimKey.RIGHT] == 380.0
    assert values[DimKey.BOTTOM] == 250.0 and values[DimKey.TOP] == 150.0
    assert (values[DimKey.SIZE_U], values[DimKey.SIZE_V]) == (100.0, 50.0)


def test_cotes_depuis_le_bord_exterieur() -> None:
    edit, _written = editeur()
    edit.set_from_center(False)
    assert edit.value(DimKey.LEFT) == 170.0 and edit.value(DimKey.RIGHT) == 330.0
    assert edit.value(DimKey.BOTTOM) == 225.0 and edit.value(DimKey.TOP) == 125.0


def test_cote_de_reference_en_bleu() -> None:
    edit, _written = editeur(lumiere(VReference="end", VOffset=150.0))
    layout = edit.layout()
    assert layout is not None
    assert layout.references == {DimKey.LEFT, DimKey.TOP}


def test_glisser_le_centre_deplace_la_forme_au_millimetre() -> None:
    edit, written = editeur()
    vue = Dessus()
    assert edit.press(vue, (220.0, 250.0)) and edit.dragging
    assert edit.move(vue, (250.4, 180.6))
    assert edit.release()
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (250.0, 181.0)


def test_glisser_le_centre_aimante_au_milieu_de_la_piece() -> None:
    """jv, 2026-12-10 : « ajoute l'aimantation au centre de pièce » (8 pixels autour)."""
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (305.0, 194.0))
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (300.0, 200.0)
    edit.move(vue, (320.0, 194.0))  # trop loin en u : au millimètre
    assert (written[-1]["UOffset"], written[-1]["VOffset"]) == (320.0, 200.0)


def test_glisser_garde_la_reference_de_fin() -> None:
    edit, written = editeur(lumiere(UReference="end", UOffset=380.0))
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (250.0, 250.0))
    assert written[-1]["UReference"] == "end" and written[-1]["UOffset"] == 350.0


def test_glisser_un_cote_change_la_taille_le_cote_oppose_reste() -> None:
    edit, written = editeur()
    vue = Dessus()
    assert edit.press(vue, (270.0, 250.0))  # côté droit
    edit.move(vue, (320.0, 250.0))
    edit.release()
    values = written[-1]
    assert values["ShapeLength"] == pytest.approx(150.0)
    assert values["UOffset"] == pytest.approx(245.0)  # bord gauche toujours à 170
    box = shape_box(values, SIZE)
    assert box is not None and box.edge(0, False) == pytest.approx(170.0)


def test_echap_rend_la_forme() -> None:
    edit, written = editeur()
    vue = Dessus()
    edit.press(vue, (220.0, 250.0))
    edit.move(vue, (300.0, 250.0))
    assert edit.escape() and not edit.dragging
    assert written[-1]["UOffset"] == 220.0


def test_clic_sur_une_cote_ouvre_sa_saisie() -> None:
    edit, _written = editeur()
    asked: list[tuple[DimKey, float]] = []
    edit.edit = lambda key, value: asked.append((key, value))
    assert edit.press(Dessus(), (110.0, 250.0))  # milieu de la cote de gauche
    assert asked == [(DimKey.LEFT, 220.0)]


def test_cote_tapee_a_droite_mesure_depuis_la_fin() -> None:
    edit, written = editeur()
    assert edit.type_value(DimKey.RIGHT, 100.0)
    assert written[-1]["UReference"] == "end" and written[-1]["UOffset"] == 100.0


def test_cote_tapee_depuis_le_bord_de_la_forme() -> None:
    edit, written = editeur()
    edit.set_from_center(False)
    assert edit.type_value(DimKey.LEFT, 30.0)
    assert written[-1]["UOffset"] == 80.0  # bord gauche à 30, centre à 80
    assert edit.type_value(DimKey.TOP, 20.0)
    assert written[-1]["VReference"] == "end" and written[-1]["VOffset"] == 45.0


def test_taille_tapee_garde_le_centre() -> None:
    edit, written = editeur()
    assert edit.type_value(DimKey.SIZE_V, 80.0)
    assert written[-1]["ShapeWidth"] == pytest.approx(80.0)
    assert written[-1]["VOffset"] == 250.0


def test_rond_et_trou() -> None:
    edit, written = editeur(lumiere(ShapeKind="round", ShapeDiameter=40.0))
    assert edit.type_value(DimKey.SIZE_U, 60.0)
    assert written[-1]["ShapeDiameter"] == pytest.approx(60.0)
    trou = default_values(Mode.DRILL)
    box = shape_box(trou, SIZE)
    assert box is not None and box.sizes == ("Diameter", "Diameter")


def test_forme_tournee_sans_poignees_de_cote() -> None:
    edit, _written = editeur(lumiere(ShapeRotation=30.0))
    layout = edit.layout()
    assert layout is not None and layout.sides == ()
    assert not edit.type_value(DimKey.SIZE_U, 120.0)


def test_refus_garde_la_forme_et_le_message() -> None:
    def refuse(_values: dict[str, Any]) -> None:
        raise ValueError("hors de la pièce")

    edit = ShapeEditor(lumiere(), SIZE, refuse)
    assert not edit.type_value(DimKey.LEFT, 10.0)
    assert edit.message == "hors de la pièce" and edit.values["UOffset"] == 220.0


def test_sans_forme_posee() -> None:
    values = lumiere(Family="notch")
    assert shape_box(values, SIZE) is None
    edit, _written = editeur(values)
    assert edit.layout() is None and not edit.press(Dessus(), (0.0, 0.0))


def test_rond_et_trou_une_seule_cote_de_diametre() -> None:
    """jv, 2026-12-10 : « pour le rond et perçage pas besoin de deux cotes »."""
    for values in (lumiere(ShapeKind="round"), default_values(Mode.DRILL)):
        layout = editeur(values)[0].layout()
        assert layout is not None
        keys = dict(layout.dims)
        assert DimKey.SIZE_U in keys and DimKey.SIZE_V not in keys


def test_sur_un_chant_l_aimantation_reste_faible() -> None:
    """jv, 2026-12-10 : perçage sur un chant, aimantation trop forte. Sur une face de 22 mm,
    l'aimant n'agit qu'à 2,2 mm : la forme se pose à 6 mm du bord."""
    chant = {**default_values(Mode.DRILL), "Face": "Y+", "Diameter": 5.0}
    chant.update(UReference="start", UOffset=300.0, VReference="start", VOffset=11.0)
    edit, written = editeur(chant)
    vue = Dessus()
    centre = edit.box().centre  # type: ignore[union-attr]
    assert edit.press(vue, centre)
    edit.move(vue, (centre[0], 6.0))
    assert written[-1]["VOffset"] == 6.0
