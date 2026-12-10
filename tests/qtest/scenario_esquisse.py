# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest « découpe par esquisse » : vignette « Esquisse » du panneau « Découper » (ADR
0083, lot U-f).

Une planche de 600 x 400 x 18 mm. La vignette « Esquisse » (grisée avant ce lot) choisit la famille
« sketch » : la rubrique « Esquisse » apparaît, sans cotes de forme. « Nouvelle esquisse sur cette
face » crée une esquisse rattachée au parement, lie l'usinage, valide le panneau (une seule entrée
d'annulation) et ouvre l'esquisse en édition. Le contour dessiné (rectangle aux cotes nommées)
découpe la planche ; double-clic sur l'usinage : le panneau montre l'esquisse et ses cotes
nommées, une cote retapée change la planche et l'esquisse. Esquisse supprimée : avertissement dans
la vue rapport, planche entière, aucune erreur.
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher

from tests.qtest.aides import (
    Etapes,
    activer_faulthandler,
    attendre,
    bouton_annuler,
    bouton_ok,
    choisir,
    cliquer,
    enfant,
    fermer,
    formulaire,
    lancer,
    panneau_ouvert,
    preparer,
    selectionner,
    taper,
    vider_la_vue_rapport,
    vue_rapport,
)
from tests.qtest.angle_a_queues import controler_le_document
from tests.qtest.pieces import du_type, piece, retablir_tout, volume

DECOUPER = "Menuiserie_Cutout"
PANNEAU = "MachiningTaskPanel"
TYPE_USINAGE = "Menuiserie::PartMachining"
TYPE_PIECE_USINEE = "Menuiserie::MachinedPart"
TYPE_ESQUISSE = "Sketcher::SketchObject"
COTES = (600.0, 400.0, 18.0)
LARGEUR, HAUTEUR = 120.0, 60.0


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def dessiner_un_rectangle(esquisse: Any) -> None:
    """Rectangle de LARGEUR x HAUTEUR dont le coin est en (100, 50), cotes ``largeur`` et
    ``hauteur`` nommées."""
    coins = [App.Vector(100, 50, 0), App.Vector(100 + LARGEUR, 50, 0)]
    coins += [App.Vector(100 + LARGEUR, 50 + HAUTEUR, 0), App.Vector(100, 50 + HAUTEUR, 0)]
    for rang in range(4):
        esquisse.addGeometry(Part.LineSegment(coins[rang], coins[(rang + 1) % 4]), False)
    for rang in range(4):
        esquisse.addConstraint(Sketcher.Constraint("Coincident", rang, 2, (rang + 1) % 4, 1))
    esquisse.addConstraint(Sketcher.Constraint("Horizontal", 0))
    esquisse.addConstraint(Sketcher.Constraint("Horizontal", 2))
    esquisse.addConstraint(Sketcher.Constraint("Vertical", 1))
    esquisse.addConstraint(Sketcher.Constraint("Vertical", 3))
    esquisse.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, 0, 1, 100.0))
    esquisse.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 1, 50.0))
    large = esquisse.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, LARGEUR))
    haute = esquisse.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, HAUTEUR))
    esquisse.renameConstraint(large, "largeur")
    esquisse.renameConstraint(haute, "hauteur")


class Esquisse(Etapes):
    """Étapes jouées dans l'ordre sur la même planche."""

    doc: ClassVar[Any]
    planche: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioEsquisse")
        cls.addClassCleanup(fermer, cls.doc)
        cls.planche = piece(cls.doc, COTES, repere="P")
        cls.doc.recompute()

    def usinages(self) -> list[Any]:
        return du_type(self.doc, TYPE_USINAGE)

    def esquisses(self) -> list[Any]:
        return [obj for obj in self.doc.Objects if obj.TypeId == TYPE_ESQUISSE]

    def enlevee(self) -> float:
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == self.planche]
        pleine = COTES[0] * COTES[1] * COTES[2]
        return pleine - volume(usinee[0]) if usinee else 0.0

    def test_1_la_vignette_esquisse_est_active_et_change_la_famille(self) -> None:
        selectionner(self.planche)
        lancer(DECOUPER)
        form = formulaire(PANNEAU)
        vignette = enfant(form, "shape_sketch")
        self.assertTrue(vignette.isEnabled())
        cliquer(vignette)
        self.assertEqual(self.usinages()[-1].Family, "sketch")
        self.assertFalse(enfant(form, "sketchBox").isHidden())
        self.assertEqual(enfant(form, "sketch").count(), 1, "aucune esquisse dans le document")
        self.assertFalse(enfant(form, "editSketch").isEnabled())
        cliquer(bouton_annuler())
        self.assertEqual(self.usinages(), [])

    def test_2_nouvelle_esquisse_sur_la_face_valide_et_ouvre_l_esquisse(self) -> None:
        selectionner(self.planche)
        lancer(DECOUPER)
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "shape_sketch"))
        cliquer(enfant(form, "newSketch"))
        self.assertTrue(attendre(lambda: not panneau_ouvert() or self.edition_ouverte()))
        [esquisse] = self.esquisses()
        [usinage] = self.usinages()
        self.assertEqual(usinage.Sketch, esquisse)
        self.assertEqual(esquisse.MapMode, "FlatFace")
        support = getattr(esquisse, "AttachmentSupport", None) or esquisse.Support
        self.assertEqual(support[0][0], self.planche)
        self.assertEqual(usinage.Face, "Z+")
        self.assertTrue(attendre(self.edition_ouverte), "l'esquisse n'est pas ouverte")
        Gui.ActiveDocument.resetEdit()
        self.assertAlmostEqual(self.enlevee(), 0.0, delta=0.1, msg="esquisse vide : rien")
        controler_le_document(self, self.doc)

    @staticmethod
    def edition_ouverte() -> bool:
        return Gui.ActiveDocument.getInEdit() is not None

    def test_3_le_contour_dessine_decoupe_la_planche(self) -> None:
        [esquisse] = self.esquisses()
        dessiner_un_rectangle(esquisse)
        self.doc.recompute()
        self.assertAlmostEqual(self.enlevee(), LARGEUR * HAUTEUR * COTES[2], delta=1.0)
        controler_le_document(self, self.doc)

    def test_4_une_seule_entree_d_annulation_pour_la_creation(self) -> None:
        for _ in range(len(self.doc.UndoNames)):
            if not self.usinages():
                break
            lancer("Std_Undo")
        self.assertEqual(self.usinages(), [])
        retablir_tout(self.doc)
        self.assertEqual(len(self.usinages()), 1)

    def test_5_le_panneau_montre_l_esquisse_et_ses_cotes_nommees(self) -> None:
        usinage = self.usinages()[0]
        selectionner()
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        self.assertEqual(enfant(form, "sketch").currentData(), self.esquisses()[0].Name)
        self.assertTrue(enfant(form, "editSketch").isEnabled())
        self.assertAlmostEqual(float(enfant(form, "datum_largeur").property("rawValue")), LARGEUR)
        taper(enfant(form, "datum_largeur"), "200 mm")
        self.assertAlmostEqual(self.enlevee(), 200.0 * HAUTEUR * COTES[2], delta=1.0)
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertAlmostEqual(float(self.esquisses()[0].getDatum("largeur").Value), 200.0)
        controler_le_document(self, self.doc)

    def test_6_cote_nommee_changee_puis_annuler_rend_la_valeur(self) -> None:
        usinage = self.usinages()[0]
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        taper(enfant(form, "datum_hauteur"), "100 mm")
        self.assertAlmostEqual(self.enlevee(), 200.0 * 100.0 * COTES[2], delta=1.0)
        cliquer(bouton_annuler())
        self.assertAlmostEqual(self.enlevee(), 200.0 * HAUTEUR * COTES[2], delta=1.0)

    def test_7_profondeur_retapee(self) -> None:
        usinage = self.usinages()[0]
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "deep"))
        taper(enfant(form, "depth"), "5 mm")
        self.assertAlmostEqual(self.enlevee(), 200.0 * HAUTEUR * 5.0, delta=1.0)
        cliquer(bouton_ok())
        self.assertAlmostEqual(usinage.Depth.Value, 5.0)

    def test_8_choisir_une_autre_esquisse_dans_la_liste(self) -> None:
        autre = self.doc.addObject(TYPE_ESQUISSE, "Autre")
        autre.Placement = App.Placement(App.Vector(0, 0, COTES[2]), App.Rotation())
        autre.Label = "Autre esquisse"
        self.doc.recompute()
        usinage = self.usinages()[0]
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        choisir(enfant(form, "sketch"), 2)  # (aucune), esquisse du lot, autre
        self.assertEqual(usinage.Sketch, autre)
        choisir(enfant(form, "sketch"), 0)  # aucune
        self.assertIsNone(usinage.Sketch)
        cliquer(bouton_annuler())
        self.assertNotEqual(usinage.Sketch, None)
        controler_le_document(self, self.doc)

    def test_9_esquisse_supprimee_avertit_sans_erreur(self) -> None:
        usinage = self.usinages()[0]
        vider_la_vue_rapport()
        # comme « Édition > Supprimer » : une transaction, validée
        self.doc.openTransaction("Supprimer")
        for esquisse in self.esquisses():
            self.doc.removeObject(esquisse.Name)
        self.doc.commitTransaction()
        self.doc.recompute()
        # la vue rapport reçoit les messages par la boucle d'événements : on la laisse tourner
        attendre(lambda: "est ignoré" in vue_rapport())
        self.assertIn("est ignoré", vue_rapport())
        self.assertAlmostEqual(self.enlevee(), 0.0, delta=0.1)
        self.assertNotIn("Invalid", usinage.State)
        controler_le_document(self, self.doc)
