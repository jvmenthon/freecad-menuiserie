# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest « esquisse posée sur chaque pièce » (issue #320, ADR 0089, lot 2) : trois
étagères de 600, 800 et 1000 mm découpées par la même esquisse, centrée sur son origine.

Le panneau « Découper » de la famille Esquisse propose le placement : « Sur cette pièce » est choisi
d'office (esquisse non rattachée), la position des autres formes (décalages, rotation) apparaît,
la liste donne le nombre d'utilisations. Chaque étagère est découpée en son centre. Le bandeau
nomme les deux autres pièces, un clic sur un nom sélectionne la pièce ; « Comme dessinée » masque
la position, « Sur cette pièce » la rend. « Rendre indépendante » copie l'esquisse en une entrée
d'annulation : le bandeau disparaît.
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui
import Sketcher

from tests.qtest.aides import (
    Etapes,
    activer_faulthandler,
    bouton_annuler,
    bouton_ok,
    choisir,
    cliquer,
    enfant,
    fermer,
    formulaire,
    lancer,
    preparer,
    selectionner,
    traiter_les_evenements,
)
from tests.qtest.angle_a_queues import controler_le_document
from tests.qtest.esquisses import rectangle_droit
from tests.qtest.pieces import du_type, piece, volume

DECOUPER = "Menuiserie_Cutout"
PANNEAU = "MachiningTaskPanel"
TYPE_USINAGE = "Menuiserie::PartMachining"
TYPE_PIECE_USINEE = "Menuiserie::MachinedPart"
TYPE_ESQUISSE = "Sketcher::SketchObject"
LONGUEURS = (600.0, 800.0, 1000.0)
LARGEUR_ETAGERE, EPAISSEUR = 300.0, 18.0
LARGEUR, HAUTEUR = 80.0, 20.0  # rectangle centré sur l'origine de l'esquisse


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def dessiner_un_rectangle_centre(esquisse: Any) -> None:
    """Rectangle de LARGEUR x HAUTEUR centré sur l'origine, cote ``largeur`` nommée."""
    demi_x, demi_y = LARGEUR / 2, HAUTEUR / 2
    coins = [App.Vector(-demi_x, -demi_y, 0), App.Vector(demi_x, -demi_y, 0)]
    coins += [App.Vector(demi_x, demi_y, 0), App.Vector(-demi_x, demi_y, 0)]
    rectangle_droit(esquisse, coins)
    esquisse.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 2, 1, -1, 1))
    large = esquisse.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, LARGEUR))
    esquisse.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, HAUTEUR))
    esquisse.renameConstraint(large, "largeur")


class EsquissePartagee(Etapes):
    """Étapes jouées dans l'ordre sur les mêmes trois étagères."""

    doc: ClassVar[Any]
    etageres: ClassVar[list[Any]]
    esquisse: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioEsquissePartagee")
        cls.addClassCleanup(fermer, cls.doc)
        cls.etageres = [
            piece(
                cls.doc,
                (longueur, LARGEUR_ETAGERE, EPAISSEUR),
                base=(0.0, 400.0 * rang, 0.0),
                repere=f"Étagère {rang + 1}",
            )
            for rang, longueur in enumerate(LONGUEURS)
        ]
        cls.esquisse = cls.doc.addObject(TYPE_ESQUISSE, "Poignee")
        cls.esquisse.Label = "Poignée oblongue"
        dessiner_un_rectangle_centre(cls.esquisse)
        cls.doc.recompute()

    def usinages(self) -> list[Any]:
        return du_type(self.doc, TYPE_USINAGE)

    def enlevee(self, etagere: Any) -> float:
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == etagere]
        pleine = etagere.Length.Value * etagere.Width.Value * etagere.Thickness.Value
        return pleine - volume(usinee[0]) if usinee else 0.0

    def test_1_trois_etageres_une_esquisse_sur_cette_piece(self) -> None:
        selectionner(*self.etageres)
        lancer(DECOUPER)
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "shape_sketch"))
        choisir(enfant(form, "sketch"), 1)  # (aucune), puis l'esquisse
        self.assertEqual(len(self.usinages()), 3)
        self.assertTrue(all(u.Sketch == self.esquisse for u in self.usinages()))
        self.assertTrue(all(u.SketchPlacement == "part" for u in self.usinages()))
        self.assertTrue(enfant(form, "sketchPlacementPart").isChecked())
        self.assertFalse(enfant(form, "sketchPlacementDrawn").isChecked())
        self.assertFalse(enfant(form, "offset_U").isHidden(), "la position est montrée")
        self.assertFalse(enfant(form, "field_ShapeRotation").isHidden())
        self.assertIn("(3 pièces)", enfant(form, "sketch").currentText())
        self.assertTrue(enfant(form, "sketchShare").isHidden(), "les trois sont dans le panneau")
        self.assertFalse(enfant(form, "sketchIndependent").isHidden())
        cliquer(bouton_ok())

    def test_2_chaque_etagere_est_decoupee_en_son_centre(self) -> None:
        for etagere in self.etageres:
            self.assertAlmostEqual(
                self.enlevee(etagere), LARGEUR * HAUTEUR * EPAISSEUR, delta=1.0, msg=etagere.Label
            )
        controler_le_document(self, self.doc)

    def test_3_le_bandeau_nomme_les_deux_autres_pieces(self) -> None:
        Gui.ActiveDocument.setEdit(self.usinages()[1], 0)
        form = formulaire(PANNEAU)
        bandeau = enfant(form, "sketchShare")
        self.assertFalse(bandeau.isHidden())
        self.assertIn("Esquisse partagée", bandeau.text())
        self.assertIn("Étagère 1", bandeau.text())
        self.assertIn("Étagère 3", bandeau.text())
        self.assertNotIn("Étagère 2", bandeau.text())
        bandeau.linkActivated.emit(self.usinages()[2].Name)
        traiter_les_evenements()
        # la pièce montrée à l'écran (la pièce usinée), pas l'ébauche masquée
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == self.etageres[2]]
        self.assertEqual(Gui.Selection.getSelection(), usinee)

    def test_4_comme_dessinee_masque_la_position_puis_sur_cette_piece_la_rend(self) -> None:
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "sketchPlacementDrawn"))
        self.assertEqual(self.usinages()[1].SketchPlacement, "drawn")
        self.assertTrue(enfant(form, "offset_U").isHidden())
        cliquer(enfant(form, "sketchPlacementPart"))
        self.assertEqual(self.usinages()[1].SketchPlacement, "part")
        self.assertFalse(enfant(form, "offset_U").isHidden())
        cliquer(bouton_annuler())

    def test_5_rendre_independante_copie_l_esquisse_en_une_entree(self) -> None:
        usinage = self.usinages()[1]
        avant = len(self.doc.UndoNames)
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "sketchIndependent"))
        self.assertNotEqual(usinage.Sketch, self.esquisse)
        self.assertIn("(copie)", usinage.Sketch.Label)
        self.assertTrue(enfant(form, "sketchShare").isHidden())
        self.assertTrue(enfant(form, "sketchIndependent").isHidden())
        cliquer(bouton_ok())
        self.assertEqual(len(self.doc.UndoNames), avant + 1)
        self.assertEqual(
            [u.Sketch for u in self.usinages() if u != usinage], [self.esquisse, self.esquisse]
        )
        self.assertAlmostEqual(
            self.enlevee(self.etageres[1]), LARGEUR * HAUTEUR * EPAISSEUR, delta=1
        )
        controler_le_document(self, self.doc)
