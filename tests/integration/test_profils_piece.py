# SPDX-License-Identifier: LGPL-2.1-or-later
"""Profils d'arête dans un vrai document (issue #5, CH-b, ADR 0029 : B1 à B9)."""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.cadre import Cadre

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = importlib.import_module("freecad.menuiserie.api")
machined_part = importlib.import_module("freecad.menuiserie.features.machined_part")

Reopen = Callable[[Any], Any]
BOARD_VOLUME = 800.0 * 200.0 * 22.0
LENGTH = 800.0


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


# --- B1, B2, B4 : création et usinage -----------------------------------------------------


def test_un_chanfrein_retire_la_section_balayee(document: Any, board: Any) -> None:
    blank = board(document)
    profile, warnings = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 4.0)
    assert warnings == ()
    assert profile.Edges == ["Z+Y-"]
    assert (profile.Family, profile.SizeA.Value, profile.SizeB.Value) == ("Chamfer", 5.0, 4.0)
    assert profile.Shape.isNull() or not profile.Shape.Solids  # forme vide (B1)
    machined = machined_of(blank)
    assert machined.Finishes == [profile]
    assert machined.Version == 3
    assert machined.Shape.isValid()
    assert machined.Shape.Volume == pytest.approx(BOARD_VOLUME - 5.0 * 4.0 / 2 * LENGTH, rel=1e-6)
    assert not blank.Visibility  # brute masquée sous sa pièce usinée


@pytest.mark.parametrize(
    ("family", "a", "b", "area"),
    [
        ("Round", 5.0, 0.0, (1 - math.pi / 4) * 25.0),
        ("Cove", 4.0, 0.0, math.pi / 4 * 16.0),
        ("Bullnose", 5.0, 0.0, (1 - math.pi / 4) * 25.0),
        ("Beak", 4.0, 3.0, 4.0 * 3.0 + (1 - math.pi / 4) * 16.0),
        ("Ogee", 8.0, 6.0, 24.0),
    ],
)
def test_chaque_famille_retire_son_aire(
    document: Any, board: Any, family: str, a: float, b: float, area: float
) -> None:
    blank = board(document)
    api.add_edge_profile(blank, ["Z+Y-"], family, a, b)
    removed = BOARD_VOLUME - machined_of(blank).Shape.Volume
    assert removed == pytest.approx(area * LENGTH, rel=1e-4)


def test_les_quatre_aretes_du_dessus(document: Any, board: Any) -> None:
    blank = board(document)
    api.add_edge_profile(blank, [e.code for e in api_edges("Z+")], "Chamfer", 2.0)
    shape = machined_of(blank).Shape
    assert shape.isValid()
    assert len(shape.Solids) == 1
    # Chanfreins de 2 mm (aire 2 mm²) au pourtour du dessus (2 x 800 + 2 x 200 mm de long) ; les
    # recouvrements aux quatre coins sont négligeables (quelques mm³).
    assert BOARD_VOLUME - shape.Volume == pytest.approx(2.0 * 2000.0, rel=0.02)


def api_edges(face: str) -> Any:
    from freecad.menuiserie.core.edges import loop_edges

    return loop_edges(face)


def test_l_arete_cassee_est_un_quart_de_rond_de_1_mm(document: Any, board: Any) -> None:
    blank = board(document)
    api.add_edge_profile(blank, ["Z+Y-"], "Round", 1.0)
    removed = BOARD_VOLUME - machined_of(blank).Shape.Volume
    assert removed == pytest.approx((1 - math.pi / 4) * LENGTH, rel=1e-4)


def test_le_profil_suit_les_cotes_de_la_piece(document: Any, board: Any) -> None:
    blank = board(document)
    api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 5.0)
    blank.Length = 1000.0
    document.recompute()
    removed = 1000.0 * 200.0 * 22.0 - machined_of(blank).Shape.Volume
    assert removed == pytest.approx(12.5 * 1000.0, rel=1e-6)


def test_le_profil_garde_son_choix_quand_la_piece_tourne(document: Any, board: Any) -> None:
    blank = board(document)
    api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 5.0)
    blank.Placement = App.Placement(App.Vector(10, 20, 30), App.Rotation(App.Vector(0, 0, 1), 90))
    document.recompute()
    machined = machined_of(blank)
    assert machined.Placement.isSame(blank.Placement, 1e-6)
    assert machined.Shape.Volume == pytest.approx(BOARD_VOLUME - 12.5 * LENGTH, rel=1e-6)


# --- B3 : assemblages -----------------------------------------------------------------------


def test_un_profil_loin_de_l_assemblage_n_avertit_pas(cadre_assemble: Cadre) -> None:
    host = cadre_assemble.parts["M1"]
    before = cadre_assemble.volume("M1")
    _, warnings = api.add_edge_profile(host, ["Z+Y-"], "Chamfer", 2.0, 2.0)
    assert warnings == ()
    assert cadre_assemble.volume("M1") == pytest.approx(before - 2.0 * 600.0, rel=1e-4)
    assert cadre_assemble.machined("M1").Shape.isValid()


def test_le_tenon_garde_ses_aretes_vives(cadre_assemble: Cadre) -> None:
    """Un profil sur le bout de T1 ne touche pas le tenon, ajouté après (B2)."""
    guest = cadre_assemble.parts["T1"]
    tenon_volume = cadre_assemble.volume("T1") - 280.0 * 60.0 * 22.0
    api.add_edge_profile(guest, ["Z+X-", "Z+X+"], "Chamfer", 3.0, 3.0)
    removed = 280.0 * 60.0 * 22.0 + tenon_volume - cadre_assemble.volume("T1")
    assert removed == pytest.approx(2 * 4.5 * 60.0, rel=1e-3)


# --- B5, B7, B9 : refus et API ---------------------------------------------------------------


def test_piece_en_bois_boite_acceptee(document: Any) -> None:
    """Une pièce en bois dont la forme est une boîte reçoit un profil comme une pièce de bois."""
    box = document.addObject("Part::Box", "Boite")
    box.Length, box.Width, box.Height = 300.0, 100.0, 20.0
    document.recompute()
    shaped = api.make_shaped_part(box)
    before = shaped.Shape.Volume
    api.add_edge_profile(shaped, ["Z+Y-"], "Chamfer", 2.0)
    document.recompute()
    machined = machined_of(shaped)
    assert machined.isValid() and len(machined.Shape.Solids) == 1
    assert machined.Shape.Volume == pytest.approx(before - 2.0 * shaped.Length.Value, rel=1e-6)


def test_piece_en_bois_boite_tournee_acceptee(document: Any) -> None:
    """Un corps en boîte dessiné de biais (géométrie tournée, pas son placement) donne une
    pièce en bois tournée dans son repère : l'encombrement lâche d'OCC ne la fait pas refuser."""
    raw = Part.makeBox(300.0, 100.0, 20.0)
    raw.rotate(App.Vector(), App.Vector(0, 0, 1), 30.0)
    source = document.addObject("Part::Feature", "BoiteDeBiais")
    source.Shape = raw
    document.recompute()
    shaped = api.make_shaped_part(source)
    document.recompute()
    api.add_edge_profile(shaped, ["Z+Y-"], "Chamfer", 2.0)
    document.recompute()
    assert machined_of(shaped).isValid()


def test_copie_d_une_piece_en_bois_boite_acceptee(document: Any) -> None:
    """La copie d'une répétition de pièce en bois (ADR 0050) reçoit un profil comme sa source."""
    box = document.addObject("Part::Box", "Boite")
    box.Length, box.Width, box.Height = 300.0, 100.0, 20.0
    document.recompute()
    shaped = api.make_shaped_part(box)
    document.recompute()
    repeat = api.make_repeat([shaped], api.RepeatParams(count=2, step=150.0, axis="Y"))
    document.recompute()
    from freecad.menuiserie.features.repeat import copies_of

    [copy, *_] = [c for c in copies_of(repeat) if c is not shaped]
    api.add_edge_profile(copy, ["Z+Y-"], "Chamfer", 2.0)
    document.recompute()
    assert machined_of(copy).isValid()


def test_piece_en_bois_non_boite_refusee(document: Any) -> None:
    cylinder = document.addObject("Part::Cylinder", "Cylindre")
    document.recompute()
    shaped = api.make_shaped_part(cylinder)
    with pytest.raises(ValueError, match="simple boîte"):
        api.add_edge_profile(shaped, ["Z+Y-"], "Chamfer", 1.0)
    assert not [o for o in document.Objects if o.Name.startswith("EdgeProfile")]


@pytest.mark.parametrize("edges", [[], ["A+B-"], ["Z+Y-", "Z+Y-"], "Z+Y-", None])
def test_aretes_refusees_avant_toute_creation(document: Any, board: Any, edges: Any) -> None:
    blank = board(document)
    count = len(document.Objects)
    with pytest.raises(ValueError, match=r"[Aa]rête"):
        api.add_edge_profile(blank, edges, "Chamfer", 1.0)
    assert len(document.Objects) == count
    assert machined_of(blank) is None


def test_cote_trop_grande_refusee_avec_la_piece_citee(document: Any, board: Any) -> None:
    blank = board(document)
    blank.Label = "Planche"
    with pytest.raises(ValueError, match="Planche") as error:
        api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 12.0)
    assert "dessus-avant" in str(error.value)
    assert machined_of(blank) is None


def test_famille_inconnue_refusee(document: Any, board: Any) -> None:
    blank = board(document)
    with pytest.raises(ValueError, match="Spline"):
        api.add_edge_profile(blank, ["Z+Y-"], "Spline", 1.0)


def test_une_arete_a_un_seul_profil(document: Any, board: Any) -> None:
    blank = board(document)
    first, _ = api.add_edge_profile(blank, ["Z+Y-", "Z+Y+"], "Chamfer", 2.0)
    with pytest.raises(ValueError, match="Z\\+Y-"):
        api.add_edge_profile(blank, ["Z+Y-"], "Round", 3.0)
    second, _ = api.add_edge_profile(blank, ["Z+Y-"], "Round", 3.0, replace=True)
    assert first.Edges == ["Z+Y+"]
    assert second.Edges == ["Z+Y-"]
    assert api.edge_profiles_of(blank) == [first, second]
    api.add_edge_profile(blank, ["Z+Y+"], "Round", 3.0, replace=True)
    with pytest.raises(ReferenceError):  # plus aucune arête : profil supprimé
        _ = first.Name


def test_profils_d_une_piece_usinee(document: Any, board: Any) -> None:
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 2.0)
    machined = machined_of(blank)
    assert api.edge_profiles_of(machined) == [profile]
    other, _ = api.add_edge_profile(machined, ["Z-Y-"], "Chamfer", 2.0)
    assert api.edge_profiles_of(blank) == [profile, other]


# --- B4 : suppression ------------------------------------------------------------------------


def test_supprimer_le_dernier_profil_supprime_la_piece_usinee(document: Any, board: Any) -> None:
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 2.0)
    assert api.remove_edge_profile(profile) == ()
    assert machined_of(blank) is None
    assert blank.Visibility


def test_la_piece_usinee_reste_avec_ses_assemblages(cadre_assemble: Cadre) -> None:
    host = cadre_assemble.parts["M1"]
    before = cadre_assemble.volume("M1")
    profile, _ = api.add_edge_profile(host, ["Z+Y-"], "Chamfer", 2.0)
    api.remove_edge_profile(profile)
    assert cadre_assemble.machined("M1") is not None
    assert cadre_assemble.volume("M1") == pytest.approx(before, rel=1e-9)


def test_la_piece_usinee_reste_avec_un_profil_quand_l_assemblage_part(cadre: Any) -> None:
    host, guest = cadre.parts["M1"], cadre.parts["T1"]
    joint = api.make_mortise_tenon(host, guest)
    api.add_edge_profile(host, ["Z+Y-"], "Chamfer", 2.0)
    from freecad.menuiserie.features.drag_joints import remove_joints

    remove_joints([joint])
    cadre.doc.recompute()
    assert machined_of(host) is not None
    assert machined_of(guest) is None


def test_supprimer_la_piece_usinee_supprime_ses_profils(document: Any, board: Any) -> None:
    from freecad.menuiserie.features.drag_joints import delete_machined_part

    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 2.0)
    machined = machined_of(blank)
    names = (machined.Name, profile.Name, blank.Name)
    assert delete_machined_part(machined, lambda _name, _labels: True) is False
    assert all(
        document.getObject(name) is None for name in names
    )  # pièce entière, comme avec ses assemblages


def test_supprimer_le_profil_par_un_script_refuse_un_autre_objet(document: Any, board: Any) -> None:
    with pytest.raises(TypeError, match="profil d'arête"):
        api.remove_edge_profile(board(document))


# --- B8 : persistance --------------------------------------------------------------------------


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-", "Z-Y-"], "Ogee", 8.0, 6.0)
    volume = machined_of(blank).Shape.Volume
    names = (blank.Name, profile.Name, machined_of(blank).Name)
    doc = rouvrir(document)
    reopened = doc.getObject(names[1])
    assert (reopened.Edges, reopened.Family, reopened.SizeA.Value) == (
        ["Z+Y-", "Z-Y-"],
        "Ogee",
        8.0,
    )
    assert reopened.Version == 2  # 2 : arêtes natives (ADR 0063)
    assert reopened.Part == doc.getObject(names[0])
    machined = doc.getObject(names[2])
    assert machined.Finishes == [reopened]
    assert machined.Version == 3
    doc.recompute()
    assert machined.Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not [o.Name for o in doc.Objects if objet_casse(o)]


def test_ancienne_pièce_usinee_migree_sans_perte(cadre_assemble: Cadre, rouvrir: Reopen) -> None:
    machined = cadre_assemble.machined("M1")
    volume = machined.Shape.Volume
    name = machined.Name
    machined.removeProperty("Finishes")
    machined.Version = 1
    doc = rouvrir(cadre_assemble.doc)
    restored = doc.getObject(name)
    assert restored.Version == 3
    assert restored.Finishes == []
    doc.recompute()
    assert restored.Shape.Volume == pytest.approx(volume, rel=1e-9)


def test_la_forme_est_ordinaire_sans_l_atelier(document: Any, board: Any) -> None:
    """Pièce usinée : solide valide, exportable (compatibilité avec les autres ateliers)."""
    blank = board(document)
    api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 2.0)
    shape = machined_of(blank).Shape
    assert shape.isValid()
    assert shape.ShapeType in ("Solid", "Compound")
    assert len(shape.Solids) == 1


# --- Modification d'un profil (panneau de tâche) ---------------------------------------------


def test_modifier_un_profil_recalcule_la_piece(document: Any, board: Any) -> None:
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 5.0)
    warnings = api.set_edge_profile(profile, ["Z+Y-", "Z-Y-"], "Round", 4.0)
    assert warnings == ()
    assert (profile.Edges, profile.Family, profile.SizeA.Value) == (["Z+Y-", "Z-Y-"], "Round", 4.0)
    removed = BOARD_VOLUME - machined_of(blank).Shape.Volume
    assert removed == pytest.approx(2 * (1 - math.pi / 4) * 16.0 * LENGTH, rel=1e-4)


def test_modifier_un_profil_refuse_avant_d_ecrire(document: Any, board: Any) -> None:
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 5.0, 5.0)
    with pytest.raises(ValueError, match="trop grand"):
        api.set_edge_profile(profile, ["Z+Y-"], "Chamfer", 5.0, 30.0)
    assert (profile.Family, profile.SizeB.Value) == ("Chamfer", 5.0)


def test_modifier_un_profil_reprend_les_aretes_d_un_autre(document: Any, board: Any) -> None:
    blank = board(document)
    other, _ = api.add_edge_profile(blank, ["Z-Y-"], "Chamfer", 2.0)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Chamfer", 2.0)
    with pytest.raises(ValueError, match="Z-Y-"):
        api.set_edge_profile(profile, ["Z+Y-", "Z-Y-"], "Chamfer", 2.0)
    api.set_edge_profile(profile, ["Z+Y-", "Z-Y-"], "Chamfer", 2.0, replace=True)
    with pytest.raises(ReferenceError):
        _ = other.Name


def test_profil_sur_l_hote_d_un_onglet_reste_jointif(document: Any) -> None:
    """Revue M4 : un profil sur toutes les arêtes de l'hôte ne crée ni chevauchement ni second
    morceau avec la pièce invitée d'un onglet."""
    from freecad.menuiserie.core.edges import all_edges
    from tests.integration.types_assemblages import MITER, build

    montage = build(document, MITER, frame=App.Placement())
    before = machined_of(montage.host).Shape.Volume
    api.add_edge_profile(montage.host, [e.code for e in all_edges()], "Chamfer", 1.0)
    document.recompute()
    host = machined_of(montage.host).Shape
    guest = machined_of(montage.guest).Shape
    assert host.isValid() and len(host.Solids) == 1
    assert host.common(guest).Volume == pytest.approx(0, abs=1e-6)
    assert host.Volume < before


def test_profil_de_version_1_migre_sans_perte(document: Any, board: Any, rouvrir: Reopen) -> None:
    """Un profil du jalon 1 (sans ``EdgeRefs``) se rouvre en version 2, ses codes intacts."""
    blank = board(document)
    profile, _ = api.add_edge_profile(blank, ["Z+Y-"], "Round", 2.0)
    volume = machined_of(blank).Shape.Volume
    name, blank_name = profile.Name, blank.Name
    profile.removeProperty("EdgeRefs")
    profile.Version = 1
    doc = rouvrir(document)
    restored = doc.getObject(name)
    assert restored.Version == 2
    assert not restored.EdgeRefs
    assert list(restored.Edges) == ["Z+Y-"]
    doc.recompute()
    assert machined_of(doc.getObject(blank_name)).Shape.Volume == pytest.approx(volume, rel=1e-9)


# --- B3 : un profil qui touche un assemblage avertit, sans rien refuser ----------------------


def test_profil_sur_l_arete_d_un_assemblage_avertit(cadre: Cadre) -> None:
    """Le montant M1 reçoit la mortaise de T1 par sa face arrière (y = 60) : un gros chanfrein
    sur l'arête dessus-arrière (``Z+Y+``) coupe la zone de la mortaise (ADR 0029, B3). Un profil
    occupe au plus la moitié de chaque face de M1 (30 mm sur le dessus, 11 mm sur la face arrière :
    22 / 2) ; 10 mm entame la mortaise (z de 7,5 à 14,5 mm, face arrière en y = 60)."""
    joint = cadre.assemble_pair("M1", "T1")
    blank = cadre.parts["M1"]
    profile, warnings = api.add_edge_profile(blank, ["Z+Y+"], "Chamfer", 10.0, 10.0)
    assert len(warnings) == 1
    assert profile.Label in warnings[0]
    assert joint.Label in warnings[0]
    assert "touche l'assemblage" in warnings[0]
    machined = machined_of(blank)
    assert machined.Finishes == [profile]  # jamais un refus : le profil est créé
    assert machined.Shape.isValid()
    assert not objet_casse(joint)


def test_profil_loin_de_l_assemblage_n_avertit_pas(cadre: Cadre) -> None:
    """Même chanfrein (10 mm) sur l'arête dessus-avant (``Z+Y-``) : la mortaise (y de 20 à 60)
    n'est pas touchée."""
    cadre.assemble_pair("M1", "T1")
    _profile, warnings = api.add_edge_profile(cadre.parts["M1"], ["Z+Y-"], "Chamfer", 10.0, 10.0)
    assert warnings == ()


def test_avertissement_du_profil_dans_la_vue_rapport(cadre: Cadre, vue_rapport: Any) -> None:
    cadre.assemble_pair("M1", "T1")
    api.add_edge_profile(cadre.parts["M1"], ["Z+Y+"], "Chamfer", 10.0, 10.0)
    assert any("touche l'assemblage" in text for text in vue_rapport.de_niveau("Warning"))
