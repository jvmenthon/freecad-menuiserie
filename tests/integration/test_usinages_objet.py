# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objet « Usinage » (``PartMachining``) et pièce usinée en version 3 dans un vrai document
(lot U-c, ADR 0083) : forme et volume enlevé, ordre des opérations, cotes ancrées qui suivent la
pièce, usinage impossible sans blocage, graphe sans cycle, annulation, réouverture, migration
v2 → v3 et ouverture sans l'atelier."""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from freecad.menuiserie.features.part_machining_schema import MODEL_VERSION
from tests.etat_objets import objet_casse
from tests.integration.cadre import RAIL_VOLUME, Cadre
from tests.integration.test_assemblages_compatibilite import assert_opens_without_workbench

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = pytest.importorskip("freecad.menuiserie.api")
create_module = pytest.importorskip("freecad.menuiserie.features.part_machining_create")
plans_module = pytest.importorskip("freecad.menuiserie.features.machined_plans")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
HOLE_10 = api.Drilling(params=api.HoleParams(diameter=10.0))
CYLINDER_10 = math.pi * 25.0  # aire d'un trou de 10 mm


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    """Volume enlevé à la planche de 800 x 200 x 22 par tous ses usinages."""
    return BOARD_VOLUME - float(machined_of(blank).Shape.Volume)


def machinings(document: Any) -> list[Any]:
    return [obj for obj in document.Objects if obj.Name.startswith("PartMachining")]


# --- création et forme -------------------------------------------------------------------------


def test_un_trou_debouchant_retire_un_cylindre(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    machined = machined_of(blank)
    assert drilling.TypeId == "Part::FeaturePython"
    assert drilling.Proxy.TYPE == "Menuiserie::PartMachining"
    assert (drilling.Label, drilling.Version) == ("Usinage", MODEL_VERSION)
    assert drilling.Part == blank
    assert drilling.Shape.isNull() or not drilling.Shape.Solids  # forme vide
    assert machined.Machinings == [drilling]
    assert machined.Version == 3
    assert machined.Shape.isValid() and len(machined.Shape.Solids) == 1
    assert removed(blank) == pytest.approx(CYLINDER_10 * THICKNESS, rel=1e-6)
    assert not blank.Visibility  # brute masquée sous sa pièce usinée
    assert not [obj.Name for obj in document.Objects if objet_casse(obj)]


def test_un_trou_borgne_s_arrete_a_sa_profondeur(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=10.0, depth=10.0)))
    assert removed(blank) == pytest.approx(CYLINDER_10 * 10.0, rel=1e-6)


def test_un_trou_lame(document: Any, board: Any) -> None:
    blank = board(document)
    params = api.HoleParams(8.0, 0.0, counterbore_diameter=16.0, counterbore_depth=4.0)
    api.make_drilling(blank, api.Drilling(api.HoleFamily.COUNTERBORE, params=params))
    assert removed(blank) == pytest.approx(math.pi * (16.0 * THICKNESS + 48.0 * 4.0), rel=1e-6)


def test_un_percage_sur_un_chant(document: Any, board: Any) -> None:
    blank = board(document)
    where = api.Drilling(
        face=api.Face.Y_POS,
        u=api.Anchored(api.Anchor.START, 100.0),
        params=api.HoleParams(diameter=8.0, depth=50.0),
    )
    api.make_drilling(blank, where)
    assert removed(blank) == pytest.approx(math.pi * 16.0 * 50.0, rel=1e-6)
    assert not machined_of(blank).Shape.isInside(App.Vector(100, 190, 11), 1e-6, True)


def test_une_lumiere_par_defaut(document: Any, board: Any) -> None:
    blank = board(document)
    cutout = api.make_cutout(blank)
    assert cutout.Family == "opening"
    assert removed(blank) == pytest.approx(100.0 * 50.0 * THICKNESS, rel=1e-6)


def test_une_encoche_au_coin(document: Any, board: Any) -> None:
    blank = board(document)
    notch = api.Cutout(
        family=api.CutoutFamily.NOTCH,
        notch=api.NotchParams(length=50.0, width=30.0, side=api.NotchSide.START_START),
    )
    api.make_cutout(blank, notch)
    assert removed(blank) == pytest.approx(50.0 * 30.0 * THICKNESS, rel=1e-6)


def test_une_serie_est_un_seul_objet(document: Any, board: Any) -> None:
    blank = board(document)
    series = api.Series(api.SeriesKind.LINE, api.SeriesDirection.U, api.Spacing(4, 64.0))
    api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 100.0), series=series))
    assert len(machinings(document)) == 1
    assert removed(blank) == pytest.approx(4 * math.pi * 16.0 * THICKNESS, rel=1e-6)


def test_le_systeme_32(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank, api.system32(api.Face.Z_POS, 5))
    assert (drilling.SeriesKind, drilling.CountU, drilling.StepU.Value) == ("line", 5, 32.0)
    assert removed(blank) == pytest.approx(5 * math.pi * 6.25 * 12.0, rel=1e-6)


def test_deux_usinages_sont_deux_objets_d_une_meme_piece_usinee(document: Any, board: Any) -> None:
    blank = board(document)
    first = api.make_drilling(blank, HOLE_10)
    second = api.make_cutout(machined_of(blank))  # aussi depuis la pièce usinée
    machined = machined_of(blank)
    assert machined.Machinings == [first, second]
    assert api.machinings_of(blank) == api.machinings_of(machined) == [first, second]
    assert len(machinings(document)) == 2


# --- cotes ancrées, expressions, placement ----------------------------------------------------


def test_une_cote_depuis_la_fin_suit_l_allongement(document: Any, board: Any) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.END, 50.0), params=api.HoleParams(10.0))
    api.make_drilling(blank, where)
    blank.Length = 1000.0
    document.recompute()
    shape = machined_of(blank).Shape
    assert not shape.isInside(App.Vector(950, 100, 11), 1e-6, True)  # toujours à 50 mm du bout
    assert shape.isInside(App.Vector(850, 100, 11), 1e-6, True)
    assert 1000.0 * WIDTH * THICKNESS - shape.Volume == pytest.approx(
        CYLINDER_10 * THICKNESS, rel=1e-6
    )


def test_le_decalage_accepte_une_expression(document: Any, board: Any) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 10.0), params=api.HoleParams(10.0))
    drilling = api.make_drilling(blank, where)
    drilling.setExpression("UOffset", f"{blank.Name}.Length / 4")
    document.recompute()
    assert not machined_of(blank).Shape.isInside(App.Vector(200, 100, 11), 1e-6, True)
    blank.Length = 1000.0
    document.recompute()
    assert not machined_of(blank).Shape.isInside(App.Vector(250, 100, 11), 1e-6, True)
    assert machined_of(blank).Shape.isInside(App.Vector(200, 100, 11), 1e-6, True)


def test_l_usinage_suit_la_piece_qui_tourne(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 100.0)))
    blank.Placement = App.Placement(App.Vector(10, 20, 30), App.Rotation(App.Vector(0, 0, 1), 90))
    document.recompute()
    machined = machined_of(blank)
    assert machined.Placement.isSame(blank.Placement, 1e-6)
    assert removed(blank) == pytest.approx(math.pi * 16.0 * THICKNESS, rel=1e-6)
    centre = blank.Placement.multVec(App.Vector(100, 100, 11))
    assert not machined.Shape.isInside(centre, 1e-6, True)


def test_le_percage_traverse_un_tenon_rapporte(cadre_assemble: Cadre) -> None:
    """Usinages après les assemblages : le trou coupe aussi le tenon rapporté (hors de la
    boîte de la traverse), sur son épaisseur de 7 mm."""
    rail = cadre_assemble.parts["T1"]
    where = api.Drilling(u=api.Anchored(api.Anchor.START, -4.0), params=api.HoleParams(10.0))
    api.make_drilling(rail, where)
    inside_box = 25.0 * math.acos(0.8) - 4.0 * 3.0  # segment de disque en x >= 0 (flèche 1 mm)
    in_tenon = CYLINDER_10 - inside_box
    expected = RAIL_VOLUME - (inside_box * THICKNESS + in_tenon * 7.0)
    assert cadre_assemble.volume("T1") == pytest.approx(expected, rel=1e-4)
    assert cadre_assemble.machined("T1").Shape.isValid()


def test_un_usinage_de_contour_ne_coupe_pas_le_tenon(cadre_assemble: Cadre) -> None:
    rail = cadre_assemble.parts["T1"]
    notch = api.Cutout(
        family=api.CutoutFamily.NOTCH,
        notch=api.NotchParams(length=20.0, width=20.0, side=api.NotchSide.START_START),
    )
    api.make_cutout(rail, notch)
    assert cadre_assemble.volume("T1") == pytest.approx(RAIL_VOLUME - 20.0 * 20.0 * 22.0, rel=1e-6)


# --- modification, suppression ---------------------------------------------------------------


def test_modifier_un_usinage_recalcule_la_piece(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    api.set_machining(drilling, api.Drilling(params=api.HoleParams(diameter=20.0)))
    assert drilling.Diameter.Value == 20.0
    assert removed(blank) == pytest.approx(math.pi * 100.0 * THICKNESS, rel=1e-6)
    with pytest.raises(ValueError, match="hors de la pièce"):
        api.set_machining(drilling, api.Drilling(u=api.Anchored(api.Anchor.START, 5000.0)))
    assert drilling.Diameter.Value == 20.0  # refus avant toute écriture


def test_supprimer_le_dernier_usinage_supprime_la_piece_usinee(document: Any, board: Any) -> None:
    blank = board(document)
    first = api.make_drilling(blank, HOLE_10)
    second = api.make_cutout(blank)
    api.remove_machining(first)
    assert machined_of(blank).Machinings == [second]
    api.remove_machining(second)
    assert machined_of(blank) is None
    assert blank.Visibility
    assert machinings(document) == []


def test_la_piece_usinee_avec_usinage_ne_se_supprime_pas_seule(document: Any, board: Any) -> None:
    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    with pytest.raises(ValueError, match="usinages"):
        api.remove_machined_part(machined_of(blank))


def test_supprimer_la_piece_usinee_avec_ses_usinages(document: Any, board: Any) -> None:
    from freecad.menuiserie.features.drag_joints import delete_machined_part

    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    machined = machined_of(blank)
    refused = delete_machined_part(machined, lambda _name, _labels: False)
    assert refused is False and machined_of(blank) is not None  # refus : rien ne change
    names = (blank.Name, machined.Name)
    delete_machined_part(machined, lambda _name, labels: len(labels) == 1)
    assert machinings(document) == []
    # la pièce part avec ses usinages : ne plus toucher aux objets supprimés
    assert all(document.getObject(name) is None for name in names)


def test_annuler_et_retablir(document: Any, board: Any) -> None:
    document.UndoMode = 1
    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    name = machinings(document)[0].Name
    document.undo()  # un seul Ctrl+Z : usinage et pièce usinée disparaissent
    assert machinings(document) == [] and machined_of(blank) is None
    assert blank.Visibility
    document.redo()
    assert document.getObject(name) is not None
    assert machined_of(blank).Machinings == [document.getObject(name)]


# --- refus et erreurs -------------------------------------------------------------------------


def test_usinage_impossible_refuse_avant_toute_creation(document: Any, board: Any) -> None:
    blank = board(document)
    count = len(document.Objects)
    far = api.Drilling(u=api.Anchored(api.Anchor.START, 5000.0))
    with pytest.raises(ValueError, match="hors de la pièce"):
        api.make_drilling(blank, far)
    deep = api.Cutout(depth=100.0)
    with pytest.raises(ValueError, match="profondeur"):
        api.make_cutout(blank, deep)
    assert len(document.Objects) == count and machined_of(blank) is None
    assert blank.Visibility


def test_ce_qui_n_est_pas_une_piece_est_refuse(document: Any) -> None:
    box = document.addObject("Part::Box", "Boite")
    with pytest.raises(TypeError, match="pièce de bois"):
        api.make_drilling(box, HOLE_10)
    with pytest.raises(TypeError, match="Drilling"):
        api.make_drilling(box, api.Cutout())


def test_plafond_d_usinages_par_piece(
    document: Any, board: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(create_module, "MAX_MACHININGS", 2)
    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 100.0)))
    with pytest.raises(ValueError, match="2 usinages"):
        api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 200.0)))
    assert len(machinings(document)) == 2


def test_trop_d_usinages_au_recalcul_met_la_piece_usinee_en_erreur(
    document: Any, board: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 100.0)))
    monkeypatch.setattr(plans_module, "MAX_MACHININGS", 1)
    machined = machined_of(blank)
    machined.touch()
    document.recompute()
    assert not machined.isValid()


def test_un_usinage_hors_de_la_piece_ne_bloque_pas_la_piece(
    document: Any, board: Any, vue_rapport: Any
) -> None:
    blank = board(document)
    api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 500.0)))
    good = api.make_drilling(blank, api.Drilling(u=api.Anchored(api.Anchor.START, 100.0)))
    blank.Length = 300.0
    document.recompute()
    machined = machined_of(blank)
    assert machined.isValid() and machined.Shape.isValid()
    assert good.isValid()
    assert 300.0 * WIDTH * THICKNESS - machined.Shape.Volume == pytest.approx(
        math.pi * 16.0 * THICKNESS, rel=1e-6
    )
    assert [text for text in vue_rapport.de_niveau("Warning") if "ignoré" in text]
    assert not [obj.Name for obj in document.Objects if "Invalid" in obj.State]


def test_pas_de_cycle_dans_le_graphe(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    machined = machined_of(blank)
    assert drilling.OutList == [blank]
    assert set(machined.OutList) == {blank, drilling}
    assert machined not in drilling.OutListRecursive
    assert drilling not in blank.OutListRecursive and machined not in blank.OutListRecursive
    document.recompute()
    assert not [obj.Name for obj in document.Objects if objet_casse(obj)]


# --- persistance -------------------------------------------------------------------------------


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    series = api.Series(
        api.SeriesKind.GRID, api.SeriesDirection.U, api.Spacing(2, 40.0), api.Spacing(2, 40.0)
    )
    drilling = api.make_drilling(
        blank,
        api.Drilling(
            api.HoleFamily.COUNTERSINK,
            api.Face.Z_NEG,
            api.Anchored(api.Anchor.END, 60.0),
            api.Anchored(api.Anchor.START, 30.0),
            api.HoleParams(6.0, 0.0, countersink_diameter=12.0, countersink_angle=100.0),
            series,
        ),
    )
    cutout = api.make_cutout(
        blank,
        api.Cutout(
            shape=api.ShapeKind.POINTS,
            params=api.ShapeParams(
                points=(api.Vertex(0, 0), api.Vertex(60, 0, 5.0), api.Vertex(30, 40))
            ),
            u=api.Anchored(api.Anchor.START, 300.0),
        ),
    )
    volume = machined_of(blank).Shape.Volume
    names = (drilling.Name, cutout.Name, machined_of(blank).Name, blank.Name)
    doc = rouvrir(document)
    reopened = doc.getObject(names[0])
    assert (reopened.Family, reopened.Face, reopened.UReference) == ("countersink", "Z-", "end")
    assert (reopened.UOffset.Value, reopened.VReference, reopened.VOffset.Value) == (
        60.0,
        "start",
        30.0,
    )
    assert (reopened.Diameter.Value, reopened.CountersinkDiameter.Value) == (6.0, 12.0)
    assert reopened.CountersinkAngle.Value == 100.0
    assert (reopened.SeriesKind, reopened.CountU, reopened.StepV.Value) == ("grid", 2, 40.0)
    assert reopened.Version == 7 and reopened.Part == doc.getObject(names[3])
    points = doc.getObject(names[1]).ShapePoints
    assert [(p.x, p.y, p.z) for p in points] == [(0, 0, 0), (60, 0, 5.0), (30, 40, 0)]
    machined = doc.getObject(names[2])
    assert machined.Version == 3
    assert machined.Machinings == [reopened, doc.getObject(names[1])]
    doc.recompute()
    assert machined.Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not [obj.Name for obj in doc.Objects if objet_casse(obj)]


def test_piece_usinee_de_version_2_migree_sans_perte(
    cadre_assemble: Cadre, rouvrir: Reopen
) -> None:
    machined = cadre_assemble.machined("M1")
    volume = machined.Shape.Volume
    name = machined.Name
    machined.removeProperty("Machinings")
    machined.Version = 2
    doc = rouvrir(cadre_assemble.doc)
    restored = doc.getObject(name)
    assert restored.Version == 3
    assert restored.Machinings == []
    doc.recompute()
    assert restored.Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not [obj.Name for obj in doc.Objects if objet_casse(obj)]


def test_piece_usinee_migree_recoit_ses_premiers_usinages(
    cadre_assemble: Cadre, rouvrir: Reopen
) -> None:
    machined = cadre_assemble.machined("M1")
    name = machined.Name
    machined.removeProperty("Machinings")
    machined.Version = 2
    doc = rouvrir(cadre_assemble.doc)
    blank = doc.getObject(name).Base
    before = doc.getObject(name).Shape.Volume
    api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=10.0)))
    assert before - doc.getObject(name).Shape.Volume == pytest.approx(CYLINDER_10 * 22.0, rel=1e-4)


def test_enumeration_ajoutee_par_une_version_plus_recente(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    """Une valeur d'énumération inconnue (document d'une version plus récente) ne casse pas la
    réouverture : la liste est réécrite à celle de l'atelier."""
    blank = board(document)
    drilling = api.make_drilling(blank, HOLE_10)
    name = drilling.Name
    drilling.Family = ["hole", "counterbore", "countersink", "opening", "futur"]
    doc = rouvrir(document)
    restored = doc.getObject(name)
    families = restored.getEnumerationsOfProperty("Family")
    assert "futur" not in families
    assert families[:4] == ["hole", "counterbore", "countersink", "opening"]
    assert len(families) == len(set(families)) > 4


def test_document_ouvert_sans_l_atelier(document: Any, board: Any, tmp_path: Path) -> None:
    blank = board(document)
    api.make_drilling(blank, HOLE_10)
    api.make_cutout(blank, api.Cutout(u=api.Anchored(api.Anchor.START, 300.0)))
    machined = machined_of(blank)
    expected = {machined.Name: machined.Shape.Volume}
    assert_opens_without_workbench(document, expected, tmp_path)
