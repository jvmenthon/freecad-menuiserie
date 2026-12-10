# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compléments de la revue testeur (jalon découpes et perçages, ADR 0083) dans un vrai document :
perçage débouchant sur un chant et sur un bout, série de 1 000 trous, pièce « en bois » dessinée
(ShapedPart) usinée, annuler / rétablir de chaque commande (modifier, supprimer, empreinte)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from tests.etat_objets import objet_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = pytest.importorskip("freecad.menuiserie.api")

LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
HOLE_10 = api.Drilling(params=api.HoleParams(diameter=10.0))
CYLINDER_10 = math.pi * 25.0


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    machined = machined_of(blank)
    return BOARD_VOLUME - float(machined.Shape.Volume) if machined is not None else 0.0


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


# --- débouchant sur un chant ou un bout ------------------------------------------------------


@pytest.mark.parametrize(
    ("face", "reach"),
    [(api.Face.Y_POS, WIDTH), (api.Face.Y_NEG, WIDTH), (api.Face.X_POS, LENGTH)],
)
def test_percage_debouchant_sur_un_chant_ou_un_bout(
    document: Any, board: Any, face: Any, reach: float
) -> None:
    """Profondeur 0 : le trou traverse toute la pièce dans le sens de la face (largeur pour un
    chant, longueur pour un bout) ; il ne reste ni fût borgne ni pointe."""
    blank = board(document)
    where = api.Drilling(
        face=face,
        u=api.Anchored(api.Anchor.START, 100.0),
        v=api.Anchored(api.Anchor.START, THICKNESS / 2),
        params=api.HoleParams(diameter=8.0),
    )
    api.make_drilling(blank, where)
    machined = machined_of(blank)
    assert machined.Shape.isValid() and len(machined.Shape.Solids) == 1
    assert removed(blank) == pytest.approx(math.pi * 16.0 * reach, rel=1e-6)
    assert not_broken(document)


# --- série de 1 000 éléments ----------------------------------------------------------------


def test_serie_de_mille_trous_en_grille(document: Any, board: Any) -> None:
    """Borne du § 10 : 40 x 25 trous de 3 mm au pas de 5 mm dans une pièce de 800 x 200."""
    blank = board(document)
    series = api.Series(
        api.SeriesKind.GRID, api.SeriesDirection.U, api.Spacing(40, 5.0), api.Spacing(25, 5.0)
    )
    start = api.Anchored(api.Anchor.START, 20.0)
    drilling = api.make_drilling(
        blank, api.Drilling(u=start, v=start, params=api.HoleParams(diameter=3.0), series=series)
    )
    assert (drilling.CountU, drilling.CountV) == (40, 25)
    assert removed(blank) == pytest.approx(1000 * math.pi * 2.25 * THICKNESS, rel=1e-5)
    assert machined_of(blank).Shape.isValid()
    assert not_broken(document)


def test_serie_de_mille_et_un_trous_refusee_avant_toute_creation(document: Any, board: Any) -> None:
    blank = board(document)
    count = len(document.Objects)
    with pytest.raises(ValueError, match="1000"):
        series = api.Spacing(1001, 3.0)
        api.make_drilling(blank, api.Drilling(series=api.Series(api.SeriesKind.LINE, u=series)))
    assert len(document.Objects) == count and machined_of(blank) is None


# --- pièce en bois dessinée (ShapedPart) ------------------------------------------------------


def shaped_rod(document: Any) -> Any:
    """Cylindre de rayon 40 et de 300 mm de haut, importé comme pièce en bois dessinée."""
    cylinder = document.addObject("Part::Cylinder", "Tige")
    cylinder.Radius, cylinder.Height = 40.0, 300.0
    document.recompute()
    return api.make_shaped_part(cylinder, mark="R")


def test_percer_une_piece_en_bois_dessinee(document: Any) -> None:
    rod = shaped_rod(document)
    before = float(rod.Shape.Volume)
    drilling = api.make_drilling(rod, api.Drilling(params=api.HoleParams(diameter=10.0)))
    machined = machined_of(rod)
    assert machined is not None and machined.Machinings == [drilling]
    assert machined.Shape.isValid() and len(machined.Shape.Solids) == 1
    assert 0.0 < before - machined.Shape.Volume <= CYLINDER_10 * 300.0 * (1 + 1e-6)
    assert not rod.Visibility
    assert not_broken(document)


def test_piece_en_bois_dessinee_usinee_survit_a_la_reouverture(document: Any, rouvrir: Any) -> None:
    rod = shaped_rod(document)
    api.make_drilling(rod, api.Drilling(params=api.HoleParams(diameter=10.0)))
    machined = machined_of(rod)
    name, volume = machined.Name, float(machined.Shape.Volume)
    doc = rouvrir(document)
    doc.recompute()
    restored = doc.getObject(name)
    assert restored.Shape.isValid()
    assert float(restored.Shape.Volume) == pytest.approx(volume, rel=1e-9)
    assert not [obj.Name for obj in doc.Objects if objet_casse(obj)]


# --- annuler / rétablir -----------------------------------------------------------------------


def test_annuler_et_retablir_la_modification(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    api.set_machining(drilling, api.Drilling(params=api.HoleParams(diameter=20.0)))
    assert removed(blank) == pytest.approx(math.pi * 100.0 * THICKNESS, rel=1e-6)
    document.undo()
    document.recompute()
    assert drilling.Diameter.Value == 10.0
    assert removed(blank) == pytest.approx(CYLINDER_10 * THICKNESS, rel=1e-6)
    document.redo()
    document.recompute()
    assert drilling.Diameter.Value == 20.0
    assert removed(blank) == pytest.approx(math.pi * 100.0 * THICKNESS, rel=1e-6)
    assert not_broken(document)


def test_annuler_le_second_usinage_garde_le_premier(document: Any, board: Any) -> None:
    document.UndoMode = 1
    blank = board(document)
    first = api.make_drilling(blank, HOLE_10)
    second = api.make_cutout(blank, api.Cutout(u=api.Anchored(api.Anchor.START, 300.0)))
    both = removed(blank)
    name = second.Name
    document.undo()
    document.recompute()
    assert document.getObject(name) is None
    assert machined_of(blank).Machinings == [first]
    assert removed(blank) == pytest.approx(CYLINDER_10 * THICKNESS, rel=1e-6)
    document.redo()
    document.recompute()
    assert machined_of(blank).Machinings == [first, document.getObject(name)]
    assert removed(blank) == pytest.approx(both, rel=1e-9)
    assert not_broken(document)


def test_annuler_et_retablir_la_suppression_du_dernier_usinage(document: Any, board: Any) -> None:
    document.UndoMode = 1
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    name = drilling.Name
    api.remove_machining(drilling)
    assert machined_of(blank) is None and blank.Visibility
    document.undo()
    document.recompute()
    assert document.getObject(name) is not None
    assert machined_of(blank) is not None and not blank.Visibility
    assert removed(blank) == pytest.approx(CYLINDER_10 * THICKNESS, rel=1e-6)
    document.redo()
    document.recompute()
    assert machined_of(blank) is None and blank.Visibility
    assert not_broken(document)


def test_annuler_et_retablir_une_empreinte_puis_son_reglage(document: Any, board: Any) -> None:
    document.UndoMode = 1
    blank = board(document)
    post = api.make_wood_part(45.0, 45.0, 700.0, "chene", mark="M", doc=document)
    post.Placement.Base = App.Vector(300.0, 80.0, -300.0)
    document.recompute()
    footprint = api.make_footprint(blank, [post], gap=1.0)
    small = removed(blank)
    api.set_footprint(footprint, gap=3.0)
    assert removed(blank) > small
    document.undo()  # le réglage seul
    document.recompute()
    assert footprint.FootprintGap.Value == 1.0
    assert removed(blank) == pytest.approx(small, rel=1e-9)
    document.undo()  # puis l'empreinte
    document.recompute()
    assert machined_of(blank) is None
    document.redo()
    document.redo()
    document.recompute()
    assert footprint.FootprintGap.Value == 3.0
    assert removed(blank) > small
    assert not_broken(document)
