# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour modifiable de la pièce dans un vrai document (lot U-g, spécification § 5 ter et § 13,
ADR 0083 décision 7) : volume enlevé hors du contour (biseau, arrondi, contre-parement), points
ancrés qui suivent une pièce qui s'allonge, borne à la brute (un tenon n'est jamais enlevé),
contour refusé (hors de la brute, qui se recoupe), annulation, plan et débit, réouverture et
migration de l'usinage de la version 4 à la version 5."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import pytest

from freecad.menuiserie.features.part_machining_schema import MODEL_VERSION
from tests.etat_objets import objet_casse
from tests.integration.cadre import RAIL_VOLUME, build_frame

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
CHAMFER_VOLUME = 50.0 * 50.0 / 2 * THICKNESS  # biseau de 50 x 50 au coin (fin, fin)


def at(u: float, v: float, radius: float = 0.0) -> Any:
    """Point ancré sur le début de chaque axe."""
    return api.ContourPoint(
        api.Anchored(api.Anchor.START, u), api.Anchored(api.Anchor.START, v), radius
    )


def from_end(u: float, v: float) -> Any:
    """Point à ``u`` mm du bout et ``v`` mm du chant, mesurés depuis la fin des deux axes."""
    return api.ContourPoint(api.Anchored(api.Anchor.END, u), api.Anchored(api.Anchor.END, v))


def chamfer(length: float = LENGTH, width: float = WIDTH, size: float = 50.0) -> Any:
    """Contour qui coupe le coin (fin, fin) en biseau de ``size`` mm."""
    return api.ContourCut(
        (
            at(0, 0),
            at(length, 0),
            at(length, width - size),
            at(length - size, width),
            at(0, width),
        )
    )


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    return BOARD_VOLUME - float(machined_of(blank).Shape.Volume)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


# --- forme ------------------------------------------------------------------------------------


def test_contour_neuf_n_enleve_rien(document: Any, board: Any) -> None:
    blank = board(document)
    contour = api.make_contour(blank)
    assert (contour.Family, contour.Version, contour.Face) == ("contour", MODEL_VERSION, "Z+")
    assert len(contour.ShapePoints) == 4 and len(contour.ContourAnchors) == 4
    assert api.contour_machining(blank) == contour
    assert api.machining_contour(contour) == api.ContourCut()
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)
    assert not_broken(document)


def test_un_biseau_enleve_un_triangle_sur_toute_l_epaisseur(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_contour(blank, chamfer())
    machined = machined_of(blank)
    assert machined.Shape.isValid() and len(machined.Shape.Solids) == 1
    assert removed(blank) == pytest.approx(CHAMFER_VOLUME, rel=1e-6)
    assert not machined.Shape.isInside(App.Vector(795.0, 195.0, 11.0), 1e-6, True)
    assert machined.Shape.isInside(App.Vector(700.0, 195.0, 11.0), 1e-6, True)


def test_le_contre_parement_enleve_le_meme_volume(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_contour(blank, api.ContourCut(chamfer().points, api.Face.Z_NEG))
    assert removed(blank) == pytest.approx(CHAMFER_VOLUME, rel=1e-6)


def test_un_sommet_arrondi_enleve_la_part_hors_de_l_arc(document: Any, board: Any) -> None:
    blank = board(document)
    points = (at(0, 0, 40.0), at(LENGTH, 0), at(LENGTH, WIDTH), at(0, WIDTH))
    api.make_contour(blank, api.ContourCut(points))
    corner = (40.0**2 - math.pi * 40.0**2 / 4) * THICKNESS
    assert removed(blank) == pytest.approx(corner, rel=1e-4)


def test_un_contour_a_l_interieur_enleve_le_pourtour(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_contour(blank, api.ContourCut((at(50, 50), at(750, 50), at(750, 150), at(50, 150))))
    assert removed(blank) == pytest.approx((LENGTH * WIDTH - 700.0 * 100.0) * THICKNESS, rel=1e-6)
    assert len(machined_of(blank).Shape.Solids) == 1


def test_les_points_ancres_sur_la_fin_suivent_la_piece(document: Any, board: Any) -> None:
    blank = board(document)
    start, end = api.Anchored(api.Anchor.START, 0.0), api.Anchored(api.Anchor.END, 0.0)
    corner = api.ContourCut(
        (
            api.ContourPoint(start, start),
            api.ContourPoint(end, start),
            api.ContourPoint(end, api.Anchored(api.Anchor.END, 50.0)),
            api.ContourPoint(api.Anchored(api.Anchor.END, 50.0), end),
            api.ContourPoint(start, end),
        )
    )
    api.make_contour(blank, corner)
    assert removed(blank) == pytest.approx(CHAMFER_VOLUME, rel=1e-6)
    blank.Length = 1000.0
    document.recompute()  # le biseau reste de 50 x 50 : ses points sont à 50 mm de la fin
    assert BOARD_VOLUME * 1000.0 / LENGTH - float(machined_of(blank).Shape.Volume) == (
        pytest.approx(CHAMFER_VOLUME, rel=1e-6)
    )
    assert not_broken(document)


def test_la_matiere_enlevee_reste_dans_la_brute_un_tenon_n_est_pas_touche(document: Any) -> None:
    cadre = build_frame(document)
    cadre.assemble()
    assert cadre.volume("T1") == pytest.approx(RAIL_VOLUME, rel=1e-6)  # avec ses deux tenons
    api.make_contour(
        cadre.parts["T1"],
        api.ContourCut((at(0, 0), at(280, 0), at(280, 30), at(250, 60), at(0, 60))),
    )
    assert cadre.volume("T1") == pytest.approx(RAIL_VOLUME - 30.0 * 30.0 / 2 * 22.0, rel=1e-6)
    assert not_broken(document)


# --- refus -----------------------------------------------------------------------------------


def test_point_hors_de_la_brute_refuse_sans_rien_creer(document: Any, board: Any) -> None:
    blank = board(document)
    with pytest.raises(ValueError, match="hors de la pièce"):
        api.make_contour(blank, api.ContourCut((at(0, 0), at(900, 0), at(800, 200))))
    assert machined_of(blank) is None


def test_contour_qui_se_recoupe_refuse_et_la_derniere_forme_est_gardee(
    document: Any, board: Any
) -> None:
    blank = board(document)
    contour = api.make_contour(blank, chamfer())
    bowtie = api.ContourCut((at(0, 0), at(800, 200), at(800, 0), at(0, 200)))
    with pytest.raises(ValueError, match="contour est impossible"):
        api.set_contour(contour, bowtie)
    assert api.machining_contour(contour) == chamfer()
    assert removed(blank) == pytest.approx(CHAMFER_VOLUME, rel=1e-6)


def test_set_contour_refuse_un_usinage_qui_n_est_pas_un_contour(document: Any, board: Any) -> None:
    drilling = api.make_drilling(board(document))
    with pytest.raises(TypeError, match="n'est pas un contour"):
        api.set_contour(drilling, chamfer())
    with pytest.raises(TypeError, match="contour"):
        api.make_contour(board(document), api.Drilling())


# --- modification, annulation, plan et débit -------------------------------------------------


def test_deplacer_un_point_recalcule_la_pieces(document: Any, board: Any) -> None:
    blank = board(document)
    contour = api.make_contour(blank, chamfer())
    api.set_contour(contour, chamfer(size=100.0))
    assert removed(blank) == pytest.approx(100.0 * 100.0 / 2 * THICKNESS, rel=1e-6)


def test_annuler_le_contour(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank = board(document)
    api.make_contour(blank, chamfer())
    document.undo()
    document.recompute()
    assert machined_of(blank) is None
    document.redo()
    document.recompute()
    assert removed(blank) == pytest.approx(CHAMFER_VOLUME, rel=1e-6)


def test_plan_et_debit(document: Any, board: Any) -> None:
    from freecad.menuiserie.core.machining import ToolingKind, machining_text
    from freecad.menuiserie.features.cutlist_parts import machining_counts_of
    from freecad.menuiserie.features.part_machining import description_of_machining

    blank = board(document)
    contour = api.make_contour(blank, chamfer())
    assert machining_text(description_of_machining(contour)) == "contour à 5 points (Parement)"
    [count] = machining_counts_of(blank)
    assert (count.kind, count.count) == (ToolingKind.CONTOUR, 1)
    assert blank.Length.Value == LENGTH  # le débit garde la brute


# --- persistance -----------------------------------------------------------------------------


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    cut = api.ContourCut((at(0, 0, 30.0), from_end(0, 200), from_end(0, 0), at(0, 200)))
    contour = api.make_contour(blank, cut)
    volume = machined_of(blank).Shape.Volume
    names = (blank.Name, contour.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == MODEL_VERSION and restored.Family == "contour"
    assert list(restored.ContourAnchors) == ["start:start", "end:end", "end:end", "start:start"]
    assert api.machining_contour(restored) == cut
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not_broken(doc)


def test_usinage_de_version_4_migre_sans_perte(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 40.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    volume = machined_of(blank).Shape.Volume
    drilling.removeProperty("ContourAnchors")
    drilling.Version = 4
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == MODEL_VERSION
    assert "ContourAnchors" in restored.PropertiesList and list(restored.ContourAnchors) == []
    assert "contour" in restored.getEnumerationsOfProperty("Family")
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not_broken(doc)
    api.make_contour(doc.getObject(names[0]), chamfer())  # un contour se pose après migration
    assert machined_of(doc.getObject(names[0])).Shape.Volume < volume
