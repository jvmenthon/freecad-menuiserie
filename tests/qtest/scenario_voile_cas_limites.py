# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest : cas limites du voile de sélection (ADR 0086) : plusieurs documents, objet
supprimé pendant qu'il est voilé, couleur des préférences, changement d'atelier, pièce
``ShapedPart``, sous-objet d'un ``App::Part``. Lit l'état du graphe de scène, sans rendu.

    SCENARIO=tests.qtest.scenario_voile_cas_limites RAPPORT_QTEST=rapport.txt \\
        xvfb-run -a freecad tests/qtest/lanceur.py
"""

from __future__ import annotations

import unittest
from contextlib import ExitStack
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui

from tests.gui.noeuds_texture import aretes_gardees, commutateur, traces_des_aretes, voile_pose
from tests.qtest.aides import (
    ATELIER,
    activer_faulthandler,
    fermer,
    preparer,
    selectionner,
    traiter_les_evenements,
    vider_la_vue_rapport,
    vue_rapport,
)
from tests.qtest.scenario_textures_selection import COTES, bibliotheque_rayee

COULEUR = "SelectionColor"
PARAMS = "User parameter:BaseApp/Preferences/View"


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def constante(vobj: Any) -> tuple[float, ...]:
    """Couleur constante (r, g, b, a) du voile de la pièce affichée par ``vobj``."""
    from freecad.menuiserie.gui.textures import VEIL_INDEX

    noeud = commutateur(vobj).getChild(0).getChild(VEIL_INDEX).getChild(0)
    return tuple(noeud.constantColor.getValue().getValue())


class VoileCasLimites(unittest.TestCase):
    pile: ClassVar[ExitStack]
    doc: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.pile = ExitStack()
        cls.addClassCleanup(cls.pile.close)
        cls.pile.enter_context(bibliotheque_rayee())
        cls.doc = preparer("VoileA")
        cls.addClassCleanup(fermer, cls.doc)

    def piece(self, doc: Any = None) -> Any:
        from freecad.menuiserie.api import make_wood_part

        piece = make_wood_part(*COTES, "raye", doc=doc or self.doc)
        (doc or self.doc).recompute()
        traiter_les_evenements()
        return piece

    def setUp(self) -> None:
        Gui.Selection.clearSelection()
        traiter_les_evenements()
        vider_la_vue_rapport()

    def test_couleur_des_preferences(self) -> None:
        reglage = App.ParamGet(PARAMS)
        avant = reglage.GetUnsigned(COULEUR, 0x00ABFFFF)
        self.addCleanup(reglage.SetUnsigned, COULEUR, avant)
        piece = self.piece()
        reglage.SetUnsigned(COULEUR, 0xFF000000)
        selectionner(piece)
        rouge, vert, bleu, alpha = constante(piece.ViewObject)
        self.assertEqual((rouge, vert, bleu), (1.0, 0.0, 0.0))
        self.assertAlmostEqual(alpha, 0.4, places=2)

    def test_aretes_gardees_avec_le_voile(self) -> None:
        """Second tracé des arêtes actif avec le voile, coupé avec lui, inséré une seule fois."""
        piece = self.piece()
        selectionner(piece)
        self.assertTrue(aretes_gardees(piece.ViewObject))
        Gui.Selection.clearSelection()
        traiter_les_evenements()
        self.assertFalse(aretes_gardees(piece.ViewObject))
        selectionner(piece)
        self.assertEqual(len(traces_des_aretes(piece.ViewObject)), 1)

    def test_aretes_de_freecad_reconstruites(self) -> None:
        """Second tracé sorti du graphe (nœuds de FreeCAD reconstruits) : rattaché à la sélection
        suivante, sans doublon."""
        piece = self.piece()
        selectionner(piece)
        ((switch, parent),) = traces_des_aretes(piece.ViewObject)
        parent.removeChild(switch)
        Gui.Selection.clearSelection()
        selectionner(piece)
        self.assertEqual(len(traces_des_aretes(piece.ViewObject)), 1)
        self.assertTrue(aretes_gardees(piece.ViewObject))

    def test_plusieurs_documents(self) -> None:
        autre = preparer("VoileB")
        self.addCleanup(fermer, autre)
        a, b = self.piece(), self.piece(autre)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(a)
        Gui.Selection.addSelection(b)
        traiter_les_evenements()
        self.assertTrue(voile_pose(a.ViewObject) and voile_pose(b.ViewObject))
        Gui.Selection.removeSelection(a)
        traiter_les_evenements()
        self.assertFalse(voile_pose(a.ViewObject))
        self.assertTrue(voile_pose(b.ViewObject))

    def test_objet_supprime_pendant_le_voile(self) -> None:
        piece = self.piece()
        selectionner(piece)
        self.assertTrue(voile_pose(piece.ViewObject))
        nom = piece.Name
        self.doc.removeObject(nom)
        traiter_les_evenements()
        Gui.Selection.clearSelection()
        traiter_les_evenements()
        self.assertNotIn("Traceback", vue_rapport())
        self.assertNotIn("Error", vue_rapport())

    def test_document_ferme_pendant_le_voile(self) -> None:
        autre = preparer("VoileC")
        piece = self.piece(autre)
        selectionner(piece)
        App.closeDocument("VoileC")
        traiter_les_evenements()
        Gui.Selection.clearSelection()
        traiter_les_evenements()
        self.assertNotIn("Traceback", vue_rapport())

    def test_changement_d_atelier(self) -> None:
        piece = self.piece()
        selectionner(piece)
        self.assertTrue(voile_pose(piece.ViewObject))
        Gui.activateWorkbench("PartWorkbench")
        traiter_les_evenements()
        self.assertFalse(voile_pose(piece.ViewObject), "voile resté après avoir quitté l'atelier")
        Gui.activateWorkbench(ATELIER)
        traiter_les_evenements()
        self.assertTrue(voile_pose(piece.ViewObject), "voile non reposé à la réactivation")

    def test_piece_shaped(self) -> None:
        from freecad.menuiserie.api import make_shaped_part

        boite = self.doc.addObject("Part::Box", "Boite")
        self.doc.recompute()
        piece = make_shaped_part(boite, "raye")
        traiter_les_evenements()
        selectionner(piece)
        self.assertTrue(voile_pose(piece.ViewObject))

    def test_sous_objet_d_un_std_part(self) -> None:
        piece = self.piece()
        conteneur = self.doc.addObject("App::Part", "Conteneur")
        conteneur.addObject(piece)
        self.doc.recompute()
        traiter_les_evenements()
        # Clic dans l'arbre sur la pièce rangée dans le conteneur.
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(self.doc.Name, conteneur.Name, piece.Name + ".")
        traiter_les_evenements()
        vus = [(s.ObjectName, list(s.SubElementNames)) for s in Gui.Selection.getSelectionEx("*")]
        self.assertTrue(voile_pose(piece.ViewObject), f"pas de voile ; getSelectionEx = {vus}")

    def test_face_d_un_sous_objet_d_un_std_part(self) -> None:
        piece = self.piece()
        conteneur = self.doc.addObject("App::Part", "Conteneur2")
        conteneur.addObject(piece)
        self.doc.recompute()
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(self.doc.Name, conteneur.Name, piece.Name + ".Face1")
        traiter_les_evenements()
        self.assertFalse(voile_pose(piece.ViewObject))
