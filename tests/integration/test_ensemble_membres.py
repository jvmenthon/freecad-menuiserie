# SPDX-License-Identifier: LGPL-2.1-or-later
"""Membres d'un ensemble : ajout, retrait, refus, « Relier », sous-ensembles (J4b', N8, N11)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import raison_casse
from tests.integration.bureau import LAYOUT, Bureau, build_parts
from tests.integration.cadre import stale_or_invalid

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

MEMBER_PROPERTIES = {
    "Furniture",
    "PositionMode",
    "FixedLeft",
    "FixedRight",
    "FixedFront",
    "FixedBack",
    "FixedBottom",
    "FixedTop",
    "Locked",
    "FurnitureBindings",
}


def snapshot(bureau: Bureau, *furnitures: Any) -> dict[str, Any]:
    """Propriétés et expressions des ensembles et de leurs pièces, boîtes des pièces."""
    chosen = furnitures or (bureau.furniture,)
    objects = {f"F{index}": furniture for index, furniture in enumerate(chosen)}
    objects.update(bureau.parts)
    result: dict[str, Any] = {
        name: (sorted(obj.PropertiesList), list(obj.ExpressionEngine))
        for name, obj in objects.items()
    }
    result["boxes"] = [str(part.Shape.BoundBox) for part in bureau.parts.values()]
    return result


# --- N8 : ajout et retrait ------------------------------------------------------------------


def test_ajout_sans_toucher_aux_membres_presents(document: Any) -> None:
    bureau = build_parts(document)
    furniture, _ = api.make_furniture([bureau.parts[m] for m in ("P", "JG", "JD")], "Bureau")
    api.set_member_options(bureau.parts["JG"], fixed={"Back": False})
    joue = bureau.expressions("JG")
    assert api.add_to_furniture(furniture, [bureau.parts["V"]]) == ()
    assert bureau.expressions("JG") == joue
    assert bureau.parts["JG"].FixedBack is False
    assert bureau.expressions("V") == bureau.expected["V"]
    assert api.furniture_of(bureau.parts["V"]) == furniture


def test_une_piece_ajoutee_hors_de_la_boite_l_agrandit(document: Any) -> None:
    """ADR 0049 : la boîte suit l'enveloppe des membres ; ceux qui étaient là ne bougent pas."""
    inside = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    outside = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    outside.Placement.Base = App.Vector(0.0, 500.0, 0.0)
    document.recompute()
    furniture, _ = api.make_furniture([inside], "Cadre")
    assert (furniture.Width.Value, furniture.Depth.Value) == (600.0, 60.0)
    place = inside.getGlobalPlacement()
    api.add_to_furniture(furniture, [outside])
    assert (furniture.Width.Value, furniture.Depth.Value) == (600.0, 560.0)
    assert furniture.Height.Value == 22.0
    assert inside.getGlobalPlacement().isSame(place, 1e-9)
    assert not stale_or_invalid(document)
    furniture.Depth = 660.0  # les deux membres restent reliés à la boîte agrandie
    document.recompute()
    assert not stale_or_invalid(document)


def test_une_piece_ajoutee_recale_la_boite_sans_marge(document: Any) -> None:
    """ADR 0065 point 5 (jv, 2026-11-17 : « elle doit toujours englober ses composants mais sans
    marges ») : une marge donnée à la boîte disparaît à l'ajout, elle rétrécit."""
    first = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    second = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    second.Placement.Base = App.Vector(0.0, 100.0, 0.0)
    document.recompute()
    furniture, _ = api.make_furniture([first], "Cadre")
    first.Locked = True  # la pièce garde ses cotes : la profondeur ajoute une marge
    furniture.Depth = 1000.0
    document.recompute()
    assert first.Width.Value == 60.0
    api.add_to_furniture(furniture, [second])
    assert furniture.Depth.Value == 160.0
    assert not stale_or_invalid(document)


def test_une_piece_retiree_fait_retrecir_la_boite(document: Any) -> None:
    """ADR 0065 point 5 : la boîte de l'ensemble quitté se recale sur les membres qui restent ;
    ceux-ci ne bougent pas."""
    first = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    second = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    second.Placement.Base = App.Vector(0.0, 500.0, 0.0)
    document.recompute()
    furniture, _ = api.make_furniture([first, second], "Cadre")
    assert furniture.Depth.Value == 560.0
    place = first.getGlobalPlacement()
    api.remove_from_furniture([second])
    assert furniture.Depth.Value == 60.0
    assert first.getGlobalPlacement().isSame(place, 1e-9)
    assert not stale_or_invalid(document)


def test_piece_changee_d_ensemble_recale_les_deux_boites(document: Any) -> None:
    """ADR 0065 point 5 : l'ensemble quitté rétrécit, celui rejoint grandit."""
    a = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    b = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    c = api.make_wood_part(600.0, 60.0, 22.0, "chene", doc=document)
    b.Placement.Base = App.Vector(0.0, 500.0, 0.0)
    c.Placement.Base = App.Vector(0.0, 0.0, 300.0)
    document.recompute()
    source, _ = api.make_furniture([a, b], "Source")
    target, _ = api.make_furniture([c], "Cible")
    api.add_to_furniture(target, [b], move=True)
    assert source.Depth.Value == 60.0
    assert (target.Depth.Value, target.Height.Value) == (560.0, 322.0)
    assert not stale_or_invalid(document)


def test_assemblage_devenu_impossible_signale_pour_le_panneau(document: Any) -> None:
    """``undone_joints`` : un message par assemblage en erreur après un recalcul, sauf ceux qui
    l'étaient déjà (noms passés)."""
    from freecad.menuiserie.features.furniture_view import invalid_joints_below, undone_joints

    montant = api.make_wood_part(600.0, 60.0, 22.0, "chene", mark="M", doc=document)
    traverse = api.make_wood_part(280.0, 60.0, 22.0, "chene", mark="T", doc=document)
    traverse.Placement = App.Placement(
        App.Vector(60.0, 60.0, 0.0), App.Rotation(App.Vector(0, 0, 1), 90.0)
    )
    document.recompute()
    joint = api.make_mortise_tenon(montant, traverse)
    document.recompute()
    furniture, _ = api.make_furniture([montant, traverse], "Cadre")
    assert undone_joints(furniture) == []
    api.remove_from_furniture([traverse])
    traverse.Placement.Base = App.Vector(60.0, 200.0, 0.0)  # ne touche plus le montant
    document.recompute()
    api.add_to_furniture(furniture, [traverse])
    assert set(invalid_joints_below(furniture)) == {joint.Name}
    (message,) = undone_joints(furniture)
    assert "n'est plus réalisable" in message and raison_casse(joint) in message
    assert undone_joints(furniture, frozenset({joint.Name})) == []


def test_retrait_des_seules_liaisons_de_l_atelier(document: Any) -> None:
    bureau = build_parts(document)
    names = set(bureau.parts["P"].PropertiesList)
    furniture, _ = api.make_furniture(list(bureau.parts.values()), "Bureau")
    plateau = bureau.parts["P"]
    plateau.setExpression("Thickness", "<<Bureau>>.Height / 25")
    document.recompute()
    before = (str(plateau.Shape.BoundBox), plateau.Shape.Volume)
    api.remove_from_furniture([plateau])
    assert set(plateau.PropertiesList) == names
    assert bureau.expressions("P") == {"Thickness": "<<Bureau>>.Height / 25"}
    assert (str(plateau.Shape.BoundBox), plateau.Shape.Volume) == before
    assert api.furniture_of(plateau) is None
    furniture.Depth = 800
    document.recompute()
    assert bureau.sizes("P") == (1200, 600, 30)
    with pytest.raises(ValueError, match="« Plateau » n'est membre d'aucun ensemble"):
        api.remove_from_furniture([bureau.parts["JG"], plateau])
    assert api.furniture_of(bureau.parts["JG"]) == furniture


def test_changement_d_ensemble_et_sortie_s_annulent(document: Any) -> None:
    """Changer d'ensemble (``move``) ou sortir (``keep_properties``) garde les propriétés de
    membre : un seul Ctrl+Z rétablit le lien (FreeCAD 1.1 ne rétablit pas une propriété
    dynamique retirée puis recréée dans la même transaction)."""
    bureau = build_parts(document)
    document.UndoMode = 1
    first, _ = api.make_furniture([bureau.parts["P"]], "Bureau")
    second, _ = api.make_furniture([bureau.parts["V"]], "Armoire")
    plateau = bureau.parts["P"]
    names = set(plateau.PropertiesList)
    document.clearUndos()
    document.openTransaction("Changer")
    api.add_to_furniture(second, [plateau], move=True)
    document.commitTransaction()
    assert api.furniture_of(plateau) == second
    assert set(plateau.PropertiesList) == names
    document.undo()
    document.recompute()
    assert api.furniture_of(plateau) == first
    document.clearUndos()
    document.openTransaction("Sortir")
    api.remove_from_furniture([plateau], keep_properties=True)
    document.commitTransaction()
    assert api.furniture_of(plateau) is None
    assert bureau.expressions("P") == {}
    document.undo()
    document.recompute()
    assert api.furniture_of(plateau) == first
    api.add_to_furniture(second, [plateau], move=True)  # un orphelin se range aussi
    api.remove_from_furniture([plateau], keep_properties=True)
    api.add_to_furniture(second, [plateau])
    assert api.furniture_of(plateau) == second
    with pytest.raises(ValueError, match="déjà membre"):
        api.add_to_furniture(first, [plateau])  # sans ``move``, le refus reste


def test_refus_avant_modification(bureau: Bureau, document: Any) -> None:
    before = snapshot(bureau)
    other = App.newDocument("TestPieceDeBoisAutre")
    try:
        stranger = api.make_wood_part(doc=other)
        with pytest.raises(ValueError, match="appartient à un autre document"):
            api.add_to_furniture(bureau.furniture, [stranger])
    finally:
        App.closeDocument(other.Name)
    box = document.addObject("Part::Box", "Boite")
    with pytest.raises(TypeError, match="« Boite » n'est ni une pièce de bois"):
        api.add_to_furniture(bureau.furniture, [box])
    with pytest.raises(ValueError, match="« Plateau » est déjà membre de l'ensemble « Bureau »"):
        api.make_furniture([bureau.parts["P"], api.make_wood_part(doc=document)])
    part = document.addObject("App::Part", "Conteneur")
    loose = api.make_wood_part(doc=document)
    part.addObject(loose)
    with pytest.raises(ValueError, match="n'est pas dans le même conteneur"):
        api.add_to_furniture(bureau.furniture, [loose])
    with pytest.raises(ValueError, match="Choisissez au moins une pièce"):
        api.make_furniture([])
    with pytest.raises(ValueError, match="Libellé d'ensemble inutilisable"):
        api.make_furniture([loose], label="a>b")
    with pytest.raises(ValueError, match="Mode de position inconnu"):
        api.set_member_options(bureau.parts["P"], mode="Fixed")
    with pytest.raises(ValueError, match="Option « fixe » inconnue"):
        api.set_member_options(bureau.parts["P"], fixed={"Middle": True})
    assert snapshot(bureau) == before
    assert len([o for o in document.Objects if o.Name.startswith("Furniture")]) == 1


def test_relier_garde_les_options(bureau: Bureau) -> None:
    joue = bureau.parts["JG"]
    joue.FixedBack = False
    joue.setExpression("Width", None)  # liaison effacée : remise par « Relier »
    bureau.parts["P"].setExpression("Width", None)
    bureau.parts["P"].Width = 650  # pièce retouchée à la main (R3)
    bureau.doc.recompute()
    assert api.rebind_furniture(bureau.furniture) == ()
    assert joue.FixedBack is False
    assert "Width" not in bureau.expressions("JG")
    assert bureau.expressions("P")["Width"] == "<<Bureau>>.Depth + 50 mm"
    assert stale_or_invalid(bureau.doc) == []


# --- N11 : sous-ensemble ------------------------------------------------------------------------


def caisson(document: Any) -> tuple[Any, dict[str, Any]]:
    """Caisson 400 x 560 x 300 posé sous le plateau du bureau, en retrait de 40 mm à
    l'arrière : deux côtés debout (x de 40 à 58 et de 422 à 440) et un dessous entre eux, en
    retrait de 20 mm à l'avant."""
    turn = App.Rotation(App.Vector(0, 1, 0), 90)  # L selon -Z, e selon +X
    pieces = {
        "CG": ((300, 560, 18), (40, 0, 700), turn),
        "CD": ((300, 560, 18), (422, 0, 700), turn),
        "CB": ((364, 540, 18), (58, 20, 400), App.Rotation()),
    }
    parts = {}
    for mark, (size, base, rotation) in pieces.items():
        part = api.make_wood_part(*size, "chene", mark=mark, doc=document)
        part.Label = mark
        part.Placement = App.Placement(App.Vector(*base), rotation)
        parts[mark] = part
    document.recompute()
    furniture, _ = api.make_furniture(list(parts.values()), label="Caisson")
    return furniture, parts


def engine(obj: Any) -> dict[str, str]:
    return {path.lstrip("."): text for path, text in obj.ExpressionEngine}


def test_sous_ensemble_qui_suit_le_bureau(document: Any) -> None:
    bureau = build_parts(document)
    sub, parts = caisson(document)
    assert [sub.Width.Value, sub.Depth.Value, sub.Height.Value] == pytest.approx([400, 560, 300])
    assert tuple(sub.Origin) == pytest.approx((40, 0, 400))
    desk = [bureau.parts[mark] for mark in ("P", "JG", "JD")]
    furniture, notices = api.make_furniture([*desk, sub], label="Bureau")
    assert notices == ()
    assert sub.Furniture == furniture
    assert engine(sub)["Depth"] == "<<Bureau>>.Depth - 40 mm"
    # Seules les pièces changent de cote (ADR 0019) : les écarts entre les joues et le caisson
    # sont rigides, le caisson absorbe toute la différence ; les épaisseurs des joues sont vivantes.
    joue_gauche, joue_droite = bureau.parts["JG"].Name, bureau.parts["JD"].Name
    assert engine(sub)["Width"] == (
        f"<<Bureau>>.Width - {joue_gauche}.Thickness - {joue_droite}.Thickness - 756 mm"
    )
    # La position du sous-ensemble est le Placement de son Std Part (E3) ; son Origin vaut 0.
    std = sub.getParentGeoFeatureGroup()
    assert std.getParentGeoFeatureGroup() == furniture.getParentGeoFeatureGroup()
    assert tuple(sub.Origin) == pytest.approx((0, 0, 0))
    assert tuple(std.Placement.Base) == pytest.approx((40, 0, 400))
    assert engine(std)["Placement.Base.x"] == (
        f"<<Bureau>>.Origin.x + {joue_gauche}.Thickness + 18 mm"
    )
    assert dict(sub.FurnitureBindings)["Placement.Base.x"] == engine(std)["Placement.Base.x"]
    assert (
        engine(sub)["Height"] == f"<<Bureau>>.Height - {bureau.parts['P'].Name}.Thickness - 420 mm"
    )
    # Membres du sous-ensemble : positions relatives à son Origin (0), dans son Std Part.
    assert engine(parts["CD"]) == {
        "Placement.Base.x": "<<Caisson>>.Origin.x + <<Caisson>>.Width - Thickness",
        "Placement.Base.z": "<<Caisson>>.Origin.z + <<Caisson>>.Height",
        "Length": "<<Caisson>>.Height",
        "Width": "<<Caisson>>.Depth",
    }
    furniture.Depth = 800
    document.recompute()
    assert sub.Depth.Value == pytest.approx(760)
    assert parts["CB"].Width.Value == pytest.approx(740)
    assert parts["CD"].Shape.BoundBox.YMax == pytest.approx(760)
    furniture.Width = 1400
    document.recompute()
    assert sub.Width.Value == pytest.approx(600)
    assert std.Placement.Base.x == pytest.approx(40)
    assert parts["CD"].Shape.BoundBox.XMax == pytest.approx(600)  # repère du Std Part
    assert parts["CB"].Length.Value == pytest.approx(564)
    assert stale_or_invalid(document) == []


def test_controle_dans_les_sous_ensembles(document: Any) -> None:
    bureau = build_parts(document)
    sub, _ = caisson(document)
    furniture, _ = api.make_furniture([bureau.parts["P"], sub], label="Bureau")
    # Le caisson garderait 20,05 mm de profondeur, son dessous 0,05 mm de largeur.
    with pytest.raises(ValueError, match="« CB » deviendrait trop petite : Width = 0,05 mm"):
        api.resize_furniture(furniture, depth=60.05)
    assert furniture.Depth.Value == 600
    api.resize_furniture(furniture, depth=60.2)
    assert stale_or_invalid(document) == []


def test_cycle_d_ensembles_refuse(document: Any) -> None:
    bureau = build_parts(document)
    sub, _ = caisson(document)
    furniture, _ = api.make_furniture([*bureau.parts.values(), sub], label="Bureau")
    with pytest.raises(ValueError, match="déjà membre"):
        api.add_to_furniture(furniture, [sub])
    api.remove_from_furniture([sub])
    api.add_to_furniture(furniture, [sub])
    loose = api.make_wood_part(doc=document)
    outer, _ = api.make_furniture([loose], label="Meuble")
    with pytest.raises(ValueError, match="« Bureau » ne peut pas entrer dans « Caisson »"):
        api.add_to_furniture(sub, [furniture])
    api.add_to_furniture(outer, [furniture])
    with pytest.raises(ValueError, match="un ensemble ne peut pas être membre de lui-même"):
        api.add_to_furniture(sub, [outer])
    assert [m for m in LAYOUT if api.furniture_of(bureau.parts[m]) != furniture] == []


# --- Suppression de l'ensemble, orphelins, ré-ajout ----------------------------------------------


def test_suppression_de_l_ensemble_annulable(bureau: Bureau) -> None:
    doc = bureau.doc
    doc.UndoMode = 1
    doc.openTransaction("Supprimer l'ensemble")
    doc.removeObject(bureau.furniture.Name)
    doc.commitTransaction()
    for mark, part in bureau.parts.items():
        assert bureau.expressions(mark) == {}, mark
        assert part.Furniture is None
        assert api.furniture_of(part) is None
    doc.recompute()
    assert stale_or_invalid(doc) == []
    assert bureau.sizes("JG") == (720, 560, 22)
    doc.undo()
    doc.recompute()
    [furniture] = [obj for obj in doc.Objects if obj.Name.startswith("Furniture")]
    assert all(part.Furniture == furniture for part in bureau.parts.values())
    assert {mark: bureau.expressions(mark) for mark in LAYOUT} == bureau.expected
    assert stale_or_invalid(doc) == []


def test_orphelins_remis_dans_un_nouvel_ensemble(bureau: Bureau) -> None:
    doc = bureau.doc
    joue = bureau.parts["JG"]
    joue.FixedBack = False
    joue.PositionMode = "Proportional"
    doc.removeObject(bureau.furniture.Name)
    furniture, notices = api.make_furniture(list(bureau.parts.values()), label="Bureau")
    assert notices == ()
    assert all(part.Furniture == furniture for part in bureau.parts.values())
    assert (joue.FixedBack, joue.PositionMode) == (True, "Stay")  # options par défaut
    assert {mark: bureau.expressions(mark) for mark in LAYOUT} == bureau.expected
    assert {mark: dict(part.FurnitureBindings) for mark, part in bureau.parts.items()} == (
        bureau.expected
    )
    furniture.Depth = 800
    doc.recompute()
    assert bureau.sizes("JG")[1] == 760
    assert stale_or_invalid(doc) == []


def test_orphelin_ajoute_ou_retire(bureau: Bureau) -> None:
    doc = bureau.doc
    doc.removeObject(bureau.furniture.Name)
    plateau, joue = bureau.parts["P"], bureau.parts["JG"]
    api.remove_from_furniture([plateau])
    assert not any(name in plateau.PropertiesList for name in MEMBER_PROPERTIES)
    furniture, _ = api.make_furniture([bureau.parts["JD"], bureau.parts["V"]], label="Meuble")
    assert api.add_to_furniture(furniture, [joue]) == ()
    assert joue.Furniture == furniture
    assert bureau.expressions("JG")["Width"] == "<<Meuble>>.Depth"  # boîte de JD et V : 560
    doc.recompute()
    assert stale_or_invalid(doc) == []


def test_sous_ensemble_depuis_des_membres(document: Any) -> None:
    """Pièces déjà membres d'un ensemble : « Ensemble » crée un sous-ensemble (tiroir) dedans."""
    bureau = build_parts(document)
    furniture, _ = api.make_furniture(list(bureau.parts.values()), label="Bureau")
    chosen = list(bureau.parts.values())[:2]
    sub, _ = api.make_furniture(chosen, label="Tiroir")
    assert sub.Furniture == furniture
    assert all(part.Furniture == sub for part in chosen)
    assert stale_or_invalid(document) == []
    # Sélection mêlant membres d'ensembles différents : toujours refusée.
    other = list(bureau.parts.values())[2]
    with pytest.raises(ValueError, match="déjà membre"):
        api.make_furniture([chosen[0], other])


def test_changement_d_ensemble_vers_le_meme_ensemble_garde_les_options(document: Any) -> None:
    """Revue ADR 0046 : ``move=True`` vers l'ensemble qui contient déjà la pièce est refusé, sans
    réinitialiser ses options ; sortie, retour et rétablissement (Ctrl+Y) restent cohérents."""
    bureau = build_parts(document)
    document.UndoMode = 1
    first, _ = api.make_furniture([bureau.parts["P"]], "Bureau")
    second, _ = api.make_furniture([bureau.parts["V"]], "Armoire")
    plateau = bureau.parts["P"]
    plateau.FixedLeft = True
    before = snapshot(bureau, first, second)
    with pytest.raises(ValueError, match="déjà membre"):
        api.add_to_furniture(first, [plateau], move=True)
    assert snapshot(bureau, first, second) == before
    assert plateau.FixedLeft is True
    with pytest.raises(ValueError):  # cycle : un ensemble ne rentre pas dans son sous-ensemble
        api.add_to_furniture(first, [first], move=True)
    document.clearUndos()
    document.openTransaction("Changer")
    api.add_to_furniture(second, [plateau], move=True)
    document.commitTransaction()
    document.undo()
    document.recompute()
    assert api.furniture_of(plateau) == first
    document.redo()
    document.recompute()
    assert api.furniture_of(plateau) == second


def test_changement_d_ensemble_et_sortie_survivent_a_l_enregistrement(
    document: Any, tmp_path: Any
) -> None:
    """Revue ADR 0046 : après ranger puis sortir, l'enregistrement et la réouverture rendent
    les liens (et les propriétés de membre d'un orphelin) intacts."""
    bureau = build_parts(document)
    first, _ = api.make_furniture([bureau.parts["P"]], "Bureau")
    second, _ = api.make_furniture([bureau.parts["V"]], "Armoire")
    plateau = bureau.parts["P"]
    api.add_to_furniture(second, [plateau], move=True)
    api.remove_from_furniture([bureau.parts["V"]], keep_properties=True)
    names = (plateau.Name, bureau.parts["V"].Name, first.Name, second.Name)
    plateau_name, armoire_name, first_name, second_name = names
    path = str(tmp_path / "structure.FCStd")
    document.saveAs(path)
    App.closeDocument(document.Name)
    reopened = App.openDocument(path)
    try:
        again = {obj.Name: obj for obj in reopened.Objects}
        assert api.furniture_of(again[plateau_name]).Name == second_name
        assert api.furniture_of(again[armoire_name]) is None
        assert set(again[armoire_name].PropertiesList) >= MEMBER_PROPERTIES
        assert first_name in again
    finally:
        App.closeDocument(reopened.Name)
