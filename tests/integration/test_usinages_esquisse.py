# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse dans un vrai document (lot U-f, spécification § 4.2 et § 4.3, ADR
0083) : volume enlevé par une esquisse rectangle, ronde, à îlot, esquisse modifiée ou dont une cote
nommée change, esquisse supprimée, vide, ouverte ou en biais, esquisse neuve rattachée à une face,
annulation, réouverture et migration de l'usinage de la version 3 à la version 4."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
Sketcher = pytest.importorskip("Sketcher")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
UP = App.Vector(0.0, 0.0, 1.0)


def drawn_cut(blank: Any, sketch: Any, **options: Any) -> Any:
    """Découpe « Comme dessinée » : l'esquisse reste à sa place dans l'espace (le défaut d'une
    esquisse non rattachée à la pièce est « Sur cette pièce », ADR 0089)."""
    return api.make_sketch_cut(blank, sketch, placement="drawn", **options)


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    machined = machined_of(blank)
    return BOARD_VOLUME - float(machined.Shape.Volume) if machined is not None else 0.0


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


def is_hole(blank: Any, x: float, y: float = 100.0, z: float = THICKNESS / 2) -> bool:
    return not machined_of(blank).Shape.isInside(App.Vector(x, y, z), 1e-6, True)


def new_sketch(document: Any, placement: Any | None = None, name: str = "Rosace") -> Any:
    """Esquisse vide posée au ``Placement`` donné (sur le parement par défaut, z = 22)."""
    sketch = document.addObject("Sketcher::SketchObject", "Esquisse")
    sketch.Placement = placement or App.Placement(App.Vector(0.0, 0.0, THICKNESS), App.Rotation())
    sketch.Label = name
    return sketch


def add_free_rectangle(
    sketch: Any, x: float, y: float, width: float, height: float, named: bool = True
) -> int:
    """Rectangle de coin (x, y) dont la place n'est pas contrainte (à fixer par l'appelant : une
    cote d'origine ne peut pas être négative) : quatre segments coïncidents, horizontaux et
    verticaux, avec les cotes nommées ``largeur`` et ``hauteur`` (``named``). Renvoie l'indice du
    premier segment."""
    first = int(sketch.GeometryCount)
    corners = [
        App.Vector(x, y, 0),
        App.Vector(x + width, y, 0),
        App.Vector(x + width, y + height, 0),
        App.Vector(x, y + height, 0),
    ]
    for index in range(4):
        sketch.addGeometry(Part.LineSegment(corners[index], corners[(index + 1) % 4]), False)
    for index in range(4):
        sketch.addConstraint(
            Sketcher.Constraint("Coincident", first + index, 2, first + (index + 1) % 4, 1)
        )
    sketch.addConstraint(Sketcher.Constraint("Horizontal", first))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", first + 2))
    sketch.addConstraint(Sketcher.Constraint("Vertical", first + 1))
    sketch.addConstraint(Sketcher.Constraint("Vertical", first + 3))
    wide = sketch.addConstraint(Sketcher.Constraint("DistanceX", first, 1, first, 2, width))
    high = sketch.addConstraint(
        Sketcher.Constraint("DistanceY", first + 1, 1, first + 1, 2, height)
    )
    if named:
        sketch.renameConstraint(wide, "largeur")
        sketch.renameConstraint(high, "hauteur")
    return first


def add_rectangle(
    sketch: Any, x: float, y: float, width: float, height: float, named: bool = True
) -> int:
    """Rectangle de coin (x, y) posé par deux cotes depuis l'origine (``x`` et ``y`` positifs ou
    nuls) : voir :func:`add_free_rectangle`. Renvoie l'indice du premier segment."""
    first = add_free_rectangle(sketch, x, y, width, height, named)
    sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, first, 1, x))
    sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, first, 1, y))
    return first


def add_circle(sketch: Any, x: float, y: float, radius: float) -> None:
    circle = sketch.addGeometry(Part.Circle(App.Vector(x, y, 0), UP, radius), False)
    sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, circle, 3, x))
    sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, circle, 3, y))
    named = sketch.addConstraint(Sketcher.Constraint("Radius", circle, radius))
    sketch.renameConstraint(named, "rayon")


def rectangle_sketch(document: Any, x: float, y: float, width: float, height: float) -> Any:
    sketch = new_sketch(document)
    add_rectangle(sketch, x, y, width, height)
    document.recompute()
    return sketch


# --- volume -----------------------------------------------------------------------------------


def test_esquisse_rectangle_enleve_son_contour_de_part_en_part(document: Any, board: Any) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch)
    assert (cut.Family, cut.Face, cut.Depth.Value, cut.Version) == ("sketch", "Z+", 0.0, 7)
    assert cut.Sketch == sketch and api.machining_sketch(cut) == sketch
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)
    assert is_hole(blank, 160.0, 80.0) and not is_hole(blank, 300.0, 80.0)
    assert not is_hole(blank, 90.0, 80.0)  # hors du contour
    assert sketch.Shape.Wires  # l'esquisse n'est pas modifiée
    assert not_broken(document)


def test_esquisse_ronde_et_rectangle_dans_la_meme_decoupe(document: Any, board: Any) -> None:
    blank, sketch = board(document), new_sketch(document)
    add_rectangle(sketch, 100.0, 50.0, 80.0, 40.0)
    add_circle(sketch, 400.0, 100.0, 30.0)
    document.recompute()
    drawn_cut(blank, sketch)
    expected = (80.0 * 40.0 + math.pi * 30.0**2) * THICKNESS
    assert removed(blank) == pytest.approx(expected, rel=1e-4)
    assert is_hole(blank, 400.0, 100.0) and is_hole(blank, 400.0 + 29.0, 100.0)
    assert not is_hole(blank, 400.0 + 31.0, 100.0)


def test_fil_interieur_est_un_ilot_de_matiere(document: Any, board: Any) -> None:
    blank, sketch = board(document), new_sketch(document)
    add_rectangle(sketch, 100.0, 40.0, 100.0, 100.0, named=False)
    add_rectangle(sketch, 130.0, 70.0, 40.0, 40.0, named=False)
    document.recompute()
    drawn_cut(blank, sketch)
    assert removed(blank) == pytest.approx((100.0**2 - 40.0**2) * THICKNESS, rel=1e-6)
    assert is_hole(blank, 110.0, 50.0) and not is_hole(blank, 150.0, 90.0)  # le centre reste


def test_profondeur_mesuree_depuis_la_face(document: Any, board: Any) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch, depth=5.0)
    assert removed(blank) == pytest.approx(120.0 * 60.0 * 5.0, rel=1e-6)
    assert machined_of(blank).Shape.isInside(App.Vector(160.0, 80.0, 10.0), 1e-6, True)
    api.set_sketch_cut(cut, depth=0.0)
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)


def test_contre_parement_face_deduite_de_la_position_de_l_esquisse(
    document: Any, board: Any
) -> None:
    flipped = App.Placement(
        App.Vector(0.0, 0.0, 0.0), App.Rotation(App.Vector(1.0, 0.0, 0.0), 180.0)
    )
    sketch = new_sketch(document, flipped)
    add_rectangle(sketch, 100.0, -110.0, 120.0, 60.0)  # y inversé par le retournement
    document.recompute()
    blank = board(document)
    assert api.sketch_face(blank, sketch) == api.Face.Z_NEG
    cut = drawn_cut(blank, sketch, depth=5.0)
    assert cut.Face == "Z-"
    assert removed(blank) == pytest.approx(120.0 * 60.0 * 5.0, rel=1e-6)
    assert not machined_of(blank).Shape.isInside(App.Vector(160.0, 80.0, 3.0), 1e-6, True)
    assert machined_of(blank).Shape.isInside(App.Vector(160.0, 80.0, 10.0), 1e-6, True)


def test_la_position_de_l_esquisse_le_long_de_la_normale_ne_compte_pas(
    document: Any, board: Any
) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    sketch.Placement.Base = App.Vector(0.0, 0.0, 15.0)  # dans la planche, sous le parement
    document.recompute()
    drawn_cut(blank, sketch)
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)


# --- esquisse modifiée, cotes nommées ----------------------------------------------------------


def test_esquisse_modifiee_recalcule_la_piece_usinee(document: Any, board: Any) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    drawn_cut(blank, sketch)
    sketch.setDatum("largeur", App.Units.Quantity("200 mm"))
    document.recompute()
    assert removed(blank) == pytest.approx(200.0 * 60.0 * THICKNESS, rel=1e-6)
    assert is_hole(blank, 290.0, 80.0)
    assert not_broken(document)


def test_cote_nommee_changee_par_l_api(document: Any, board: Any) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch)
    datums = {datum.name: datum for datum in api.sketch_datums(cut)}
    assert set(datums) == {"largeur", "hauteur"}
    assert (
        datums["largeur"].value == pytest.approx(120.0) and datums["largeur"].kind.value == "length"
    )
    api.set_sketch_datum(cut, "hauteur", 90.0)
    assert removed(blank) == pytest.approx(120.0 * 90.0 * THICKNESS, rel=1e-6)
    assert {d.name: d.value for d in api.sketch_datums(cut)}["hauteur"] == pytest.approx(90.0)
    with pytest.raises(ValueError, match="pas de cote nommée"):
        api.set_sketch_datum(cut, "inconnue", 1.0)


def test_cote_nommee_changee_est_annulable(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch)
    api.set_sketch_datum(cut, "largeur", 200.0)
    document.undo()
    document.recompute()
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)


def test_rayon_nomme_d_une_esquisse_ronde(document: Any, board: Any) -> None:
    blank, sketch = board(document), new_sketch(document)
    add_circle(sketch, 400.0, 100.0, 30.0)
    document.recompute()
    cut = drawn_cut(blank, sketch)
    api.set_sketch_datum(cut, "rayon", 40.0)
    assert removed(blank) == pytest.approx(math.pi * 40.0**2 * THICKNESS, rel=1e-4)


# --- esquisse perdue, vide, ouverte, en biais --------------------------------------------------


def test_esquisse_supprimee_la_piece_est_calculee_sans_la_decoupe(
    document: Any, board: Any
) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch)
    assert removed(blank) > 0
    document.removeObject(sketch.Name)
    document.recompute()
    assert cut.Sketch is None and api.machining_sketch(cut) is None
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)  # avertissement, pas d'erreur
    assert api.sketch_datums(cut) == []
    assert not_broken(document)


def test_esquisse_vide_ou_ouverte_est_ignoree(document: Any, board: Any) -> None:
    blank, sketch = board(document), new_sketch(document)
    document.recompute()
    cut = drawn_cut(blank, sketch)  # vide : pas d'erreur
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)
    sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(100, 0, 0)), False)
    sketch.addGeometry(Part.LineSegment(App.Vector(100, 0, 0), App.Vector(100, 50, 0)), False)
    document.recompute()
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)  # ouverte
    assert cut.Sketch == sketch
    assert not_broken(document)


def test_esquisse_en_biais_refusee_clairement(document: Any, board: Any) -> None:
    blank = board(document)
    sketch = new_sketch(
        document,
        App.Placement(
            App.Vector(0.0, 0.0, THICKNESS), App.Rotation(App.Vector(1.0, 0.0, 0.0), 20.0)
        ),
    )
    add_rectangle(sketch, 100.0, 50.0, 120.0, 60.0)
    document.recompute()
    with pytest.raises(ValueError, match="parallèle à aucune face"):
        drawn_cut(blank, sketch)
    assert machined_of(blank) is None  # rien n'est créé


def test_esquisse_qui_tourne_apres_coup_est_ignoree(document: Any, board: Any) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    drawn_cut(blank, sketch)
    sketch.Placement = App.Placement(
        App.Vector(0.0, 0.0, THICKNESS), App.Rotation(App.Vector(1.0, 0.0, 0.0), 20.0)
    )
    document.recompute()
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)
    assert not_broken(document)


def test_refus_de_ce_qui_n_est_pas_une_esquisse_et_de_la_boucle(document: Any, board: Any) -> None:
    blank = board(document)
    with pytest.raises(TypeError, match="n'est pas une esquisse"):
        api.make_sketch_cut(blank, blank)
    api.make_drilling(blank)  # la pièce usinée existe
    sketch = document.addObject("Sketcher::SketchObject", "Sur_usinee")
    sketch.AttachmentSupport = [(machined_of(blank), "Face6")]
    sketch.MapMode = "FlatFace"
    document.recompute()
    with pytest.raises(ValueError, match="boucle"):
        drawn_cut(blank, sketch)


# --- esquisse neuve sur une face ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("face", "expected"),
    [
        ("Z+", api.Face.Z_POS),
        ("Z-", api.Face.Z_NEG),
        ("X+", api.Face.X_POS),
        ("Y-", api.Face.Y_NEG),
    ],
)
def test_esquisse_neuve_rattachee_a_la_face_de_la_brute(
    document: Any, board: Any, face: str, expected: Any
) -> None:
    blank = board(document)
    sketch = api.new_sketch_on_face(blank, api.Face(face))
    assert sketch.MapMode == "FlatFace" and sketch.TypeId == "Sketcher::SketchObject"
    support = getattr(sketch, "AttachmentSupport", None) or sketch.Support
    assert support[0][0] == blank  # la brute, jamais la pièce usinée
    assert api.sketch_face(blank, sketch) == expected


def test_esquisse_neuve_dessinee_puis_decoupee(document: Any, board: Any) -> None:
    blank = board(document)
    sketch = api.new_sketch_on_face(blank, api.Face.Z_POS)
    add_rectangle(sketch, 100.0, 50.0, 120.0, 60.0)
    document.recompute()
    cut = drawn_cut(blank, sketch)
    assert cut.Face == "Z+"
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)
    assert not_broken(document)


def test_la_piece_usinee_garde_la_brute_pour_support_de_l_esquisse_neuve(
    document: Any, board: Any
) -> None:
    blank = board(document)
    api.make_drilling(blank)
    sketch = api.new_sketch_on_face(
        machined_of(blank), api.Face.Z_POS
    )  # donnée par sa pièce usinée
    support = getattr(sketch, "AttachmentSupport", None) or sketch.Support
    assert support[0][0] == blank
    drawn_cut(blank, sketch)  # aucune boucle
