# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest S12 : une traverse assemblée, répétée le long de son montant.

Commande « Répéter » et son panneau (mode « Nombre et pas », nombre, pas), puis « Modifier la
répétition » depuis une copie (nombre, puis pas), la recopie des assemblages décochée et un
tenon-mortaise posé à la main sur une copie, qui doit tenir quand le pas change encore (PR #260),
puis « Dissocier la répétition » : toutes les copies deviennent libres, la répétition part.
Puis une planche percée : « Recopier les usinages » décochée et recochée, et le perçage d'origine
supprimé dans l'arbre, qui emporte les perçages recopiés (ADR 0090).
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

from freecad.menuiserie import api
from tests.etat_objets import objet_casse, raison_casse
from tests.gui.verifications_assemblages import usinee_de
from tests.qtest.aides import (
    Etapes,
    ReponseAuxBoites,
    activer_faulthandler,
    attendre,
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
from tests.qtest.pieces import (
    assemblages,
    commande_active,
    du_type,
    erreurs_python,
    retablir_tout,
    tenon_mortaise,
)

TENON_MORTAISE = "Menuiserie_MortiseTenon"
REPETER = "Menuiserie_Repeat"
MODIFIER = "Menuiserie_RepeatEdit"
DISSOCIER = "Menuiserie_RepeatDissociate"
PANNEAU_REPETITION = "RepeatTaskPanel"
TYPE_PIECE = "Menuiserie::WoodPart"
TYPE_REPETITION = "Menuiserie::Repeat"
NOMBRE_ET_PAS = 0  # première ligne de la liste « mode de saisie »
DEPART = 60.0  # abscisse de la traverse d'origine
TOLERANCE_MM = 1e-6


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


class Repetition(Etapes):
    """Étapes jouées dans l'ordre sur le même document."""

    doc: ClassVar[Any]
    montant: ClassVar[Any]
    traverse: ClassVar[Any]
    une_mortaise: ClassVar[float] = 0.0

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioRepetition")
        cls.addClassCleanup(fermer, cls.doc)
        cls.montant, cls.traverse = tenon_mortaise(cls.doc)
        vider_la_vue_rapport()

    def copies(self) -> list[Any]:
        """Les traverses créées par la répétition, dans l'ordre de création."""
        return [
            brute
            for brute in du_type(self.doc, TYPE_PIECE)
            if brute not in (self.montant, self.traverse)
        ]

    def abscisses(self) -> list[float]:
        return [round(copie.Placement.Base.x, 6) for copie in self.copies()]

    def controler_les_assemblages(self, nombre: int) -> None:
        """``nombre`` assemblages valides, et autant de mortaises dans le montant resté en un
        seul solide."""
        tous = assemblages(self.doc)
        self.assertEqual(len(tous), nombre, [a.Label for a in tous])
        for assemblage in tous:
            self.assertFalse(objet_casse(assemblage), assemblage.Label)
        usine = usinee_de(self.montant).Shape
        self.assertEqual(len(usine.Solids), 1)
        mortaise = self.montant.Shape.Volume - usine.Volume
        self.assertGreater(mortaise, 0.0)
        if not self.une_mortaise:
            type(self).une_mortaise = mortaise / nombre
        self.assertAlmostEqual(mortaise, nombre * type(self).une_mortaise, delta=1.0)
        controler_le_document(self, self.doc)

    def ouvrir_la_modification(self) -> Any:
        selectionner(self.copies()[0])
        lancer(MODIFIER)
        return formulaire(PANNEAU_REPETITION)

    def test_1_repeter_quatre_fois(self) -> None:
        selectionner(self.traverse)
        self.assertFalse(commande_active(DISSOCIER), "« Dissocier » actif sur l'original")
        lancer(REPETER)
        form = formulaire(PANNEAU_REPETITION)
        for axe in "XYZ":  # copie proposée sur l'axe de l'épaisseur (jv, 2026-12-04) : X seul
            if enfant(form, f"axis{axe}").isChecked() != (axe == "X"):
                cliquer(enfant(form, f"axis{axe}"))
        choisir(enfant(form, "spacing"), NOMBRE_ET_PAS)
        taper(enfant(form, "countX"), "4")
        taper(enfant(form, "stepX"), "100 mm")
        self.assertTrue(enfant(form, "errorLabel").isHidden(), enfant(form, "errorLabel").text())
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(self.abscisses(), [DEPART + 100.0, DEPART + 200.0, DEPART + 300.0])
        self.controler_les_assemblages(4)
        self.assertEqual(len(self.doc.UndoNames), 1, self.doc.UndoNames)

    def test_2_changer_le_nombre_puis_le_pas(self) -> None:
        form = self.ouvrir_la_modification()
        self.assertEqual(enfant(form, "countX").value(), 4)
        self.assertAlmostEqual(enfant(form, "stepX").property("rawValue"), 100.0)
        taper(enfant(form, "countX"), "5")
        taper(enfant(form, "stepX"), "120 mm")
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(self.abscisses(), [DEPART + 120.0 * rang for rang in range(1, 5)])
        self.controler_les_assemblages(5)
        self.assertEqual(len(self.doc.UndoNames), 2, self.doc.UndoNames)

    def test_3_assemblage_pose_a_la_main_sur_une_copie(self) -> None:
        """Recopie des assemblages décochée : les copies n'en ont plus ; un tenon-mortaise posé
        à la main sur la première tient quand le pas change (PR #260)."""
        form = self.ouvrir_la_modification()
        self.assertTrue(enfant(form, "copyJoints").isChecked())
        cliquer(enfant(form, "copyJoints"))
        cliquer(bouton_ok())
        gardes = {a.GuestPart for a in assemblages(self.doc)}
        self.assertEqual(gardes, {self.traverse})
        copie = self.copies()[0]
        selectionner(copie, self.montant)
        lancer(TENON_MORTAISE)
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        (a_la_main,) = (a for a in assemblages(self.doc) if a.GuestPart is copie)
        self.assertFalse(objet_casse(a_la_main), raison_casse(a_la_main))
        form = self.ouvrir_la_modification()
        taper(enfant(form, "stepX"), "110 mm")
        self.assertTrue(enfant(form, "errorLabel").isHidden(), enfant(form, "errorLabel").text())
        cliquer(bouton_ok())
        self.assertAlmostEqual(copie.Placement.Base.x, DEPART + 110.0, delta=TOLERANCE_MM)
        self.assertIn(a_la_main, assemblages(self.doc))
        self.assertFalse(objet_casse(a_la_main), raison_casse(a_la_main))
        self.controler_les_assemblages(2)

    def test_4_dissocier_la_repetition(self) -> None:
        """Depuis la dernière copie, après confirmation (« Annuler » ne change rien), toute la
        répétition est dissociée (demande de jv, 2026-11-23) : les copies restent en place,
        libres, et la répétition disparaît."""
        derniere, abscisses = self.copies()[-1], self.abscisses()
        entrees = len(self.doc.UndoNames)
        selectionner(derniere)
        self.assertTrue(commande_active(DISSOCIER))
        with ReponseAuxBoites("Annuler") as refus:  # confirmation (jv, 2026-11-24)
            lancer(DISSOCIER)
        self.assertEqual(len(refus.vues), 1)
        self.assertIn("deviennent des pièces libres", refus.vues[0][1])
        self.assertEqual(len(self.doc.UndoNames), entrees, self.doc.UndoNames)
        self.assertEqual(len(du_type(self.doc, TYPE_REPETITION)), 1)
        with ReponseAuxBoites("Dissocier"):
            lancer(DISSOCIER)
        self.assertEqual(len(self.doc.UndoNames), entrees + 1, self.doc.UndoNames)
        self.assertEqual(du_type(self.doc, TYPE_REPETITION), [])
        self.assertEqual(self.abscisses(), abscisses)
        for copie in self.copies():
            selectionner()
            selectionner(copie)
            # Redevenue une pièce ordinaire : on peut la répéter, plus la dissocier.
            self.assertTrue(commande_active(REPETER), copie.Label)
            self.assertFalse(commande_active(DISSOCIER), copie.Label)
            self.assertFalse(commande_active(MODIFIER), copie.Label)
        self.controler_les_assemblages(2)

    def test_5_tout_annuler(self) -> None:
        copies, abscisses = self.copies(), self.abscisses()
        for _ in self.doc.UndoNames:
            lancer("Std_Undo")
        self.doc.recompute()
        self.assertEqual(self.copies(), [])
        self.controler_les_assemblages(1)
        retablir_tout(self.doc)
        self.assertEqual(self.copies(), copies)
        self.assertEqual(self.abscisses(), abscisses)
        self.controler_les_assemblages(2)
        self.assertEqual(erreurs_python(vue_rapport()), [])


class UsinagesRecopies(Etapes):
    """Case « Recopier les usinages », jouée dans l'ordre sur une planche percée."""

    doc: ClassVar[Any]
    planche: ClassVar[Any]
    percage: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioRepetitionUsinages")
        cls.addClassCleanup(fermer, cls.doc)
        cls.planche = api.make_wood_part(400, 100, 20, "chene", mark="Planche", doc=cls.doc)
        cls.percage = api.make_drilling(cls.planche, api.Drilling())
        cls.doc.recompute()
        cls.doc.clearUndos()
        vider_la_vue_rapport()

    def percages(self) -> list[int]:
        """Nombre d'usinages de chaque copie."""
        copies = [obj for obj in du_type(self.doc, TYPE_PIECE) if obj != self.planche]
        return [len(api.machinings_of(copie)) for copie in copies]

    def test_1_decocher_puis_recocher(self) -> None:
        selectionner(self.planche)
        lancer(REPETER)
        form = formulaire(PANNEAU_REPETITION)
        self.assertTrue(enfant(form, "copyMachinings").isChecked())
        self.assertEqual(self.percages(), [1])  # copie proposée à l'ouverture, déjà percée
        cliquer(enfant(form, "copyMachinings"))
        self.assertEqual(self.percages(), [0])
        cliquer(enfant(form, "copyMachinings"))
        self.assertEqual(self.percages(), [1])
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(len(self.doc.UndoNames), 1, self.doc.UndoNames)

    def test_2_supprimer_le_percage_d_origine(self) -> None:
        """Les perçages recopiés partent après la suppression de FreeCAD, qui n'est pas gênée."""
        selectionner(self.percage)
        lancer("Std_Delete")
        self.assertTrue(attendre(lambda: self.percages() == [0]), self.percages())
        self.assertEqual(api.machinings_of(self.planche), [])
        self.assertEqual(erreurs_python(vue_rapport()), [])

    def test_3_tout_annuler_et_retablir(self) -> None:
        while self.doc.UndoCount:
            lancer("Std_Undo")
        self.doc.recompute()
        self.assertEqual(self.percages(), [])
        self.assertEqual(len(api.machinings_of(self.planche)), 1)
        retablir_tout(self.doc)
        self.assertEqual(self.percages(), [0])
        self.assertEqual(erreurs_python(vue_rapport()), [])
