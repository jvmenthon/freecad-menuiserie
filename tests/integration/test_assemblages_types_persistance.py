# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réouverture, annulation et compatibilité des assemblages, sur les treize types du registre
(``MONTAGES``) : R1, T5, B3, D5, A4 ; O8, O10, O13, O14."""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.integration.cadre import stale_or_invalid
from tests.integration.test_assemblages_compatibilite import assert_opens_without_workbench
from tests.integration.test_assemblages_persistance import by_name, snapshot
from tests.integration.types_assemblages import (
    LONG_CONTACTS,
    MONTAGES,
    PROXIES,
    Montage,
    Scenario,
    assemble,
    blanks,
    build,
    spread_frame,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = importlib.import_module("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
SLAB = 4000  # bloc qui contient toute pièce usinée, quel que soit le repère des montages
IDS = [scenario.name for scenario in MONTAGES.values()]


@dataclass(frozen=True)
class Change:
    """Modification annulable d'un type : propriété, nouvelle valeur et, si le montage de
    référence n'y est pas sensible, le montage où elle change la géométrie."""

    prop: str
    value: object
    scenario: Scenario | None = None


# Feuillure dont la pièce logée est plus courte que l'hôte : seule alors, ``Through`` (filante)
# change la longueur de la feuillure.
SHORT_RABBET = replace(
    MONTAGES[JointKind.RABBET],
    guest=((300, 400, 6), (100, 290, 0)),
    host_volume=math.nan,
    guest_volume=math.nan,
)
# Modification de chaque type, avec un effet sur la géométrie (vérifié par le test). Tourillons et
# faux tenons : contact long, sinon un seul élément quel que soit l'entraxe maximal.
CHANGES: dict[JointKind, Change] = {
    JointKind.MORTISE_TENON: Change("TenonThickness", 8),
    JointKind.TONGUE_GROOVE: Change("TongueThickness", 8),
    JointKind.RABBET: Change("Through", False, SHORT_RABBET),
    JointKind.DOWELS: Change("MaxSpacing", 90.0, LONG_CONTACTS[JointKind.DOWELS]),
    JointKind.LOOSE_TENON: Change("MaxSpacing", 90.0, LONG_CONTACTS[JointKind.LOOSE_TENON]),
    JointKind.BISCUIT: Change("MaxSpacing", 90.0, LONG_CONTACTS[JointKind.BISCUIT]),
    JointKind.HALF_LAP: Change("Depth", 8),
    JointKind.DOVETAIL: Change("TailCount", 2),
    JointKind.FOOT: Change("Columns", 3),
    JointKind.SHELF_PINS: Change("Rows", 5),
    JointKind.DRAWER_SLIDE: Change("Length", 400),
}
# Types sans modification annulable ni propriété à recréer, avec la raison.
WITHOUT_CHANGE: dict[JointKind, str] = {
    JointKind.MITER: "aucune propriété propre : l'angle vient de la position des deux pièces (A4)",
    JointKind.GLUE: "aucune propriété propre : la colle n'usine rien (lot GL)",
}
TUNABLE = [scenario for kind, scenario in MONTAGES.items() if kind in CHANGES]


def test_chaque_type_a_une_modification_ou_une_exclusion() -> None:
    assert set(CHANGES) | set(WITHOUT_CHANGE) == set(MONTAGES)
    assert not set(CHANGES) & set(WITHOUT_CHANGE)


def test_l_exclusion_est_justifiee(document: Any) -> None:
    """Un type exclu n'a vraiment aucune propriété propre ; un type modifiable en a une."""
    for kind, scenario in MONTAGES.items():
        joint_class = type(build(document, scenario).joint.Proxy)
        common = {"HostPart", "GuestPart", "Version"}
        own = {spec.name for spec in joint_class.specs()} - common
        assert (kind in WITHOUT_CHANGE) == (not own), kind
        if kind in CHANGES:
            assert CHANGES[kind].prop in own, kind


# --- R1 et T5 : réouverture (comme O8) ---------------------------------------------------


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=IDS)
def test_reouverture_a_l_identique(document: Any, rouvrir: Reopen, scenario: Scenario) -> None:
    montage = build(document, scenario)
    before = snapshot(document)
    name = montage.joint.Name
    doc = rouvrir(document)
    assert snapshot(doc) == before
    assert stale_or_invalid(doc) == []
    joint = by_name(doc, name)
    module, cls = PROXIES[scenario.factory]
    proxy = type(joint.Proxy)
    assert (proxy.__module__, proxy.__name__) == (
        f"freecad.menuiserie.features.joints.{module}",
        cls,
    )
    assert joint.Proxy.dumps() is None
    assert joint.Version == type(joint.Proxy).VERSION
    doc.recompute()
    restored = Montage(scenario, joint.HostPart, joint.GuestPart, joint)
    restored.assert_expected()


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=IDS)
def test_version_absente_migree(document: Any, rouvrir: Reopen, scenario: Scenario) -> None:
    joint = build(document, scenario).joint
    joint.removeProperty("Version")
    name = joint.Name
    restored = by_name(rouvrir(document), name)
    assert restored.Version == type(restored.Proxy).VERSION


@pytest.mark.parametrize("scenario", TUNABLE, ids=lambda s: s.name)
def test_propriete_absente_recreee(document: Any, rouvrir: Reopen, scenario: Scenario) -> None:
    """Ancien fichier (sans ``Version``) sans une propriété du type : recréée à son défaut."""
    joint = build(document, scenario).joint
    joint.removeProperty("Version")
    prop = CHANGES[scenario.kind].prop
    default = joint.getPropertyByName(prop)
    joint.removeProperty(prop)
    name = joint.Name
    assert by_name(rouvrir(document), name).getPropertyByName(prop) == default


# --- R1 et T5 : annuler / rétablir (comme O10) -------------------------------------------


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=IDS)
def test_annuler_retablir_la_creation(document: Any, scenario: Scenario) -> None:
    document.UndoMode = 1
    host, guest = blanks(document, scenario)
    count = len(document.Objects)
    document.openTransaction("Créer un assemblage")
    montage = assemble(scenario, host, guest)
    document.commitTransaction()
    assert len(document.Objects) == count + scenario.objects_created
    document.undo()
    assert len(document.Objects) == count
    assert (host.Visibility, guest.Visibility) == (True, True)
    document.redo()
    document.recompute()
    assert len(document.Objects) == count + scenario.objects_created
    assert (host.Visibility, guest.Visibility) == (False, False)
    montage.assert_expected()


def signature(montage: Montage) -> tuple[float, ...]:
    """Volumes des pièces usinées et de la forme de l'assemblage."""
    shape = montage.joint.Shape
    return (*montage.volumes(), 0.0 if shape.isNull() else float(shape.Volume))


@pytest.mark.parametrize("scenario", TUNABLE, ids=lambda s: s.name)
def test_annuler_une_modification(document: Any, scenario: Scenario) -> None:
    document.UndoMode = 1
    change = CHANGES[scenario.kind]
    montage = build(document, change.scenario or scenario)
    if change.scenario is None:
        montage.assert_expected()
    before = signature(montage)
    old = montage.joint.getPropertyByName(change.prop)
    document.openTransaction("Modifier un assemblage")
    setattr(montage.joint, change.prop, change.value)
    document.commitTransaction()
    document.recompute()
    new = montage.joint.getPropertyByName(change.prop)
    assert getattr(new, "Value", new) == pytest.approx(change.value)
    assert signature(montage) != pytest.approx(before)  # la géométrie a changé
    document.undo()
    document.recompute()
    assert montage.joint.getPropertyByName(change.prop) == old
    assert signature(montage) == pytest.approx(before)
    if change.scenario is None:
        montage.assert_expected()


# --- T5 : O13 et O14 sur un document aux treize types --------------------------------------


@pytest.fixture
def tous_les_types(document: Any) -> list[Montage]:
    """Les montages des treize types dans un même document, côte à côte, recalculés."""
    return [
        build(document, scenario, frame=spread_frame(scenario, index))
        for index, scenario in enumerate(MONTAGES.values())
    ]


def machined_parts(montages: list[Montage]) -> list[Any]:
    """Pièces usinées de tous les montages, sans doublon (une seule pièce pour un montage seul)."""
    parts = [api.machined_part_of(blank) for m in montages for blank in (m.host, m.guest)]
    return list({part.Name: part for part in parts}.values())


def test_pieces_usinees_outils_d_un_part_cut(tous_les_types: list[Montage]) -> None:
    doc = tous_les_types[0].host.Document
    for index, machined in enumerate(machined_parts(tous_les_types)):
        slab = doc.addObject("Part::Box", f"Bloc{index}")
        slab.Length = slab.Width = slab.Height = SLAB
        center = machined.Shape.BoundBox.Center
        slab.Placement.Base = center - App.Vector(SLAB / 2, SLAB / 2, SLAB / 2)
        cut = doc.addObject("Part::Cut", f"Coupe{index}")
        cut.Base, cut.Tool = slab, machined
        doc.recompute()
        assert cut.isValid()
        assert cut.Shape.Volume == pytest.approx(SLAB**3 - machined.Shape.Volume)


def test_vue_techdraw_de_tous_les_types(tous_les_types: list[Montage]) -> None:
    pytest.importorskip("TechDraw", reason="TechDraw non importable dans freecadcmd (critère G)")
    doc = tous_les_types[0].host.Document
    page = doc.addObject("TechDraw::DrawPage", "Page")
    page.Template = doc.addObject("TechDraw::DrawSVGTemplate", "Modele")
    view = doc.addObject("TechDraw::DrawViewPart", "Vue")
    page.addView(view)
    view.Source = machined_parts(tous_les_types)
    doc.recompute()
    assert view.isValid()


def test_export_et_import_step(tous_les_types: list[Montage], tmp_path: Path) -> None:
    import_module = pytest.importorskip("Import")
    for index, machined in enumerate(machined_parts(tous_les_types)):
        path = tmp_path / f"piece{index}.step"
        import_module.export([machined], str(path))
        shape = Part.read(str(path))
        assert shape.isValid()
        assert shape.Volume == pytest.approx(machined.Shape.Volume, rel=1e-6)


def test_document_ouvert_sans_l_atelier(tous_les_types: list[Montage], tmp_path: Path) -> None:
    doc = tous_les_types[0].host.Document
    expected = {obj.Name: obj.Shape.Volume for obj in machined_parts(tous_les_types)}
    assert_opens_without_workbench(doc, expected, tmp_path)
