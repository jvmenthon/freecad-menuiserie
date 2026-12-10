# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest « empreinte » : commande « Empreinte » (ADR 0083, lot U-i, maquette F de jv).

Une étagère de 600 x 400 x 18 mm et deux montants de 45 x 45 x 700 mm qui la traversent.
Deux pièces sélectionnées : la première est découpée, la seconde la traverse ; le panneau montre
les trois étapes, le trou fait le montant plus 0,5 mm de jeu (OK : une entrée d'annulation, Ctrl+Z
la défait). Jeu retapé, profondeur donnée. Une seule pièce sélectionnée : « OK » attend la pièce
traversante désignée par un clic (la sélection simule le clic) ; Ctrl + clic en ajoute une autre,
la pastille ✕ la retire ; la pièce découpée elle-même est refusée. Double-clic sur l'empreinte :
le panneau revient prérempli. Le trou suit le montant déplacé ; un montant éloigné ne découpe rien
et avertit dans la vue rapport (« ne se touchent plus ») sans casser le document. « Annuler » ne
laisse rien.
"""

from __future__ import annotations

import unittest
from functools import partial
from typing import Any, ClassVar
from unittest import mock

import FreeCAD as App
import FreeCADGui as Gui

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

EMPREINTE = "Menuiserie_Footprint"
PANNEAU = "FootprintTaskPanel"
TYPE_USINAGE = "Menuiserie::PartMachining"
TYPE_PIECE_USINEE = "Menuiserie::MachinedPart"
CTRL = "freecad.menuiserie.gui.task_panels.footprint_pick._ctrl_pressed"
COTES = (600.0, 400.0, 18.0)
MONTANT = (45.0, 45.0, 700.0)
EPAISSEUR = 18.0


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


class Empreinte(Etapes):
    """Étapes jouées dans l'ordre sur la même étagère."""

    doc: ClassVar[Any]
    etagere: ClassVar[Any]
    gauche: ClassVar[Any]
    droit: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioEmpreinte")
        cls.addClassCleanup(fermer, cls.doc)
        cls.etagere = piece(cls.doc, COTES, repere="Étagère 2")
        cls.gauche = piece(cls.doc, MONTANT, base=(100.0, 100.0, -300.0), repere="Montant gauche")
        cls.droit = piece(cls.doc, MONTANT, base=(400.0, 100.0, -300.0), repere="Montant droit")
        cls.doc.recompute()

    def empreintes(self) -> list[Any]:
        return du_type(self.doc, TYPE_USINAGE)

    def enlevee(self) -> float:
        """Matière enlevée à l'étagère (mm³)."""
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == self.etagere]
        return volume(self.etagere) - volume(usinee[0]) if usinee else 0.0

    @staticmethod
    def grisee(action: Any) -> bool:
        return not action.isEnabled()

    def ouvrir(self, *pieces: Any) -> Any:
        selectionner(*pieces)
        lancer(EMPREINTE)
        return formulaire(PANNEAU)

    def cliquer_une_piece(self, piece_cliquee: Any, *, ctrl: bool = False) -> None:
        """Clic dans la vue 3D sur ``piece_cliquee`` (Ctrl enfoncé si ``ctrl``)."""
        with mock.patch(CTRL, return_value=ctrl):
            selectionner(piece_cliquee)
            attendre(lambda: not Gui.Selection.getSelection())  # clic transmis puis sélection vidée

    def test_1_la_commande_demande_une_piece(self) -> None:
        selectionner()
        action = Gui.Command.get(EMPREINTE).getAction()[0]
        attendre(partial(self.grisee, action))
        self.assertFalse(action.isEnabled())

    def test_2_deux_pieces_selectionnees_font_le_trou_du_montant_plus_le_jeu(self) -> None:
        form = self.ouvrir(self.etagere, self.gauche)
        self.assertIn("Étagère 2", enfant(form, "hostChip").text())
        self.assertIn("Montant gauche", enfant(form, "through_0").text())
        self.assertEqual(len(self.empreintes()), 1, "aperçu : l'empreinte existe dès l'ouverture")
        self.assertAlmostEqual(self.enlevee(), 46.0 * 46.0 * EPAISSEUR, delta=0.1)
        self.assertAlmostEqual(float(enfant(form, "gap").property("rawValue")), 0.5)
        self.assertEqual(enfant(form, "depthMode").currentIndex(), 0)  # débouchant
        self.assertEqual(self.empreintes()[0].Family, "footprint")
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertAlmostEqual(volume(self.gauche), 45.0 * 45.0 * 700.0, delta=0.1)  # intacte
        controler_le_document(self, self.doc)

    def test_3_une_seule_entree_d_annulation(self) -> None:
        lancer("Std_Undo")
        self.assertEqual(self.empreintes(), [], "un seul Ctrl+Z défait l'empreinte")
        self.assertAlmostEqual(self.enlevee(), 0.0, delta=0.1)
        retablir_tout(self.doc)
        self.assertEqual(len(self.empreintes()), 1)

    def test_4_jeu_et_profondeur_retapes_puis_annuler(self) -> None:
        avant, enlevee = len(self.doc.Objects), self.enlevee()
        form = self.ouvrir(self.etagere, self.droit)
        taper(enfant(form, "gap"), "2 mm")
        self.assertAlmostEqual(self.empreintes()[-1].FootprintGap.Value, 2.0)
        self.assertAlmostEqual(self.enlevee(), enlevee + 49.0 * 49.0 * EPAISSEUR, delta=0.2)
        choisir(enfant(form, "depthMode"), 1)  # profondeur donnée
        taper(enfant(form, "depth"), "5 mm")
        self.assertAlmostEqual(self.empreintes()[-1].Depth.Value, 5.0)
        self.assertAlmostEqual(self.enlevee(), enlevee + 49.0 * 49.0 * 5.0, delta=0.2)
        self.assertEqual(enfant(form, "messageLabel").text(), "")
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(len(self.doc.Objects), avant)
        self.assertAlmostEqual(self.enlevee(), enlevee, delta=0.1)
        controler_le_document(self, self.doc)

    def test_5_une_seule_piece_attend_la_piece_traversante(self) -> None:
        """OK est grisé tant qu'aucune pièce ne traverse ; un clic la désigne, Ctrl + clic en
        ajoute une autre, la pastille la retire."""
        enlevee = self.enlevee()
        form = self.ouvrir(self.etagere)
        self.assertFalse(bouton_ok().isEnabled())
        self.assertEqual(len(self.empreintes()), 1)  # celle du test 2 seulement
        self.cliquer_une_piece(self.etagere)  # la pièce découpée elle-même : refusée
        self.assertIn("propre pièce traversante", enfant(form, "messageLabel").text())
        self.assertFalse(bouton_ok().isEnabled())
        self.cliquer_une_piece(self.droit)
        self.assertTrue(attendre(lambda: len(self.empreintes()) == 2), "empreinte non créée")
        self.assertTrue(bouton_ok().isEnabled())
        self.cliquer_une_piece(self.gauche, ctrl=True)
        creee = self.empreintes()[-1]
        self.assertTrue(attendre(lambda: len(creee.ThroughParts) == 2))
        self.assertEqual({p.Name for p in creee.ThroughParts}, {self.droit.Name, self.gauche.Name})
        # retire la pastille du montant gauche (déjà empreint au test 2) : reste le droit
        cliquer(enfant(form, "through_1"))
        self.assertEqual([p.Name for p in creee.ThroughParts], [self.droit.Name])
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertGreater(self.enlevee(), enlevee)
        controler_le_document(self, self.doc)

    def test_6_double_clic_rouvre_le_panneau(self) -> None:
        empreinte = self.empreintes()[-1]
        selectionner()
        Gui.ActiveDocument.setEdit(empreinte, 0)
        form = formulaire(PANNEAU)
        self.assertIn("Étagère 2", enfant(form, "hostChip").text())
        self.assertEqual(len(empreinte.ThroughParts), 1)
        taper(enfant(form, "gap"), "1 mm")
        cliquer(bouton_ok())
        self.assertAlmostEqual(empreinte.FootprintGap.Value, 1.0)
        self.assertFalse(panneau_ouvert())
        controler_le_document(self, self.doc)

    def test_7_le_trou_suit_le_montant_et_les_pieces_qui_ne_se_touchent_plus_avertissent(
        self,
    ) -> None:
        empreinte = self.empreintes()[0]  # celle du montant gauche, jeu 0,5
        enlevee = self.enlevee()
        self.gauche.Placement.Base = App.Vector(250.0, 150.0, -300.0)
        self.doc.recompute()
        self.assertAlmostEqual(self.enlevee(), enlevee, delta=0.1)  # même volume, ailleurs
        vider_la_vue_rapport()
        self.gauche.Placement.Base = App.Vector(5000.0, 150.0, -300.0)
        self.doc.recompute()
        # l'empreinte du montant gauche (46 x 46 x 18 avec le jeu) disparaît ; celle du droit,
        # posée au test 5, reste
        self.assertAlmostEqual(self.enlevee(), enlevee - 46.0 * 46.0 * 18.0, delta=0.1)
        attendre(lambda: "ne se touchent plus" in vue_rapport())  # la vue rapport suit la boucle Qt
        self.assertIn("ne se touchent plus", vue_rapport())
        self.assertNotIn("Invalid", empreinte.State)
        controler_le_document(self, self.doc)

    def test_8_piece_traversante_supprimee_n_est_pas_une_erreur(self) -> None:
        vider_la_vue_rapport()
        self.doc.removeObject(self.gauche.Name)
        self.doc.recompute()
        attendre(lambda: "a perdu" in vue_rapport())  # la vue rapport suit la boucle Qt
        self.assertIn("a perdu", vue_rapport())
        controler_le_document(self, self.doc)
