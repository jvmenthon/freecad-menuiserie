# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe par esquisse posée sur chaque pièce (#320, ADR 0089, lot 1 : cœur) dans un vrai
document : trois étagères de 600, 800 et 1000 mm découpées par la même esquisse centrée, pièce
allongée, cote nommée partagée, les six faces, rotation et décalage, pièce déplacée, pose par défaut
selon le rattachement, passage sans saut entre « Comme dessinée » et « Sur cette pièce », esquisse
partagée (``sketch_users``) et rendue indépendante, réouverture et migration de la version 6 à la
version 7."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.test_usinages_esquisse import (
    THICKNESS,
    WIDTH,
    add_free_rectangle,
    add_rectangle,
    drawn_cut,
    new_sketch,
    rectangle_sketch,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
Sketcher = pytest.importorskip("Sketcher")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
SIDE, HIGH = 60.0, 10.0  # la découpe : 60 x 10 mm, centrée sur l'origine de l'esquisse
GRID = [(x, y) for x in range(0, 800, 40) for y in range(0, 200, 20)]


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    size = float(blank.Length.Value * blank.Width.Value * blank.Thickness.Value)
    return size - float(machined_of(blank).Shape.Volume)


def is_hole(blank: Any, x: float, y: float, z: float = THICKNESS / 2) -> bool:
    """Vrai s'il n'y a pas de matière au point (x, y, z) du repère local de ``blank``."""
    machined = machined_of(blank)
    point = machined.Placement.multVec(App.Vector(x, y, z))
    return not machined.Shape.isInside(point, 1e-6, True)


def footprint(blank: Any) -> tuple[bool, ...]:
    """Où manque la matière : un point sur deux colonnes d'une grille de la pièce (comparable
    avant et après un réglage)."""
    return tuple(is_hole(blank, x + 5.0, y + 5.0) for x, y in GRID)


def centered_sketch(
    document: Any, width: float = SIDE, height: float = HIGH, name: str = "Gabarit"
) -> Any:
    """Esquisse dont le rectangle est centré sur son origine (symétrie des coins), cotes nommées
    ``largeur`` et ``hauteur`` : posée n'importe où, seul son dessin compte sur chaque pièce."""
    sketch = new_sketch(document, name=name)
    first = add_free_rectangle(sketch, -width / 2, -height / 2, width, height)
    sketch.addConstraint(Sketcher.Constraint("Symmetric", first, 1, first + 2, 1, -1, 1))
    document.recompute()
    return sketch


def shelf(document: Any, board: Any, length: float) -> Any:
    piece = board(document)
    piece.Length = length
    document.recompute()
    return piece


def three_shelves(document: Any, board: Any) -> tuple[Any, list[Any], list[Any]]:
    """Esquisse partagée et trois étagères de 600, 800 et 1000 mm découpées par elle."""
    sketch = centered_sketch(document)
    shelves = [shelf(document, board, length) for length in (600.0, 800.0, 1000.0)]
    cuts = [api.make_sketch_cut(piece, sketch) for piece in shelves]
    return sketch, shelves, cuts


# --- trois étagères, une seule esquisse -------------------------------------------------------


def test_trois_etageres_sont_decoupees_chacune_en_son_centre(document: Any, board: Any) -> None:
    sketch, shelves, cuts = three_shelves(document, board)
    for piece, cut in zip(shelves, cuts, strict=True):
        length = piece.Length.Value
        assert (cut.SketchPlacement, cut.Face, cut.Version) == ("part", "Z+", 7)
        assert cut.UReference == "center" and cut.VReference == "center"
        assert removed(piece) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
        assert is_hole(piece, length / 2, WIDTH / 2)
        assert is_hole(piece, length / 2 + SIDE / 2 - 1.0, WIDTH / 2 + HIGH / 2 - 1.0)
        assert not is_hole(piece, length / 2 + SIDE / 2 + 1.0, WIDTH / 2)
        assert not is_hole(piece, length / 2, WIDTH / 2 + HIGH / 2 + 1.0)
    assert sketch.Shape.Wires and not_broken(document)  # l'esquisse n'est jamais modifiée


def test_la_premiere_esquisse_choisie_apres_coup_est_centree(document: Any, board: Any) -> None:
    """Comme le panneau : découpe créée sans esquisse puis esquisse choisie, sans position à
    reproduire (le passage sans saut ne vaut que pour une esquisse déjà posée)."""
    sketch = centered_sketch(document)
    blank = shelf(document, board, 800.0)
    cut = api.make_sketch_cut(blank, None, placement="drawn")
    api.set_sketch_cut(cut, sketch=sketch, placement="part")
    assert cut.UReference == "center" and cut.VReference == "center"
    assert removed(blank) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert is_hole(blank, 400.0, WIDTH / 2)


def test_allonger_une_etagere_garde_la_decoupe_centree(document: Any, board: Any) -> None:
    _sketch, shelves, _cuts = three_shelves(document, board)
    piece = shelves[0]
    piece.Length = 900.0
    document.recompute()
    assert removed(piece) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert is_hole(piece, 450.0, WIDTH / 2) and not is_hole(piece, 300.0, WIDTH / 2)


def test_changer_une_cote_nommee_change_les_trois_decoupes(document: Any, board: Any) -> None:
    sketch, shelves, cuts = three_shelves(document, board)
    api.set_sketch_datum(cuts[1], "largeur", 100.0)
    for piece in shelves:
        assert removed(piece) == pytest.approx(100.0 * HIGH * THICKNESS, rel=1e-6)
        assert is_hole(piece, piece.Length.Value / 2 + 49.0, WIDTH / 2)
    assert api.sketch_users(sketch) == cuts  # ordre de création, stable
    assert api.sketch_users(None) == [] and api.sketch_users(shelves[0]) == []


def test_pose_ancree_decalee_et_tournee(document: Any, board: Any) -> None:
    sketch, blank = centered_sketch(document), board(document)
    cut = api.make_sketch_cut(blank, sketch)
    cut.UReference, cut.UOffset = "end", 100.0  # à 100 mm du bout, vers l'intérieur
    cut.VReference, cut.VOffset = "start", 40.0
    document.recompute()
    assert is_hole(blank, 700.0, 40.0) and not is_hole(blank, 400.0, 100.0)
    cut.ShapeRotation = 90.0  # 60 mm le long de la largeur, 10 mm le long de la longueur
    document.recompute()
    assert is_hole(blank, 700.0, 40.0 + 25.0) and not is_hole(blank, 700.0 + 25.0, 40.0)
    assert removed(blank) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert not_broken(document)


def test_la_position_utilise_les_memes_cotes_ancrees_que_les_formes(
    document: Any, board: Any
) -> None:
    """Un pourcentage de la pièce (#318) pose l'origine de l'esquisse sur toutes les longueurs."""
    sketch, blank = centered_sketch(document), board(document)
    cut = api.make_sketch_cut(blank, sketch)
    cut.UReference = "start"
    cut.setExpression("UOffset", f"{blank.Name}.Length / 4")
    document.recompute()
    assert is_hole(blank, 200.0, 100.0) and not is_hole(blank, 400.0, 100.0)


# --- les six faces -----------------------------------------------------------------------------

DEPTH = 5.0
# face : (centre du trou au milieu de la profondeur, point juste au-delà de la profondeur)
FACE_POINTS = {
    "Z+": ((400.0, 100.0, THICKNESS - DEPTH / 2), (400.0, 100.0, THICKNESS - DEPTH - 1.0)),
    "Z-": ((400.0, 100.0, DEPTH / 2), (400.0, 100.0, DEPTH + 1.0)),
    "Y+": ((400.0, WIDTH - DEPTH / 2, 11.0), (400.0, WIDTH - DEPTH - 1.0, 11.0)),
    "Y-": ((400.0, DEPTH / 2, 11.0), (400.0, DEPTH + 1.0, 11.0)),
    "X+": ((800.0 - DEPTH / 2, 100.0, 11.0), (800.0 - DEPTH - 1.0, 100.0, 11.0)),
    "X-": ((DEPTH / 2, 100.0, 11.0), (DEPTH + 1.0, 100.0, 11.0)),
}


@pytest.mark.parametrize("face", list(FACE_POINTS))
def test_chaque_face_est_decoupee_au_centre_sur_la_profondeur(
    document: Any, board: Any, face: str
) -> None:
    sketch, blank = centered_sketch(document), board(document)
    cut = api.make_sketch_cut(blank, sketch, depth=DEPTH, face=api.Face(face))
    assert cut.Face == face and cut.SketchPlacement == "part"
    inside, beyond = FACE_POINTS[face]
    assert removed(blank) == pytest.approx(SIDE * HIGH * DEPTH, rel=1e-6)
    assert is_hole(blank, *inside) and not is_hole(blank, *beyond)
    assert not_broken(document)


def test_le_plan_de_l_esquisse_ne_compte_pas_en_mode_piece(document: Any, board: Any) -> None:
    tilted = App.Placement(
        App.Vector(300.0, 900.0, 500.0), App.Rotation(App.Vector(1.0, 0.0, 0.0), 20.0)
    )
    sketch = new_sketch(document, tilted, name="En biais")
    add_free_rectangle(sketch, -SIDE / 2, -HIGH / 2, SIDE, HIGH)
    sketch.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 2, 1, -1, 1))
    document.recompute()
    blank = board(document)
    cut = api.make_sketch_cut(blank, sketch)  # aucun refus « non parallèle »
    assert removed(blank) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    with pytest.raises(ValueError, match="parallèle à aucune face"):
        api.set_sketch_cut(cut, placement="drawn")
    assert cut.SketchPlacement == "part" and removed(blank) > 0  # rien n'a été écrit
    api.set_sketch_cut(cut, face=api.Face.X_POS, depth=4.0)  # la face se choisit librement
    assert is_hole(blank, 800.0 - 2.0, 100.0, 11.0)


def test_une_piece_deplacee_et_tournee_garde_sa_decoupe_au_meme_endroit(
    document: Any, board: Any
) -> None:
    sketch, blank = centered_sketch(document), board(document)
    api.make_sketch_cut(blank, sketch)
    blank.Placement = App.Placement(
        App.Vector(500.0, 300.0, 40.0), App.Rotation(App.Vector(0.0, 0.0, 1.0), 30.0)
    )
    document.recompute()
    assert removed(blank) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert is_hole(blank, 400.0, 100.0) and not is_hole(blank, 300.0, 100.0)
    assert not_broken(document)


# --- pose par défaut et paramètre placement -----------------------------------------------------


def test_defaut_sur_cette_piece_sauf_esquisse_rattachee_a_la_piece(
    document: Any, board: Any
) -> None:
    blank = board(document)
    free = centered_sketch(document)
    attached = api.new_sketch_on_face(blank, api.Face.Z_POS)
    elsewhere = api.new_sketch_on_face(board(document), api.Face.Z_POS)  # rattachée à une autre
    assert api.make_sketch_cut(blank, free).SketchPlacement == "part"
    assert api.make_sketch_cut(blank, attached).SketchPlacement == "drawn"
    assert api.make_sketch_cut(blank, elsewhere).SketchPlacement == "part"
    assert api.make_sketch_cut(blank, attached, placement="part").SketchPlacement == "part"
    assert api.make_sketch_cut(blank, free, placement="drawn").SketchPlacement == "drawn"
    assert api.make_sketch_cut(blank).SketchPlacement == "part"  # sans esquisse
    with pytest.raises(ValueError):
        api.make_sketch_cut(blank, free, placement="ailleurs")


def test_premiere_esquisse_d_une_decoupe_suit_le_defaut_de_la_creation(
    document: Any, board: Any
) -> None:
    """Le panneau crée la découpe sans esquisse puis la lui lie : une esquisse rattachée à la pièce
    est posée comme dessinée, la face est déduite de son plan (comportement d'avant)."""
    blank = board(document)
    cut = api.make_sketch_cut(blank)
    sketch = api.new_sketch_on_face(blank, api.Face.Z_NEG)
    api.set_sketch_cut(cut, sketch=sketch)
    assert (cut.SketchPlacement, cut.Face) == ("drawn", "Z-")
    other = api.make_sketch_cut(blank)
    api.set_sketch_cut(other, sketch=centered_sketch(document))
    assert (other.SketchPlacement, other.Face) == ("part", "Z+")


# --- passage sans saut ---------------------------------------------------------------------------


def posed_sketch(document: Any) -> Any:
    """Rectangle de 120 x 60 dont l'origine est en (300, 80) sur le parement, tourné de 90°."""
    placement = App.Placement(
        App.Vector(300.0, 80.0, THICKNESS), App.Rotation(App.Vector(0.0, 0.0, 1.0), 90.0)
    )
    sketch = new_sketch(document, placement)
    add_rectangle(sketch, 0.0, 0.0, 120.0, 60.0)
    document.recompute()
    return sketch


def test_passer_de_comme_dessinee_a_sur_cette_piece_ne_deplace_pas_la_decoupe(
    document: Any, board: Any
) -> None:
    blank, sketch = board(document), posed_sketch(document)
    cut = drawn_cut(blank, sketch)
    before = footprint(blank)
    assert any(before) and removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)
    assert is_hole(blank, 270.0, 140.0) and not is_hole(blank, 310.0, 140.0)  # 90° : x de 240 à 300
    api.set_sketch_cut(cut, placement="part")
    assert (cut.SketchPlacement, cut.Face) == ("part", "Z+")
    assert (cut.UReference, cut.VReference) == ("start", "start")
    assert cut.UOffset.Value == pytest.approx(300.0) and cut.VOffset.Value == pytest.approx(80.0)
    assert cut.ShapeRotation.Value == pytest.approx(90.0)
    assert footprint(blank) == before
    assert removed(blank) == pytest.approx(120.0 * 60.0 * THICKNESS, rel=1e-6)
    api.set_sketch_cut(cut, placement="drawn")  # retour : la face se déduit du plan
    assert (cut.SketchPlacement, cut.Face) == ("drawn", "Z+")
    assert footprint(blank) == before
    assert not_broken(document)


def test_passage_sur_la_piece_ou_l_esquisse_est_rattachee_ne_deplace_pas_la_decoupe(
    document: Any, board: Any
) -> None:
    blank = board(document)
    sketch = api.new_sketch_on_face(blank, api.Face.Z_POS)
    add_rectangle(sketch, 10.0, 10.0, 40.0, 20.0)
    document.recompute()
    cut = api.make_sketch_cut(blank, sketch)
    assert cut.SketchPlacement == "drawn"
    before = footprint(blank)
    assert any(before)
    api.set_sketch_cut(cut, placement="part")
    assert footprint(blank) == before
    api.set_sketch_cut(cut, placement="drawn")
    assert footprint(blank) == before
    assert not_broken(document)


def test_passage_garde_la_profondeur_et_une_face_donnee(document: Any, board: Any) -> None:
    blank, sketch = board(document), posed_sketch(document)
    cut = drawn_cut(blank, sketch, depth=5.0)
    api.set_sketch_cut(cut, placement="part")
    assert cut.Depth.Value == 5.0
    api.set_sketch_cut(cut, face=api.Face.Y_NEG, depth=3.0)
    assert (cut.Face, cut.Depth.Value, cut.SketchPlacement) == ("Y-", 3.0, "part")


# --- esquisse partagée et rendue indépendante ----------------------------------------------------


def test_rendre_l_esquisse_independante_copie_et_lie_a_cette_seule_decoupe(
    document: Any, board: Any
) -> None:
    document.UndoMode = 1
    sketch, shelves, cuts = three_shelves(document, board)
    copy = api.make_sketch_independent(cuts[1])
    assert copy != sketch and copy.Label == "Gabarit (copie)"
    assert cuts[1].Sketch == copy and api.machining_sketch(cuts[1]) == copy
    assert api.sketch_users(sketch) == [cuts[0], cuts[2]] and api.sketch_users(copy) == [cuts[1]]
    api.set_sketch_datum(cuts[1], "largeur", 200.0)  # ne change plus que l'étagère du milieu
    assert removed(shelves[1]) == pytest.approx(200.0 * HIGH * THICKNESS, rel=1e-6)
    assert removed(shelves[0]) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert removed(shelves[2]) == pytest.approx(SIDE * HIGH * THICKNESS, rel=1e-6)
    assert not_broken(document)


def test_la_copie_garde_le_rattachement_de_l_esquisse(document: Any, board: Any) -> None:
    blank = board(document)
    sketch = api.new_sketch_on_face(blank, api.Face.Z_POS)
    add_rectangle(sketch, 10.0, 10.0, 40.0, 20.0)
    document.recompute()
    first, second = api.make_sketch_cut(blank, sketch), api.make_sketch_cut(blank, sketch)
    copy = api.make_sketch_independent(second)
    support = getattr(copy, "AttachmentSupport", None) or copy.Support
    assert support[0][0] == blank and copy.MapMode == "FlatFace"
    assert api.sketch_users(sketch) == [first]
    assert copy.Shape.BoundBox.isValid() and not_broken(document)


def test_rendre_independante_est_une_seule_transaction_annulable(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    sketch, _shelves, cuts = three_shelves(document, board)
    count = len(document.Objects)
    copy = api.make_sketch_independent(cuts[0])
    assert len(document.Objects) == count + 1 and copy in document.Objects
    document.undo()
    document.recompute()
    assert len(document.Objects) == count and cuts[0].Sketch == sketch
    assert api.sketch_users(sketch) == cuts


def test_rendre_independante_refusee_sans_partage_sans_esquisse_ou_hors_decoupe(
    document: Any, board: Any
) -> None:
    blank = board(document)
    cut = api.make_sketch_cut(blank, centered_sketch(document))
    count = len(document.Objects)
    with pytest.raises(ValueError, match="ne sert qu'à cette découpe"):
        api.make_sketch_independent(cut)
    api.clear_machining_sketch(cut)
    with pytest.raises(ValueError, match="pas d'esquisse"):
        api.make_sketch_independent(cut)
    with pytest.raises(TypeError, match="n'est pas une découpe par esquisse"):
        api.make_sketch_independent(api.make_drilling(blank))
    assert len(document.Objects) == count + 1  # seul le perçage de ce test


# --- persistance ---------------------------------------------------------------------------------


def test_reouverture_a_l_identique_en_mode_piece(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    sketch, shelves, cuts = three_shelves(document, board)
    cuts[0].UReference, cuts[0].UOffset, cuts[0].ShapeRotation = "start", 150.0, 90.0
    document.recompute()
    volumes = [float(machined_of(piece).Shape.Volume) for piece in shelves]
    names = ([piece.Name for piece in shelves], [cut.Name for cut in cuts], sketch.Name)
    doc = rouvrir(document)
    restored = [doc.getObject(name) for name in names[1]]
    assert [cut.SketchPlacement for cut in restored] == ["part"] * 3
    assert list(restored[0].getEnumerationsOfProperty("SketchPlacement")) == ["drawn", "part"]
    assert restored[0].getGroupOfProperty("SketchPlacement") == "Esquisse"
    doc.recompute()
    for name, volume in zip(names[0], volumes, strict=True):
        assert float(machined_of(doc.getObject(name)).Shape.Volume) == pytest.approx(volume)
    assert api.sketch_users(doc.getObject(names[2])) == restored
    assert not_broken(doc)


def test_usinage_de_version_6_migre_en_mode_comme_dessinee(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank, sketch = board(document), rectangle_sketch(document, 100.0, 50.0, 120.0, 60.0)
    cut = drawn_cut(blank, sketch)
    volume, before = float(machined_of(blank).Shape.Volume), footprint(blank)
    cut.removeProperty("SketchPlacement")
    cut.Version = 6
    names = (blank.Name, cut.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == 7
    assert "SketchPlacement" in restored.PropertiesList and restored.SketchPlacement == "drawn"
    assert list(restored.getEnumerationsOfProperty("SketchPlacement")) == ["drawn", "part"]
    doc.recompute()
    migrated = doc.getObject(names[0])
    assert float(machined_of(migrated).Shape.Volume) == pytest.approx(volume, rel=1e-9)
    assert footprint(migrated) == before  # la découpe n'a pas bougé
    assert not_broken(doc)
