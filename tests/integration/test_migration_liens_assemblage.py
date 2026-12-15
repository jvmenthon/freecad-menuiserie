# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réouverture d'un ancien assemblage : liens globaux, ``Frames`` retiré (ADR 0054, issue #209).

Un assemblage d'avant l'ADR 0054 porte ``HostPart`` et ``GuestPart`` en ``App::PropertyLink`` ;
les essais de la PR #249 y ont ajouté un lien ``Frames`` (cycle avec le Std Part). La réouverture
(``onDocumentRestored`` -> ``migrate_links``) recrée les liens au type du schéma sans perdre les
pièces et retire ``Frames``.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pytest

from tests.integration.cadre import Cadre, stale_or_invalid

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
joints_base = importlib.import_module("freecad.menuiserie.features.joints.base")

Reopen = Callable[[Any], Any]
LINKS = ("HostPart", "GuestPart")
LEGACY = "App::PropertyLink"
GLOBAL = "App::PropertyLinkGlobal"


def _make_legacy(joint: Any, *, with_frames: bool = True) -> None:
    """Remet l'assemblage dans l'état d'avant l'ADR 0054, sans perdre ses pièces."""
    for spec in joints_base.COMMON_PROPERTIES[:2]:
        target = getattr(joint, spec.name)
        joint.setPropertyStatus(spec.name, "-ReadOnly")
        joint.removeProperty(spec.name)
        joint.addProperty(LEGACY, spec.name, spec.group)
        setattr(joint, spec.name, target)
    if with_frames:
        joint.addProperty("App::PropertyLinkList", "Frames", "Assemblage")


def _volumes(doc: Any) -> dict[str, float]:
    return {
        obj.Name: float(obj.Shape.Volume)
        for obj in doc.Objects
        if hasattr(obj, "Shape") and not obj.Shape.isNull()
    }


def _pieces(joint: Any) -> tuple[str, str]:
    return joint.HostPart.Name, joint.GuestPart.Name


def test_ancien_assemblage_rouvert_est_migre(cadre: Cadre, rouvrir: Reopen) -> None:
    joint = cadre.assemble_pair("M1", "T1")
    pieces = _pieces(joint)
    name = joint.Name
    volumes = _volumes(cadre.doc)
    _make_legacy(joint)
    assert {joint.getTypeIdOfProperty(link) for link in LINKS} == {LEGACY}
    assert "Frames" in joint.PropertiesList

    doc = rouvrir(cadre.doc)
    doc.recompute()
    migrated = doc.getObject(name)

    assert {migrated.getTypeIdOfProperty(link) for link in LINKS} == {GLOBAL}
    assert _pieces(migrated) == pieces
    assert "Frames" not in migrated.PropertiesList
    assert stale_or_invalid(doc) == []
    assert _volumes(doc) == pytest.approx(volumes)


def test_assemblage_deja_global_n_est_pas_modifie(cadre: Cadre, rouvrir: Reopen) -> None:
    """Un assemblage récent traverse la réouverture sans changer de type ni de pièces."""
    joint = cadre.assemble_pair("M1", "T1")
    pieces = _pieces(joint)
    name = joint.Name
    doc = rouvrir(cadre.doc)
    reopened = doc.getObject(name)
    assert {reopened.getTypeIdOfProperty(link) for link in LINKS} == {GLOBAL}
    assert _pieces(reopened) == pieces
    assert "Frames" not in reopened.PropertiesList


def test_frames_seul_est_retire(cadre: Cadre, rouvrir: Reopen) -> None:
    """Liens déjà globaux mais ``Frames`` resté d'un essai : retiré, pièces conservées."""
    joint = cadre.assemble_pair("M1", "T1")
    pieces = _pieces(joint)
    name = joint.Name
    joint.addProperty("App::PropertyLinkList", "Frames", "Assemblage")
    doc = rouvrir(cadre.doc)
    reopened = doc.getObject(name)
    assert "Frames" not in reopened.PropertiesList
    assert _pieces(reopened) == pieces
