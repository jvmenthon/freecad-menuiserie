# SPDX-License-Identifier: LGPL-2.1-or-later
"""Entraxe maximal des tourillons, faux tenons et lamellos dans FreeCAD (ADR 0070) : nombre
calculé, recalcul, réouverture, ancien document avec ``Count``, annuler / rétablir."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.etat_objets import objet_casse, objet_invalide, raison_casse
from tests.integration.cadre import stale_or_invalid
from tests.integration.test_assemblages_persistance import by_name
from tests.integration.types_assemblages import (
    BISCUIT,
    DOWELS,
    LONG_CONTACTS,
    LOOSE_TENON,
    Scenario,
    build,
)

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = importlib.import_module("freecad.menuiserie.api")
joints_base = importlib.import_module("freecad.menuiserie.features.joints.base")

SCENARIOS = (DOWELS, LOOSE_TENON, BISCUIT)
IDS = [scenario.name for scenario in SCENARIOS]
DEFAULTS = {"make_dowels": 128.0, "make_loose_tenons": 150.0, "make_biscuits": 150.0}


def counted(joint: Any) -> int:
    return int(joints_base.resolved_for(joint).count)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=IDS)
def test_plus_de_propriete_nombre(document: Any, scenario: Scenario) -> None:
    joint = build(document, scenario).joint
    assert "Count" not in joint.PropertiesList
    assert joint.getTypeIdOfProperty("MaxSpacing") == "App::PropertyLength"
    assert joint.MaxSpacing.Value == DEFAULTS[scenario.factory]  # copié du réglage (défaut)


# Nombre de pièces sur un contact de 400 mm pour chaque entraxe maximal (règle de l'ADR 0070 :
# ceil(portée / entraxe) + 1, au moins 2, sans que deux pièces se touchent ; 0 = entraxe habituel).
# Portée = 400 - 2 x bord : tourillons Ø 10 (bord 25, portée 350), faux tenons 6 x 20 et biscuit
# n° 20 (bord 50, portée 300 ; ils ne se touchent pas à 20 mm d'entraxe : 15 faux tenons de 20 mm,
# 6 biscuits de 56 mm).
LONG_COUNTS = {
    JointKind.DOWELS: {0: 4, 1000: 2, 150: 4, 90: 5, 60: 7, 20: 19},
    JointKind.LOOSE_TENON: {0: 3, 1000: 2, 150: 3, 90: 5, 60: 6, 20: 15},
    JointKind.BISCUIT: {0: 3, 1000: 2, 150: 3, 90: 5, 60: 6, 20: 6},
}
LONG = [LONG_CONTACTS[scenario.kind] for scenario in SCENARIOS]


@pytest.mark.parametrize("scenario", LONG, ids=IDS)
@pytest.mark.parametrize("spacing", [1000, 150, 90, 60, 20, 0])
def test_recalcul_apres_changement_d_entraxe(
    document: Any, scenario: Scenario, spacing: int
) -> None:
    """Sur un contact long, chaque entraxe donne son nombre exact ; la forme de l'assemblage
    suit (un volume par pièce rapportée)."""
    montage = build(document, scenario)
    joint = montage.joint
    joint.MaxSpacing = spacing
    document.recompute()
    assert stale_or_invalid(document) == []
    assert counted(joint) == LONG_COUNTS[scenario.kind][spacing]
    machined = [api.machined_part_of(blank) for blank in (montage.host, montage.guest)]
    assert all(m.isValid() and len(m.Shape.Solids) == 1 for m in machined)


@pytest.mark.parametrize("scenario", LONG, ids=IDS)
def test_le_nombre_decroit_avec_l_entraxe_et_change_les_volumes(
    document: Any, scenario: Scenario
) -> None:
    montage = build(document, scenario)
    seen = []
    for spacing in (1000, 150, 90, 60, 20):
        montage.joint.MaxSpacing = spacing
        document.recompute()
        seen.append((counted(montage.joint), montage.volumes()[0]))
    counts = [count for count, _ in seen]
    assert counts == sorted(counts) and counts[0] < counts[-1]
    volumes = [volume for _, volume in seen]
    assert volumes[0] > volumes[-1]  # plus de mortaises : l'hôte perd plus de matière


@pytest.mark.parametrize("scenario", LONG, ids=IDS)
@pytest.mark.parametrize("value", [5, 1001, -3])
def test_entraxe_invalide_refuse_sans_planter(
    document: Any, scenario: Scenario, value: float
) -> None:
    joint = build(document, scenario).joint
    joint.MaxSpacing = value
    document.recompute()
    # FreeCAD ramène une longueur négative à 0 (entraxe habituel) ; une autre valeur hors bornes
    # (10 à 1000 mm) reste saisie et le recalcul défait l'assemblage avec la raison.
    assert joint.MaxSpacing.Value == max(value, 0.0)
    if value < 0:
        assert not objet_casse(joint)
        assert counted(joint) == LONG_COUNTS[scenario.kind][0]
    else:
        assert objet_invalide(joint)
        assert f"MaxSpacing = {float(value)}" in raison_casse(joint)
        assert "entre 10 et 1000 mm" in raison_casse(joint)
    joint.MaxSpacing = 90
    document.recompute()
    assert stale_or_invalid(document) == []
    assert counted(joint) == LONG_COUNTS[scenario.kind][90]


@pytest.mark.parametrize("scenario", LONG, ids=IDS)
def test_reouverture_garde_l_entraxe_et_le_nombre(
    document: Any, rouvrir: Callable[[Any], Any], scenario: Scenario
) -> None:
    joint = build(document, scenario).joint
    joint.MaxSpacing = 60
    document.recompute()
    assert counted(joint) == LONG_COUNTS[scenario.kind][60]
    name = joint.Name
    doc = rouvrir(document)
    restored = by_name(doc, name)
    assert restored.MaxSpacing.Value == 60
    assert "Count" not in restored.PropertiesList
    doc.recompute()
    assert counted(restored) == LONG_COUNTS[scenario.kind][60]
    assert stale_or_invalid(doc) == []


@pytest.mark.parametrize("scenario", SCENARIOS, ids=IDS)
def test_ancien_document_avec_nombre(
    document: Any, rouvrir: Callable[[Any], Any], scenario: Scenario
) -> None:
    """Fichier de version 1 : ``Count`` saisi, pas de ``MaxSpacing`` ; à la réouverture le
    nombre disparaît et l'entraxe historique est ajouté, sans erreur."""
    joint = build(document, scenario).joint
    joint.addProperty("App::PropertyIntegerConstraint", "Count", "Mortaises", "ancien nombre")
    joint.Count = (7, 0, 50, 1)
    joint.removeProperty("MaxSpacing")
    joint.Version = 1
    name = joint.Name
    doc = rouvrir(document)
    restored = by_name(doc, name)
    assert "Count" not in restored.PropertiesList
    assert restored.MaxSpacing.Value == DEFAULTS[scenario.factory]
    assert restored.Version == type(restored.Proxy).VERSION == 2
    doc.recompute()
    assert stale_or_invalid(doc) == []


@pytest.mark.parametrize("scenario", LONG, ids=IDS)
def test_annuler_retablir_l_entraxe(document: Any, scenario: Scenario) -> None:
    document.UndoMode = 1
    joint = build(document, scenario).joint
    before = joint.MaxSpacing.Value
    count = counted(joint)
    document.openTransaction("entraxe")
    joint.MaxSpacing = 45
    document.commitTransaction()
    document.recompute()
    changed = counted(joint)
    assert changed != count  # l'entraxe de 45 mm change vraiment le nombre
    document.undo()
    document.recompute()
    assert joint.MaxSpacing.Value == before
    assert counted(joint) == count
    document.redo()
    document.recompute()
    assert joint.MaxSpacing.Value == 45
    assert counted(joint) == changed
    assert stale_or_invalid(document) == []


def test_api_refuse_le_nombre(document: Any) -> None:
    with pytest.raises((TypeError, ValueError)):
        build(document, DOWELS, count=3)
