# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest « contour » : commande « Contour » (ADR 0083, lot U-g, maquette C de jv).

Une étagère de 600 x 400 x 18 mm. Commande grisée sans pièce ; avec la pièce sélectionnée, le
panneau « Contour — Étagère 2 » s'ouvre sur le point 1 d'un contour à quatre coins (rien n'est
enlevé), avec son aide. Les gestes de la vue 3D (saisir, glisser, Échap, double-clic sur un côté,
Suppr) sont rejoués sur le **contrôleur du panneau** avec une vue de dessus simulée : un glissement
de souris en 3D n'est pas rejouable hors écran. Les champs du panneau (référence début / milieu /
fin, décalages, rayon) sont tapés au clavier ; un contour qui se recoupe est refusé (message, forme
valide gardée) ; « OK » est une seule entrée d'annulation ; double-clic sur l'usinage : panneau
prérempli ; « Annuler » ne laisse rien.
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

import FreeCADGui as Gui

from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import active
from tests.qtest.aides import (
    Etapes,
    activer_faulthandler,
    attendre,
    bouton_annuler,
    bouton_ok,
    capturer,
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
)
from tests.qtest.angle_a_queues import controler_le_document
from tests.qtest.pieces import du_type, piece, retablir_tout, volume

CONTOUR = "Menuiserie_Contour"
PANNEAU = "ContourTaskPanel"
TYPE_USINAGE = "Menuiserie::PartMachining"
TYPE_PIECE_USINEE = "Menuiserie::MachinedPart"
COTES = (600.0, 400.0, 18.0)
EPAISSEUR = 18.0
ECHELLE = 2.0  # pixels par mm de la vue de dessus simulée
ORIGINE = (100.0, 50.0)


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


class Dessus:
    """Vue de dessus simulée du plan de la face : ``ECHELLE`` pixels par mm."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return ORIGINE[0] + at[0] * ECHELLE, ORIGINE[1] + at[1] * ECHELLE

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return (pixel[0] - ORIGINE[0]) / ECHELLE, (pixel[1] - ORIGINE[1]) / ECHELLE

    def mm(self, pixels: float) -> float:
        return pixels / ECHELLE


def pixel(u: float, v: float) -> tuple[float, float]:
    return Dessus().to_screen((u, v))


class Contour(Etapes):
    """Étapes jouées dans l'ordre sur la même étagère."""

    doc: ClassVar[Any]
    etagere: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioContour")
        cls.addClassCleanup(fermer, cls.doc)
        cls.etagere = piece(cls.doc, COTES, repere="Étagère 2")
        cls.doc.recompute()

    def contours(self) -> list[Any]:
        return du_type(self.doc, TYPE_USINAGE)

    def enlevee(self) -> float:
        """Matière enlevée à l'étagère (mm³)."""
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == self.etagere]
        return volume(self.etagere) - volume(usinee[0]) if usinee else 0.0

    def panneau(self) -> Any:
        """Panneau Python ouvert sur le document du scénario (son contrôleur de contour)."""
        courant = active.current(task_control.panel_key(self.doc))
        assert courant is not None, "aucun panneau de l'atelier ouvert"
        return courant

    def test_01_la_commande_demande_une_piece(self) -> None:
        selectionner()
        action = Gui.Command.get(CONTOUR).getAction()[0]
        attendre(lambda: not action.isEnabled())
        self.assertFalse(action.isEnabled())

    def test_02_le_panneau_s_ouvre_sur_un_contour_a_quatre_coins(self) -> None:
        selectionner(self.etagere)
        lancer(CONTOUR)
        form = formulaire(PANNEAU)
        self.assertIn("Étagère 2", form.windowTitle())
        self.assertTrue(form.windowTitle().startswith("Contour"))
        self.assertEqual(enfant(form, "pointBox").title(), "Point 1")
        self.assertIn("Glisser un point", enfant(form, "helpLabel").text())
        self.assertIn("Échap", enfant(form, "helpLabel").text())
        [usinage] = self.contours()
        self.assertEqual(usinage.Family, "contour")
        self.assertEqual(len(usinage.ShapePoints), 4)
        self.assertAlmostEqual(self.enlevee(), 0.0, delta=0.01)  # la pièce entière
        self.assertEqual(enfant(form, "reference_U").currentData(), "start")
        capturer("panneau-contour")

    def test_03_glisser_un_point_enleve_de_la_matiere(self) -> None:
        editeur = self.panneau().editor
        vue = Dessus()
        self.assertTrue(editeur.press(vue, pixel(600, 400)))  # le point 3 (fin, fin)
        self.assertTrue(editeur.dragging)
        self.assertTrue(editeur.move(vue, pixel(550.2, 400.3)))  # aimanté au millimètre
        self.assertTrue(editeur.release())
        self.assertEqual(editeur.points()[2], (550.0, 400.0))
        self.assertEqual(enfant(formulaire(PANNEAU), "pointBox").title(), "Point 3")
        self.assertAlmostEqual(self.enlevee(), 50.0 * 400.0 / 2 * EPAISSEUR, delta=0.5)

    def test_04_les_champs_du_panneau_reglent_le_point_actif(self) -> None:
        form = formulaire(PANNEAU)
        self.assertEqual(enfant(form, "reference_U").currentData(), "end")  # point 3 : fin, fin
        self.assertAlmostEqual(float(enfant(form, "offset_U").property("rawValue")), 50.0)
        choisir(enfant(form, "reference_U"), 0)  # début : la position ne bouge pas
        self.assertAlmostEqual(float(enfant(form, "offset_U").property("rawValue")), 550.0)
        self.assertAlmostEqual(self.enlevee(), 50.0 * 400.0 / 2 * EPAISSEUR, delta=0.5)
        choisir(enfant(form, "reference_U"), 2)  # fin : de nouveau 50 mm
        taper(enfant(form, "offset_U"), "80 mm")  # à 80 mm de la fin
        self.assertEqual(self.panneau().editor.points()[2], (520.0, 400.0))
        self.assertAlmostEqual(self.enlevee(), 80.0 * 400.0 / 2 * EPAISSEUR, delta=0.5)
        taper(enfant(form, "offset_V"), "350 mm")  # à 350 mm du chant de fin, soit v = 50
        self.assertEqual(self.panneau().editor.points()[2], (520.0, 50.0))

    def test_05_un_contour_qui_se_recoupe_est_refuse(self) -> None:
        form = formulaire(PANNEAU)
        avant = self.enlevee()
        taper(enfant(form, "offset_V"), "-100 mm")  # v = 500 : hors de la brute
        self.assertIn("hors de la pièce", enfant(form, "messageLabel").text())
        self.assertAlmostEqual(self.enlevee(), avant, delta=0.5)  # dernière forme valide gardée
        taper(enfant(form, "offset_V"), "350 mm")
        self.assertEqual(enfant(form, "messageLabel").text(), "")

    def test_06_double_clic_sur_un_cote_ajoute_un_point_et_suppr_le_retire(self) -> None:
        editeur = self.panneau().editor
        self.assertTrue(editeur.double_click(Dessus(), pixel(0, 200)))  # le côté gauche
        self.assertEqual(len(self.contours()[0].ShapePoints), 5)
        self.assertEqual(enfant(formulaire(PANNEAU), "pointBox").title(), "Point 5")
        self.assertTrue(editeur.delete_active())
        self.assertEqual(len(self.contours()[0].ShapePoints), 4)

    def test_07_rayon_et_echap(self) -> None:
        form = formulaire(PANNEAU)
        editeur = self.panneau().editor
        vue = Dessus()
        editeur.press(vue, pixel(0, 0))
        editeur.release()
        taper(enfant(form, "radius"), "30 mm")
        self.assertAlmostEqual(self.contours()[0].ShapePoints[0].z, 30.0)
        avant = self.enlevee()
        editeur.press(vue, pixel(0, 400))
        editeur.move(vue, pixel(100, 300))
        self.assertTrue(editeur.escape())  # le geste est annulé
        self.assertEqual(editeur.points()[3], (0.0, 400.0))
        self.assertAlmostEqual(self.enlevee(), avant, delta=0.5)

    def test_08_ok_est_une_seule_entree_d_annulation(self) -> None:
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertGreater(self.enlevee(), 0.0)
        controler_le_document(self, self.doc)
        lancer("Std_Undo")
        self.assertEqual(self.contours(), [], "un seul Ctrl+Z défait tout le contour")
        retablir_tout(self.doc)
        self.assertEqual(len(self.contours()), 1)

    def test_09_double_clic_rouvre_le_panneau_prerempli_et_annuler_ne_laisse_rien(self) -> None:
        usinage = self.contours()[0]
        points = [tuple(p) for p in usinage.ShapePoints]
        enlevee = self.enlevee()
        selectionner()
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        self.assertEqual(enfant(form, "pointBox").title(), "Point 1")
        self.assertAlmostEqual(float(enfant(form, "radius").property("rawValue")), 30.0)
        taper(enfant(form, "offset_U"), "20 mm")
        self.assertNotEqual(self.contours()[0].ShapePoints[0].x, points[0][0])
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertEqual([tuple(p) for p in self.contours()[0].ShapePoints], points)
        self.assertAlmostEqual(self.enlevee(), enlevee, delta=0.5)
        controler_le_document(self, self.doc)

    def test_10_la_commande_rouvre_le_contour_existant(self) -> None:
        selectionner(self.etagere)
        lancer(CONTOUR)
        formulaire(PANNEAU)
        self.assertEqual(len(self.contours()), 1, "pas de second contour")
        cliquer(bouton_annuler())
        self.assertTrue(attendre(lambda: not panneau_ouvert()))
        self.assertEqual(len(self.contours()), 1)
        controler_le_document(self, self.doc)
