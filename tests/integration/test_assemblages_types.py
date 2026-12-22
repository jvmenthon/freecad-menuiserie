# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rainure-languette, feuillure et tourillons dans le document (J3c : R1, R2, T3, T4)."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from freecad.menuiserie.core.joints.slots import half_stadium, rounded_rectangle
from tests.etat_objets import objet_casse, objet_invalide, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import (
    BISCUIT,
    BISCUIT_HOLE_VOLUME,
    DOWEL_HOLE_VOLUME,
    DOWEL_VOLUME,
    DOWELS,
    LOOSE_TENON,
    MONTAGES,
    SCENARIOS,
    TONGUE_GROOVE,
    Montage,
    Scenario,
    build,
    polygon_area,
    wood,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")

LENGTH = "App::PropertyLength"
DISTANCE = "App::PropertyDistance"
BOOL = "App::PropertyBool"
COUNT = "App::PropertyIntegerConstraint"
COMMON = {"HostPart", "GuestPart", "Version"}
Row = tuple[str, str, str, object]
# Propriétés propres à chaque type : nom, type, groupe, défaut (§ 4.3.3 et 4.4.3).
PROPERTIES: dict[str, list[Row]] = {
    "make_tongue_groove": [
        ("TongueThickness", LENGTH, "Languette", 0.0),
        ("TongueLength", LENGTH, "Languette", 10.0),
        ("ThicknessOffset", DISTANCE, "Languette", 0.0),
        ("GrooveClearance", LENGTH, "Rainure", 1.0),
        ("ThroughGroove", BOOL, "Rainure", True),
        ("ObliqueReference", "App::PropertyEnumeration", "Biais", "TenonPiece"),
    ],
    "make_rabbet": [("Through", BOOL, "Feuillure", True), ("Depth", LENGTH, "Feuillure", 0.0)],
    "make_dowels": [
        ("Diameter", LENGTH, "Tourillons", 0.0),
        ("DowelLength", LENGTH, "Tourillons", 0.0),
        ("HostDepth", LENGTH, "Tourillons", 0.0),
        ("MaxSpacing", LENGTH, "Tourillons", 128.0),  # copié du réglage (ADR 0070)
        ("EdgeDistance", LENGTH, "Tourillons", 0.0),
        ("ThicknessOffset", DISTANCE, "Tourillons", 0.0),
        ("HoleClearance", LENGTH, "Tourillons", 1.0),
    ],
    "make_loose_tenons": [
        ("Size", "App::PropertyEnumeration", "Mortaises", "auto"),
        ("CustomSize", BOOL, "Mortaises", False),
        ("Thickness", LENGTH, "Mortaises", 0.0),
        ("Along", LENGTH, "Mortaises", 0.0),
        ("TotalDepth", LENGTH, "Mortaises", 0.0),
        ("MaxSpacing", LENGTH, "Mortaises", 150.0),  # copié du réglage (ADR 0070)
        ("EdgeDistance", LENGTH, "Mortaises", 0.0),
        ("ThicknessOffset", DISTANCE, "Mortaises", 0.0),
        ("HoleClearance", LENGTH, "Mortaises", 1.0),
    ],
    "make_half_lap": [("Depth", LENGTH, "Mi-bois", 0.0), ("FlipSide", BOOL, "Mi-bois", False)],
    "make_dovetail": [
        ("TailCount", "App::PropertyIntegerConstraint", "Queue d'aronde", 0),
        ("PinWidth", LENGTH, "Queue d'aronde", 0.0),
        ("Angle", "App::PropertyAngle", "Queue d'aronde", 0.0),
        ("TailsOnHost", BOOL, "Queue d'aronde", False),
    ],
    "make_biscuits": [],  # mêmes propriétés que les faux tenons (voir ci-dessous)
    "make_miter": [],  # aucune propriété propre (A4 de J4)
    "make_glue": [],  # aucune propriété propre (lot GL)
    "make_mortise_tenon": [
        ("TenonThickness", LENGTH, "Tenon", 0.0),
        ("TenonWidth", LENGTH, "Tenon", 0.0),
        ("TenonLength", LENGTH, "Tenon", 0.0),
        ("WidthOffset", DISTANCE, "Tenon", 0.0),
        ("ThicknessOffset", DISTANCE, "Tenon", 0.0),
        ("Through", BOOL, "Tenon", False),
        ("MortiseClearance", LENGTH, "Mortaise", 2.0),
        ("ObliqueReference", "App::PropertyEnumeration", "Biais", "TenonPiece"),
    ],
    "make_foot": [
        ("StemDiameter", LENGTH, "Pieds", 10.0),
        ("BaseDiameter", LENGTH, "Pieds", 50.0),
        ("Height", LENGTH, "Pieds", 15.0),
        ("HoleDepth", LENGTH, "Pieds", 12.0),
        ("Columns", COUNT, "Pieds", 0),
        ("Rows", COUNT, "Pieds", 0),
        ("EdgeDistance", LENGTH, "Pieds", 0.0),
        # Le montage de référence est en bois (par défaut, des pieds en plastique, non percés).
        ("FootMaterial", "App::PropertyEnumeration", "Pieds", "wood"),
    ],
    "make_shelf_pins": [
        ("Neighbors", "App::PropertyLinkList", "Perçage LR32", []),  # masquée : liens du document
        ("HoleDiameter", LENGTH, "Perçage LR32", 0.0),
        ("HoleDepth", LENGTH, "Perçage LR32", 0.0),
        ("Pitch", LENGTH, "Perçage LR32", 32.0),
        ("EdgeDistance", LENGTH, "Perçage LR32", 0.0),
        ("EndMargin", LENGTH, "Perçage LR32", 0.0),
        ("Rows", COUNT, "Perçage LR32", 0),
        ("WithPins", BOOL, "Perçage LR32", True),
        ("PinRow", COUNT, "Perçage LR32", 0),
        ("PinProjection", LENGTH, "Perçage LR32", 7.0),
        ("ZoneHeight", LENGTH, "Perçage LR32", 0.0),
        ("BothSides", BOOL, "Perçage LR32", True),
        ("Face", "App::PropertyEnumeration", "Perçage LR32", "auto"),
    ],
    "make_drawer_slide": [
        ("Length", LENGTH, "Coulisse", 0.0),
        ("HeightOffset", DISTANCE, "Coulisse", 0.0),
        ("FrontSetback", LENGTH, "Coulisse", 0.0),
        ("Reversed", BOOL, "Coulisse", False),
        ("Thickness", LENGTH, "Coulisse", 12.7),
        ("SlideHeight", LENGTH, "Coulisse", 45.0),
        ("HoleCount", COUNT, "Coulisse", 0),
        ("HoleDiameter", LENGTH, "Coulisse", 5.0),
        ("HoleDepth", LENGTH, "Coulisse", 12.0),
    ],
}

PROPERTIES["make_biscuits"] = PROPERTIES["make_loose_tenons"]  # taille de la liste Lamello
# Biscuits : pas de taille personnalisée, ses propriétés sont masquées.
HIDDEN = {
    "make_biscuits": {"CustomSize", "Thickness", "Along", "TotalDepth"},
    "make_shelf_pins": {"Neighbors"},
}


def value_of(obj: Any, name: str) -> object:
    value = getattr(obj, name)
    return getattr(value, "Value", value)


# --- R1 et T3 : objets, propriétés, volumes ----------------------------------------------


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.name)
def test_volumes_et_placements(document: Any, scenario: Scenario) -> None:
    montage = build(document, scenario)
    montage.assert_expected()
    assert montage.joint.isValid()
    assert montage.joint.Placement == montage.host.Placement
    assert montage.host.Visibility is False
    assert stale_or_invalid(document) == []


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=lambda s: s.name)
def test_proprietes_par_type(document: Any, scenario: Scenario) -> None:
    joint = build(document, scenario).joint
    rows = PROPERTIES[scenario.factory]
    for name, type_id, group, default in rows:
        assert joint.getTypeIdOfProperty(name) == type_id, name
        assert joint.getGroupOfProperty(name) == group, name
        assert joint.getDocumentationOfProperty(name), name
        hidden = name in HIDDEN.get(scenario.factory, ())
        assert joint.getEditorMode(name) == (["Hidden"] if hidden else []), name
        assert value_of(joint, name) == default, name
    joint_class = type(joint.Proxy)
    assert {spec.name for spec in joint_class.specs()} == COMMON | {row[0] for row in rows}
    assert joint_class.TYPE.startswith("Menuiserie::")


def test_une_ligne_de_proprietes_par_type_du_registre() -> None:
    assert {scenario.factory for scenario in MONTAGES.values()} == set(PROPERTIES)


def test_tourillons_forme_de_l_assemblage(document: Any) -> None:
    joint = build(document, DOWELS).joint
    shape = joint.Shape
    assert len(shape.Solids) == 2
    assert shape.Volume == pytest.approx(2 * DOWEL_VOLUME)
    assert all(
        any(face.Surface.TypeId == "Part::GeomCylinder" for face in solid.Faces)
        for solid in shape.Solids
    )
    # Dans le repère de M1 : Ø 10 à x = 20 et 40, de y = 40 à 80.
    local = shape.copy()
    local.Placement = joint.HostPart.Placement.inverse().multiply(local.Placement)
    box = local.BoundBox
    bounds = (box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)
    assert bounds == pytest.approx((15, 45, 40, 80, 6, 16))


def test_parametres_saisis_dans_le_document(document: Any) -> None:
    montage = build(document, TONGUE_GROOVE, tongue_thickness=8, through_groove=False)
    assert montage.joint.TongueThickness.Value == 8
    host, guest = montage.volumes()
    assert host == pytest.approx(1000 * 100 * 22 - 1000 * 11 * 8)
    assert guest == pytest.approx(1000 * 100 * 22 + 1000 * 10 * 8)


def test_parametre_refuse_avant_creation(document: Any) -> None:
    count = len(document.Objects)
    with pytest.raises(ValueError, match="max_spacing = 5"):
        build(document, DOWELS, max_spacing=5)
    assert len(document.Objects) == count + 2  # les deux pièces brutes seules


def test_feuillure_non_filante(document: Any) -> None:
    host = wood(document, "C", (600, 300, 18), (0, 0, 0))
    guest = wood(document, "F", (200, 400, 6), (100, 290, 0))
    document.recompute()
    joint = api.make_rabbet(host, guest)
    assert api.machined_part_of(host).Shape.Volume == pytest.approx(600 * 300 * 18 - 600 * 60)
    joint.Through = False
    document.recompute()
    assert api.machined_part_of(host).Shape.Volume == pytest.approx(600 * 300 * 18 - 200 * 60)


def test_feuillure_refusee_sans_chevauchement(document: Any) -> None:
    host = wood(document, "C", (600, 300, 18), (0, 0, 0))
    guest = wood(document, "F", (200, 400, 6), (100, 310, 0))  # écartée de 10 mm
    document.recompute()
    joint = api.make_rabbet(host, guest)
    assert objet_invalide(joint) or objet_casse(joint)
    assert "ne se chevauchent pas" in raison_casse(joint)


def test_feuillure_au_contact(document: Any) -> None:
    """ADR 0014 : fond posé sur la joue, à fleur de son chant arrière : feuillure de 9 mm dans
    la joue, fond prolongé d'autant ; les deux pièces usinées ne se chevauchent pas."""
    host = wood(document, "C", (600, 300, 18), (0, 0, 0))
    guest = wood(
        document, "F", (600, 6, 400), App.Placement(App.Vector(0, 294, 18), App.Rotation())
    )
    document.recompute()
    joint = api.make_rabbet(host, guest)
    document.recompute()
    assert joint.isValid()
    host_shape, guest_shape = (api.machined_part_of(p).Shape for p in (host, guest))
    assert host_shape.Volume == pytest.approx(600 * 300 * 18 - 600 * 6 * 9)
    assert guest_shape.Volume == pytest.approx(600 * 6 * 409)
    assert host_shape.common(guest_shape).Volume == pytest.approx(0, abs=1e-6)


def test_traverse_de_45_tout_automatique(document: Any) -> None:
    """Contact trop court pour deux tourillons (revue J3c, B1) : un seul, au milieu."""
    stile = wood(document, "M", (600, 60, 22), (0, 0, 0))
    rail = wood(document, "T", (280, 45, 22), (45, 60, 90))
    document.recompute()
    joint = api.make_dowels(stile, rail)
    assert joint.isValid()
    assert len(joint.Shape.Solids) == 1
    assert joint.Shape.BoundBox.Center.x == pytest.approx(22.5)
    volumes = [api.machined_part_of(part).Shape.Volume for part in (stile, rail)]
    assert volumes == pytest.approx(
        [600 * 60 * 22 - DOWEL_HOLE_VOLUME, 280 * 45 * 22 - DOWEL_HOLE_VOLUME]
    )
    assert stale_or_invalid(document) == []


# --- R2 : panneau en rainure-languette dans un montant -----------------------------------


def panel_in_stile(document: Any) -> Montage:
    """Montant M 600 x 60 x 22 ; panneau P 300 x 200 x 10 contre son chant, centré dans
    l'épaisseur, languette de 10 mm d'épaisseur (le panneau entier)."""
    stile = wood(document, "M", (600, 60, 22), (0, 0, 0))
    panel = wood(document, "P", (300, 200, 10), (0, 60, 0))
    panel.Placement.Base.z = 6
    document.recompute()
    joint = api.make_tongue_groove(stile, panel, tongue_thickness=10)
    return Montage(TONGUE_GROOVE, stile, panel, joint)


def test_panneau_en_rainure(document: Any) -> None:
    montage = panel_in_stile(document)
    assert montage.volumes() == pytest.approx(
        (600 * 60 * 22 - 600 * 11 * 10, 300 * 200 * 10 + 300 * 10 * 10)
    )
    groove = api.machined_part_of(montage.host).Shape
    assert groove.isValid()
    assert stale_or_invalid(document) == []


def test_la_rainure_suit_le_panneau(document: Any) -> None:
    montage = panel_in_stile(document)
    montage.joint.ThroughGroove = False
    montage.guest.setExpression("Length", "<<M>>.Length / 2")
    document.recompute()
    assert montage.volumes() == pytest.approx(
        (600 * 60 * 22 - 300 * 11 * 10, 300 * 200 * 10 + 300 * 10 * 10)
    )
    montage.host.Length = 800
    document.recompute()
    assert montage.volumes() == pytest.approx(
        (800 * 60 * 22 - 400 * 11 * 10, 400 * 200 * 10 + 400 * 10 * 10)
    )
    montage.joint.ThroughGroove = True
    document.recompute()
    assert montage.volumes()[0] == pytest.approx(800 * 60 * 22 - 800 * 11 * 10)
    assert stale_or_invalid(document) == []


# --- T4 : le nombre de tourillons suit le contact ----------------------------------------


def dowel_count(joint: Any) -> int:
    return len(joint.Shape.Solids)


def test_le_nombre_de_tourillons_suit(document: Any) -> None:
    montage = build(document, DOWELS, frame=App.Placement())
    rail, joint = montage.guest, montage.joint
    rail.setExpression("Placement.Base.x", "Width")
    rail.setExpression("Width", "<<H>>.Length / 2")
    document.recompute()
    assert rail.Width.Value == 300
    assert dowel_count(joint) == 4
    host, guest = montage.volumes()
    assert host == pytest.approx(600 * 60 * 22 - 4 * DOWEL_HOLE_VOLUME)
    assert guest == pytest.approx(280 * 300 * 22 - 4 * DOWEL_HOLE_VOLUME)
    joint.MaxSpacing = 130  # le nombre est calculé : l'entraxe de 130 mm en donne 3
    document.recompute()
    assert dowel_count(joint) == 3
    montage.host.Length = 500
    document.recompute()
    assert rail.Width.Value == 250
    assert dowel_count(joint) == 3
    assert montage.volumes()[0] == pytest.approx(500 * 60 * 22 - 3 * DOWEL_HOLE_VOLUME)
    assert stale_or_invalid(document) == []


def test_tourillons_impossibles_en_erreur(document: Any) -> None:
    montage = build(document, DOWELS)
    montage.joint.EdgeDistance = 3  # trop près du bord : plus de place pour le tourillon
    document.recompute()
    assert objet_invalide(montage.joint)
    assert "ne tiennent pas" in raison_casse(montage.joint)
    assert montage.joint.Shape.isNull()  # aucun tourillon laissé à son ancienne place
    montage.joint.EdgeDistance = 0
    document.recompute()
    montage.assert_expected()
    assert len(montage.joint.Shape.Solids) == 2  # rendus une fois l'assemblage possible


# Valeurs saisies refusées depuis le 2026-12-21 (audit des tests des assemblages) : contact de
# 60 x 22 ; 31 mm du bord dépasse la moitié du contact, 9 mm de décalage laisse moins de 2 mm de
# paroi au faux tenon de 6 mm (7 mm au plus).
REFUSED_SINCE_AUDIT = [
    (DOWELS, "EdgeDistance", 31, "Distance au bord de 31 mm trop grande"),
    (LOOSE_TENON, "ThicknessOffset", 9, "Décalage de 9 mm trop grand"),
]


@pytest.mark.parametrize(
    ("scenario", "prop", "value", "reason"),
    REFUSED_SINCE_AUDIT,
    ids=[f"{s.name}-{prop}" for s, prop, _, _ in REFUSED_SINCE_AUDIT],
)
def test_document_rouvert_avec_une_valeur_desormais_refusee(
    document: Any,
    rouvrir: Callable[[Any], Any],
    scenario: Scenario,
    prop: str,
    value: float,
    reason: str,
) -> None:
    """Un document enregistré avec une valeur refusée depuis : rouvert et recalculé, son
    assemblage est défait avec le message (ADR 0077), sans exception ; remis à 0, il se refait,
    et annuler / rétablir passe d'un état à l'autre."""
    montage = build(document, scenario)
    setattr(montage.joint, prop, value)
    document.recompute()
    names = montage.host.Name, montage.guest.Name, montage.joint.Name
    doc = rouvrir(document)
    doc.UndoMode = 1
    host, guest, joint = (doc.getObject(name) for name in names)
    joint.touch()
    doc.recompute()
    assert objet_casse(joint)
    assert reason in raison_casse(joint)
    assert joint.Shape.isNull()
    doc.openTransaction("Remettre à 0")
    setattr(joint, prop, 0)
    doc.commitTransaction()
    doc.recompute()
    reopened = Montage(scenario, host, guest, joint)
    reopened.assert_expected()
    assert not objet_casse(joint)
    doc.undo()
    doc.recompute()
    assert reason in raison_casse(joint)
    doc.redo()
    doc.recompute()
    reopened.assert_expected()
    assert stale_or_invalid(doc) == []


def test_reference_du_catalogue_fixe_la_taille(document: Any) -> None:
    """``reference`` (ADR 0033) choisit la taille de la liste ; des cotes données passent en
    taille personnalisée (faux tenons) et l'emportent."""
    montage = build(document, LOOSE_TENON, reference="domino-8x50")
    joint = montage.joint
    assert (joint.Size, joint.CustomSize) == ("8x50", False)
    assert (joint.Thickness.Value, joint.Along.Value, joint.TotalDepth.Value) == (0, 0, 0)
    custom = build(document, LOOSE_TENON, reference="domino-8x50", thickness=5)
    assert custom.joint.CustomSize is True and custom.joint.Thickness.Value == 5
    other = build(document, BISCUIT, reference="biscuit-10")
    assert (other.joint.Size, other.joint.CustomSize) == ("10", False)
    dowels = build(document, DOWELS, reference="tourillon-8x35")
    assert (dowels.joint.Diameter.Value, dowels.joint.DowelLength.Value) == (8, 35)


# Planches de 600 x 100 x 22 l'une sur l'autre : cinq faux tenons de 19 x 5 (bouts demi-ronds),
# longs de 30, logés de 15 + 1 dans chaque planche ; cinq biscuits n° 20 de 56 x 4 sur 23,
# fente de 4 dans chaque planche (deux demi-lamelles de 11,5 pour l'insert).
FACE_TENON_AREA = polygon_area(rounded_rectangle(19, 5, 2.5))
FACE_TO_FACE = {
    "make_loose_tenons": (5 * FACE_TENON_AREA * 30, 5 * FACE_TENON_AREA * 16),
    "make_biscuits": (5 * 2 * polygon_area(half_stadium(56, 11.5)) * 4, 5 * BISCUIT_HOLE_VOLUME),
}


@pytest.mark.parametrize("factory", sorted(FACE_TO_FACE))
def test_planches_face_contre_face(document: Any, factory: str) -> None:
    """Faux tenons et biscuits se posent aussi entre deux planches qui se touchent par leurs
    faces : volumes exacts de l'insert et de chaque logement."""
    host = wood(document, "H", (600, 100, 22), (0, 0, 0))
    above = App.Placement(App.Vector(0, 0, 22), App.Rotation())  # (x, y, angle) ne monte pas
    guest = wood(document, "I", (600, 100, 22), above)
    document.recompute()
    joint = getattr(api, factory)(host, guest)
    document.recompute()
    assert not objet_casse(joint), raison_casse(joint)
    insert, hole = FACE_TO_FACE[factory]
    assert len(joint.Shape.Solids) == 5
    assert joint.Shape.Volume == pytest.approx(insert)
    assert api.machined_part_of(host).Shape.Volume == pytest.approx(600 * 100 * 22 - hole)
    assert api.machined_part_of(guest).Shape.Volume == pytest.approx(600 * 100 * 22 - hole)
    assert stale_or_invalid(document) == []


def test_reference_refusee_avant_creation(document: Any) -> None:
    count = len(document.Objects)
    with pytest.raises(ValueError, match="inconnue"):
        build(document, BISCUIT, reference="n-existe-pas")
    with pytest.raises(ValueError, match="ne convient pas"):
        build(document, BISCUIT, reference="domino-8x50")
    with pytest.raises(ValueError, match="ne se pose pas"):
        build(document, DOWELS, reference="vis-bois-4x40")
    assert len(document.Objects) == count + 6  # seules les pièces brutes des trois essais
