# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages recopiés par une répétition (ADR 0090, ``docs/specs/repetition.md`` § 3 bis).

Case « Recopier les usinages » : perçage, découpe, contour, empreinte et découpe par esquisse
recréés sur chaque copie et liés à l'original ; ajout, réglage et suppression après coup ; case
décochée ; copie retirée ou dissociée ; ensemble ; annulation ; réouverture ; ancien document.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.aides import detach_one_copy
from tests.integration.cadre import placement

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = importlib.import_module("Part")
api = importlib.import_module("freecad.menuiserie.api")
deferred = importlib.import_module("freecad.menuiserie.core.deferred")
check = importlib.import_module("freecad.menuiserie.features.repeat_machinings_check")
link = importlib.import_module("freecad.menuiserie.features.repeat_machining_link")
part_machining = importlib.import_module("freecad.menuiserie.features.part_machining")
repeat = importlib.import_module("freecad.menuiserie.features.repeat")

Reopen = Callable[[Any], Any]


def board(doc: Any, mark: str = "Planche", size: Any = (400, 200, 20), where: Any = None) -> Any:
    """Planche de chêne recalculée, au placement ``where``."""
    obj = api.make_wood_part(*size, "chene", mark=mark, doc=doc)
    if where is not None:
        obj.Placement = where
    doc.recompute()
    return obj


def row(count: int = 2, step: float = 300.0, axis: str = "Y", **values: Any) -> Any:
    """``count`` copies au pas ``step`` sur ``axis``."""
    return api.RepeatParams(count=count, step=step, axis=axis, **values)


def hole(offset: float = 50.0, diameter: float = 10.0) -> Any:
    """Trou débouchant à ``offset`` mm du début de la longueur, centré en largeur."""
    return api.Drilling(
        u=api.Anchored(api.Anchor.START, offset), params=api.HoleParams(diameter=diameter)
    )


def removed(part: Any) -> float:
    """Volume enlevé à la pièce ``part`` par ses usinages (0 sans pièce usinée)."""
    machined = api.machined_part_of(part)
    return 0.0 if machined is None else float(part.Shape.Volume - machined.Shape.Volume)


def cut_centre(part: Any) -> Any:
    """Centre de la matière enlevée, dans le repère de ``part``."""
    waste = part.Shape.cut(api.machined_part_of(part).Shape)
    return part.Placement.inverse().multVec(waste.CenterOfGravity)


def same_cut(source: Any, copy: Any) -> bool:
    """Vrai si ``copy`` est usinée comme ``source``, au même endroit."""
    near = cut_centre(source).distanceToPoint(cut_centre(copy)) < 1e-4
    return near and removed(copy) == pytest.approx(removed(source))


def broken(doc: Any) -> list[str]:
    """Objets du document en erreur."""
    return [obj.Name for obj in doc.Objects if objet_casse(obj)]


def test_chaque_copie_recoit_le_percage_lie_a_l_original(document: Any) -> None:
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row())
    copies = repeat.copies_of(rep)
    assert rep.CopyMachinings is True and len(copies) == 2
    for copy in copies:
        (child,) = api.machinings_of(copy)
        assert link.origin_of(child) == origin and same_cut(source, copy)
        assert child.getEditorMode("Diameter") == ["ReadOnly"]
        assert not copy.Visibility and api.machined_part_of(copy).Visibility
    api.set_machining(origin, hole(120.0, 24.0))
    assert all(same_cut(source, copy) for copy in copies)
    source.Width = 300
    document.recompute()
    assert all(same_cut(source, copy) for copy in copies) and not broken(document)


@pytest.mark.parametrize(
    "make",
    [
        lambda part: api.make_cutout(part, api.Cutout(u=api.Anchored(api.Anchor.START, 80.0))),
        lambda part: api.make_cutout(
            part,
            api.Cutout(
                family=api.CutoutFamily.CORNER,
                corner=api.CornerParams(corners=(api.Corner.END_END,)),
            ),
        ),
    ],
    ids=["lumiere", "coin"],
)
def test_decoupes_recopiees(document: Any, make: Any) -> None:
    source = board(document)
    make(source)
    rep = api.make_repeat([source], row())
    assert removed(source) > 0
    assert all(same_cut(source, copy) for copy in repeat.copies_of(rep))


def test_contour_recopie_et_modifie(document: Any) -> None:
    source = board(document)
    start, end = api.Anchor.START, api.Anchor.END

    def contour(cut: float) -> Any:
        points = ((start, 0, start, 0), (end, 0, start, 0), (end, cut, end, 0), (start, 0, end, 0))
        return api.ContourCut(
            points=tuple(
                api.ContourPoint(api.Anchored(u, du), api.Anchored(v, dv))
                for u, du, v, dv in points
            )
        )

    origin = api.make_contour(source, contour(100.0))
    rep = api.make_repeat([source], row())
    assert all(same_cut(source, copy) for copy in repeat.copies_of(rep))
    api.set_contour(origin, contour(40.0))
    assert all(same_cut(source, copy) for copy in repeat.copies_of(rep))


def test_case_decochee_puis_cochee(document: Any) -> None:
    source = board(document)
    api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(copy_machinings=False))
    copies = repeat.copies_of(rep)
    assert rep.CopyMachinings is False and [removed(copy) for copy in copies] == [0.0, 0.0]
    by_hand = api.make_drilling(copies[0], hole(200.0, 30.0))
    api.edit_repeat(rep, row())
    assert [len(api.machinings_of(copy)) for copy in copies] == [2, 1]
    api.edit_repeat(rep, row(copy_machinings=False))
    assert api.machinings_of(copies[0]) == [by_hand]  # posé à la main : jamais touché
    assert api.machined_part_of(copies[1]) is None and copies[1].Visibility


def test_usinage_ajoute_puis_supprime_apres_coup(document: Any) -> None:
    source = board(document)
    rep = api.make_repeat([source], row())
    copies = repeat.copies_of(rep)
    first, second = api.make_drilling(source, hole()), api.make_drilling(source, hole(300.0, 16.0))
    assert all(len(api.machinings_of(copy)) == 2 and same_cut(source, copy) for copy in copies)
    api.remove_machining(first)
    assert all(len(api.machinings_of(copy)) == 1 and same_cut(source, copy) for copy in copies)
    api.remove_machining(second)
    assert all(api.machined_part_of(copy) is None for copy in copies) and not broken(document)


def test_copie_ajoutee_et_copie_retiree(document: Any) -> None:
    source = board(document)
    api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    api.edit_repeat(rep, row(3))
    copies = repeat.copies_of(rep)
    assert len(copies) == 3 and all(same_cut(source, copy) for copy in copies)
    api.make_drilling(copies[2], hole(200.0))  # posé à la main : part avec sa copie
    api.edit_repeat(rep, row(1))
    kinds = [obj.Name for obj in document.Objects if part_machining.is_part_machining(obj)]
    assert len(repeat.copies_of(rep)) == 1 and len(kinds) == 2 and not broken(document)


def test_modifier_un_usinage_recopie_est_refuse(document: Any) -> None:
    source = board(document)
    api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    (child,) = api.machinings_of(repeat.copies_of(rep)[0])
    with pytest.raises(ValueError, match="usinage d'origine"):
        api.set_machining(child, hole(10.0))
    with pytest.raises(ValueError, match="usinage d'origine"):
        api.set_machining_reference(child, api.Slot.U, board(document, "Autre"))


def test_dissocier_garde_des_usinages_libres(document: Any) -> None:
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    copy = repeat.copies_of(rep)[0]
    before = removed(copy)
    api.dissociate(rep)
    (child,) = api.machinings_of(copy)
    assert link.origin_of(child) is None and child.ExpressionEngine == []
    assert "ReadOnly" not in child.getEditorMode("Diameter")
    api.set_machining(origin, hole(50.0, 30.0))
    assert removed(copy) == pytest.approx(before) and not broken(document)


def test_piece_d_origine_supprimee_les_copies_restent_percees(document: Any) -> None:
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    copy = repeat.copies_of(rep)[0]
    before, name = removed(copy), copy.Name
    queue: list[Callable[[], None]] = []
    deferred.defer_with(queue.append)  # comme dans l'interface
    for obj in (origin, api.machined_part_of(source), source):
        document.removeObject(obj.Name)
    for job in queue:
        job()
    document.recompute()
    assert removed(document.getObject(name)) == pytest.approx(before) and not broken(document)


def test_suppression_de_l_usinage_par_freecad(document: Any) -> None:
    """Interface : les copies de l'usinage sont supprimées après l'opération de FreeCAD."""
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(2))
    queue: list[Callable[[], None]] = []
    deferred.defer_with(queue.append)
    document.removeObject(origin.Name)
    assert len(queue) == 1 and all(api.machinings_of(copy) for copy in repeat.copies_of(rep))
    queue[0]()
    assert all(api.machined_part_of(copy) is None for copy in repeat.copies_of(rep))
    assert not broken(document)


def sketch_on(doc: Any, part: Any) -> Any:
    """Rectangle de 60 x 40 à (100, 50) sur le parement de ``part``."""
    sketch = api.new_sketch_on_face(part, api.Face.Z_POS)
    corners = [App.Vector(x, y) for x, y in ((100, 50), (160, 50), (160, 90), (100, 90))]
    for start, end in zip(corners, corners[1:] + corners[:1], strict=True):
        sketch.addGeometry(Part.LineSegment(start, end))
    doc.recompute()
    return sketch


def test_decoupe_par_esquisse_au_meme_endroit_de_la_copie(document: Any) -> None:
    source = board(document, where=placement(30, 40, 90))
    sketch = sketch_on(document, source)
    api.make_sketch_cut(source, sketch)
    rep = api.make_repeat([source], row(axis="X"))
    first, second = repeat.copies_of(rep)
    assert removed(source) == pytest.approx(60 * 40 * 20)
    assert same_cut(source, first) and same_cut(source, second)
    detach_one_copy(first)
    (child,) = api.machinings_of(first)
    assert child.Sketch not in (None, sketch) and same_cut(source, first)
    document.removeObject(sketch.Name)
    document.recompute()
    assert removed(first) == pytest.approx(60 * 40 * 20) and removed(second) == 0.0


def test_empreinte_et_reference_vers_une_piece_repetee_ou_non(document: Any) -> None:
    shelf = board(document, "Etagere", (400, 200, 20))
    post = board(document, "Montant", (30, 30, 600), placement(100, 80, 0))
    post.Placement.Base.z = -100
    document.recompute()
    api.make_footprint(shelf, [post])
    api.set_machining_reference(api.make_drilling(shelf, hole(5.0)), api.Slot.U, post)
    # Le montant n'est pas répété : une étagère plus haut garde la même empreinte...
    up = api.make_repeat([shelf], row(1, 200.0, "Z"))
    (copy,) = repeat.copies_of(up)
    assert same_cut(shelf, copy) and check.ineffective_warning(up) == ""
    # ... mais plus loin il ne la traverse plus : signalé.
    api.edit_repeat(up, row(1, 1000.0, "X"))
    assert "2 usinages recopiés sont sans effet" in check.ineffective_warning(up)
    api.dissociate(up)
    document.removeObject(copy.Name)
    # Les deux répétés : chaque étagère suit le montant de sa cellule.
    both = api.make_repeat([shelf, post], row(2, 1000.0, "X"))
    shelves = repeat.copies_of(both, shelf)
    assert all(same_cut(shelf, item) for item in shelves)
    assert check.ineffective_warning(both) == ""


def test_reference_retiree_de_l_original(document: Any) -> None:
    source, other = board(document), board(document, "Autre", (50, 200, 20), placement(200, 0, 0))
    origin = api.make_drilling(source, hole(20.0))
    rep = api.make_repeat([source], row(1))
    copy = repeat.copies_of(rep)[0]
    api.set_machining_reference(origin, api.Slot.U, other)
    assert cut_centre(copy).x == pytest.approx(220.0)
    api.clear_machining_reference(origin, api.Slot.U)
    assert cut_centre(copy).x == pytest.approx(20.0) and same_cut(source, copy)


def test_membre_d_un_ensemble_repete(document: Any) -> None:
    left = board(document, "Gauche", (20, 300, 600), placement(0, 0, 0))
    right = board(document, "Droite", (20, 300, 600), placement(500, 0, 0))
    furniture, _notices = api.make_furniture([left, right])
    api.make_drilling(left, api.Drilling(face=api.Face.X_POS))
    rep = api.make_repeat([furniture], row(1, 1000.0, "X"))
    (copy,) = [item for item in repeat.copies_of(rep) if item.RepeatSource == left]
    assert same_cut(left, copy) and not broken(document)
    api.make_drilling(right, api.Drilling(face=api.Face.X_POS))
    (other,) = [item for item in repeat.copies_of(rep) if item.RepeatSource == right]
    assert same_cut(right, other) and not broken(document)


def test_repetition_dans_un_ensemble_repete(document: Any) -> None:
    first = board(document, "Tablette", (400, 200, 20))
    side = board(document, "Cote", (20, 200, 600), placement(400, 0, 0))
    inner = api.make_repeat([first], row(1, 100.0, "Z"))
    shelf = repeat.copies_of(inner)[0]
    furniture, _notices = api.make_furniture([first, side, shelf])
    outer = api.make_repeat([furniture], row(1, 1000.0, "X"))
    origin = api.make_drilling(first, hole())
    found = [item for item in repeat.copies_of(outer) if item.RepeatSource in (first, shelf)]
    assert len(found) == 2 and all(same_cut(first, item) for item in (shelf, *found))
    api.set_machining(origin, hole(150.0, 20.0))
    assert all(same_cut(first, item) for item in (shelf, *found))
    api.remove_machining(origin)
    assert not any(api.machinings_of(item) for item in (first, shelf, *found))
    assert not broken(document)


def test_annuler_retablir(document: Any) -> None:
    document.UndoMode = 1
    source = board(document)
    api.make_drilling(source, hole())
    count = len(document.Objects)
    rep = api.make_repeat([source], row(2)).Name
    document.undo()
    document.recompute()
    assert len(document.Objects) == count
    document.redo()
    document.recompute()
    copies = repeat.copies_of(document.getObject(rep))
    assert len(copies) == 2 and all(same_cut(source, copy) for copy in copies)
    assert not broken(document)


def test_reouverture(document: Any, rouvrir: Reopen) -> None:
    source = board(document)
    origin = api.make_drilling(source, hole())
    rep = api.make_repeat([source], row(1))
    names = source.Name, origin.Name, rep.Name
    doc = rouvrir(document)
    source, origin, rep = (doc.getObject(name) for name in names)
    copy = repeat.copies_of(rep)[0]
    (child,) = api.machinings_of(copy)
    assert link.origin_of(child) == origin and child.getEditorMode("Depth") == ["ReadOnly"]
    api.set_machining(origin, hole(90.0, 18.0))
    assert same_cut(source, copy) and not broken(doc)


def test_ancien_document_sans_la_propriete(document: Any, rouvrir: Reopen) -> None:
    """Répétition d'avant l'option : relue décochée, ses copies ne changent pas."""
    source = board(document)
    rep = api.make_repeat([source], row(1))
    rep.setPropertyStatus("CopyMachinings", "-ReadOnly")
    rep.removeProperty("CopyMachinings")
    names = source.Name, rep.Name
    doc = rouvrir(document)
    source, rep = (doc.getObject(name) for name in names)
    assert rep.CopyMachinings is False
    api.make_drilling(source, hole())
    assert removed(repeat.copies_of(rep)[0]) == 0.0
