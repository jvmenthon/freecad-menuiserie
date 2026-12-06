# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest S25 : le panneau « Structure » suit l'atelier actif (ADR 0046, ADR 0007 § 3).

Atelier Part activé : le dock est masqué et ses observateurs (document App, document Gui,
sélection) sont retirés ; retour dans Menuiserie : le dock est rouvert et ses observateurs posés.
Un dock fermé par l'utilisateur (croix) reste fermé après un aller-retour d'atelier.

Non simulés : le choix de l'atelier dans la liste déroulante (``Gui.activateWorkbench``).
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie.features.interface_settings import (
    remember_structure_closed as remember_closed,
)
from freecad.menuiserie.gui.structure_panel import DOCK_NAME
from freecad.menuiserie.gui.structure_sync import StructureSync
from tests.qtest.aides import (
    ATELIER,
    Etapes,
    activer_faulthandler,
    attendre,
    fermer,
    lancer,
    preparer,
    traiter_les_evenements,
    vider_la_vue_rapport,
    vue_rapport,
)
from tests.qtest.pieces import erreurs_python

PART = "PartWorkbench"
STRUCTURE = "Menuiserie_Structure"


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def activer(atelier: str) -> None:
    Gui.activateWorkbench(atelier)
    traiter_les_evenements()
    if Gui.activeWorkbench().name() != atelier:
        raise AssertionError(f"atelier {atelier} non activé")


def dock() -> Any:
    return Gui.getMainWindow().findChild(QtGui.QDockWidget, DOCK_NAME)


def observateurs_poses() -> bool:
    return bool(dock().findChild(StructureSync).attached)


class DockStructureEtAtelier(Etapes):
    """Étapes jouées dans l'ordre sur le même document."""

    doc: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioDockAtelier")
        cls.addClassCleanup(fermer, cls.doc)
        cls.addClassCleanup(remember_closed, False)
        cls.addClassCleanup(Gui.activateWorkbench, ATELIER)
        remember_closed(False)
        lancer(STRUCTURE)
        traiter_les_evenements()
        vider_la_vue_rapport()

    def test_1_dock_ouvert_dans_l_atelier(self) -> None:
        self.assertTrue(dock().isVisible(), "dock « Structure » fermé")
        self.assertTrue(observateurs_poses())

    def test_2_part_masque_le_dock_et_retire_les_observateurs(self) -> None:
        activer(PART)
        self.assertFalse(dock().isVisible(), "dock encore visible dans Part")
        self.assertFalse(observateurs_poses(), "observateurs encore posés dans Part")

    def test_3_retour_dans_l_atelier_rouvre_le_dock(self) -> None:
        activer(ATELIER)
        self.assertTrue(attendre(dock().isVisible), "dock non rouvert au retour")
        self.assertTrue(observateurs_poses(), "observateurs non reposés au retour")

    def test_4_dock_ferme_par_l_utilisateur_reste_ferme(self) -> None:
        dock().close()  # la croix : le choix de l'utilisateur est mémorisé
        traiter_les_evenements()
        self.assertFalse(dock().isVisible())
        activer(PART)
        activer(ATELIER)
        traiter_les_evenements()
        self.assertFalse(dock().isVisible(), "dock fermé par l'utilisateur rouvert par l'atelier")
        self.assertFalse(observateurs_poses())

    def test_5_aucune_erreur_python(self) -> None:
        self.assertEqual(erreurs_python(vue_rapport()), [])
