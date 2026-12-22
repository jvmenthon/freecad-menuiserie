# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest S26 : « Vérifier l'assemblage », le tableau ancré (ADR 0085, critères V7 et V9).

Cinq pièces : A et B empilées (contact sans assemblage), C et D qui se traversent (collision), E à
10 mm de A (dans le vide, rapprochable). La commande ouvre le tableau sous la vue 3D et calcule
par paquets : aucune commande n'est grisée, le résumé est celui de l'api. Un clic sur une ligne
sélectionne ses pièces et dessine le volume commun ou la face de contact sans rien écrire dans
le document (aucune entrée d'annulation). « Assembler… » propose les types d'assemblage, grise
les impossibles (raison en infobulle) et ouvre le panneau du choisi ; « Coller » crée un Collage
(une entrée d'annulation) et le tableau se refait seul ; « Rapprocher… » ouvre la fenêtre
« Pièces proches » ; un recalcul du document relance la vérification et « Revérifier » la refait.
Deux documents gardent chacun leur rapport ;
fermer un document efface le sien et retire la mise en évidence.

La case « Uniquement la sélection » reflète la portée (cochée s'il y avait une sélection au
lancement) et la change à la main. Pendant qu'un menu d'« Assembler… » est ouvert, une
revérification qui finit ne reconstruit pas le tableau (le menu a pour parent le dock, la mise à
jour attend la fin de l'action).

Non simulés : le clic dans la vue 3D (``Gui.Selection``), le calcul par paquets (``QTimer`` réel,
attendu par ``attendre``).
"""

from __future__ import annotations

import unittest
from functools import partial
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie import api
from freecad.menuiserie.core.interference import Nature, ReportRow, RowAction, summary_text
from freecad.menuiserie.features.i18n import translate_text
from freecad.menuiserie.gui.interference_dock import (
    DOCK_NAME,
    RECHECK_NAME,
    SELECTION_NAME,
    SUMMARY_NAME,
    InterferencePanel,
    panel,
)
from freecad.menuiserie.gui.interference_table import action_button
from tests.qtest.aides import (
    Etapes,
    ReponseAuMenu,
    ReponseAuxBoites,
    activer_faulthandler,
    attendre,
    bouton_annuler,
    cliquer,
    cliquer_en,
    fermer,
    lancer,
    panneau_ouvert,
    passer_a,
    preparer,
    selectionner,
    traiter_les_evenements,
    vider_la_vue_rapport,
    vue_rapport,
)
from tests.qtest.pieces import commande_active, deplacer, du_type, erreurs_python, piece

COMMANDE = "Menuiserie_CheckInterferences"
CREER_COLLAGE = "Créer un collage"
PLANCHE = (400.0, 100.0, 20.0)
AUTRES_COMMANDES = (COMMANDE, "Menuiserie_WoodPart", "Menuiserie_CutList", "Menuiserie_Structure")


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def poser_les_pieces(doc: Any) -> dict[str, Any]:
    """A, B empilées ; C, D qui se traversent ; E à 10 mm de A."""
    pieces = {
        "A": piece(doc, PLANCHE, (0.0, 0.0, 0.0), repere="A"),
        "B": piece(doc, PLANCHE, (0.0, 0.0, 20.0), repere="B"),
        "C": piece(doc, PLANCHE, (1000.0, 0.0, 0.0), repere="C"),
        "D": piece(doc, PLANCHE, (1200.0, 0.0, 10.0), repere="D"),
        "E": piece(doc, PLANCHE, (1000.0, -110.0, 0.0), repere="E"),
    }
    doc.recompute()
    return pieces


def tableau() -> InterferencePanel:
    contenu = panel()
    if contenu is None:
        raise AssertionError("tableau jamais ouvert")
    return contenu


def dock() -> Any:
    return Gui.getMainWindow().findChild(QtGui.QDockWidget, DOCK_NAME)


def resume() -> str:
    return str(tableau().findChild(QtGui.QLabel, SUMMARY_NAME).text())


def calcule(attendu: Any = None) -> bool:
    """Attend la fin du calcul par paquets et de toute revérification annoncée (et, avec
    ``attendu``, que le tableau le satisfasse)."""
    return attendre(lambda: tableau().settled and (attendu is None or attendu(tableau())))


def lignes(nature: Nature) -> list[tuple[int, ReportRow]]:
    return [(i, row) for i, row in enumerate(tableau().rows) if row.nature is nature]


def cliquer_la_ligne(rang: int) -> None:
    table = tableau().table
    centre = table.visualRect(table.model().index(rang, 1)).center()
    cliquer_en(table.viewport(), centre.x(), centre.y())


def selection() -> set[str]:
    return {str(obj.Name) for obj in Gui.Selection.getSelection()}


def collages(doc: Any) -> list[Any]:
    return du_type(doc, "Menuiserie::Glue")


class TableauDeVerification(Etapes):
    """Étapes jouées dans l'ordre sur le même document."""

    doc: ClassVar[Any]
    pieces: ClassVar[dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioVerification")
        cls.addClassCleanup(fermer, cls.doc)
        cls.pieces = poser_les_pieces(cls.doc)
        cls.doc.clearUndos()
        selectionner()
        vider_la_vue_rapport()

    def test_01_la_commande_ouvre_le_tableau_et_verifie_tout_le_document(self) -> None:
        lancer(COMMANDE)
        self.assertTrue(dock().isVisible(), "tableau fermé")
        self.assertTrue(calcule(lambda t: bool(t.rows)), "aucun rapport affiché")
        attendu = api.check_interferences(self.doc)
        self.assertEqual(resume(), summary_text(attendu, translate_text))
        self.assertEqual(len(lignes(Nature.COLLISION)), 1)
        self.assertEqual(len(lignes(Nature.FLOATING)), 1)
        ((_, contact),) = lignes(Nature.UNJOINED_CONTACT)
        self.assertTrue(contact.nested, "le contact n'est pas rangé sous sa pièce non tenue")
        self.assertTrue(lignes(Nature.NOT_HELD))
        self.assertEqual(self.doc.UndoNames, [], "la vérification a écrit dans l'historique")

    def test_02_aucune_commande_n_est_grisee(self) -> None:
        for commande in AUTRES_COMMANDES:
            with self.subTest(commande=commande):
                self.assertTrue(
                    attendre(partial(commande_active, commande)),
                    f"{commande} grisée tant que le tableau est ouvert",
                )

    def test_03_un_clic_sur_une_collision_selectionne_et_dessine_le_volume(self) -> None:
        ((rang, ligne),) = lignes(Nature.COLLISION)
        cliquer_la_ligne(rang)
        self.assertEqual(selection(), {self.pieces["C"].Name, self.pieces["D"].Name})
        self.assertTrue(tableau().highlighted, "volume commun non dessiné")
        self.assertEqual(self.doc.UndoNames, [], "la mise en évidence a écrit dans l'historique")
        self.assertEqual(set(ligne.parts), selection())

    def test_04_changer_de_ligne_remplace_la_mise_en_evidence(self) -> None:
        ((rang, _ligne),) = lignes(Nature.UNJOINED_CONTACT)
        cliquer_la_ligne(rang)
        self.assertEqual(selection(), {self.pieces["A"].Name, self.pieces["B"].Name})
        self.assertTrue(tableau().highlighted, "face de contact non dessinée")
        ((vide, _),) = lignes(Nature.FLOATING)
        cliquer_la_ligne(vide)
        self.assertEqual(selection(), {self.pieces["E"].Name})
        self.assertFalse(tableau().highlighted, "un jeu n'a ni volume commun ni face commune")
        self.assertEqual(self.doc.UndoNames, [])

    def test_05_assembler_propose_les_types_et_ouvre_le_panneau_choisi(self) -> None:
        self.assertTrue(calcule())
        ((rang, _ligne),) = lignes(Nature.UNJOINED_CONTACT)
        bouton = action_button(tableau().table, rang, RowAction.ASSEMBLE)
        self.assertIsNotNone(bouton)
        with ReponseAuMenu("Collage") as menu:
            cliquer(bouton)
        self.assertTrue(menu.vues.get("Collage"), f"« Collage » grisé : {menu.vues}")
        grises = [texte for texte, active in menu.vues.items() if not active]
        self.assertIn("Onglet", grises, "des pièces empilées ne font pas un onglet")
        for texte in grises:
            self.assertNotIn(menu.bulles[texte], ("", texte), f"« {texte} » grisé sans raison")
        self.assertTrue(panneau_ouvert(), "panneau de l'assemblage non ouvert")
        self.assertEqual(selection(), {self.pieces["A"].Name, self.pieces["B"].Name})
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(collages(self.doc), [])

    def test_06_coller_cree_un_collage_et_le_tableau_se_refait(self) -> None:
        self.assertTrue(calcule())
        avant = len(lignes(Nature.NOT_HELD))
        ((rang, _ligne),) = lignes(Nature.UNJOINED_CONTACT)
        cliquer(action_button(tableau().table, rang, RowAction.GLUE))
        self.assertEqual(len(collages(self.doc)), 1)
        self.assertEqual(self.doc.UndoNames[0], CREER_COLLAGE)
        self.assertEqual(len(self.doc.UndoNames), 1, self.doc.UndoNames)
        self.assertTrue(
            calcule(lambda t: len(lignes(Nature.NOT_HELD)) == avant - 1),
            "le tableau ne s'est pas refait après le collage",
        )
        self.assertEqual(lignes(Nature.UNJOINED_CONTACT), [])
        attendu = api.check_interferences(self.doc)
        self.assertEqual(resume(), summary_text(attendu, translate_text))

    def test_07_rapprocher_deplace_la_piece_dans_le_vide(self) -> None:
        self.assertTrue(calcule())
        ((rang, _ligne),) = lignes(Nature.FLOATING)
        bouton = action_button(tableau().table, rang, RowAction.MOVE_CLOSER)
        self.assertIsNotNone(bouton, "« Rapprocher… » absent pour une pièce à 10 mm")
        with ReponseAuxBoites("Déplacer") as boites:
            cliquer(bouton)
        self.assertEqual(len(boites.vues), 1)
        self.assertTrue(
            calcule(lambda t: not lignes(Nature.FLOATING)), "pièce toujours dans le vide"
        )
        self.assertEqual(self.doc.UndoNames[0], "Rapprocher deux pièces")

    def test_08_un_recalcul_du_document_relance_la_verification(self) -> None:
        d = self.pieces["D"]
        placement = App.Placement(App.Vector(1200.0, 300.0, 10.0), d.Placement.Rotation)
        deplacer(self.doc, d, placement)  # D s'écarte de C : plus de collision
        self.assertTrue(
            calcule(lambda t: not lignes(Nature.COLLISION)),
            "la collision est restée affichée après le recalcul",
        )

    def test_09_reverifier_refait_le_calcul(self) -> None:
        bouton = tableau().findChild(QtGui.QPushButton, RECHECK_NAME)
        avant = resume()
        cliquer(bouton)
        self.assertTrue(calcule())
        self.assertEqual(resume(), avant)
        self.assertEqual(resume(), summary_text(api.check_interferences(self.doc), translate_text))

    def test_10_fermer_le_tableau_retire_la_mise_en_evidence(self) -> None:
        contacts = lignes(Nature.UNJOINED_CONTACT)
        self.assertTrue(contacts, "aucun contact à mettre en évidence")
        cliquer_la_ligne(contacts[0][0])
        self.assertTrue(tableau().highlighted)
        dock().close()
        traiter_les_evenements()
        self.assertFalse(dock().isVisible())
        self.assertFalse(tableau().highlighted)
        self.assertFalse(tableau().attached, "observateur laissé en place")
        self.assertEqual(erreurs_python(vue_rapport()), [])


class CaseUniquementLaSelection(Etapes):
    """Case « Uniquement la sélection » : cochée au lancement s'il y a une sélection (règle Q2),
    décochée sinon ; la cocher ou la décocher refait la vérification sur la sélection ou sur tout
    le document."""

    doc: ClassVar[Any]
    pieces: ClassVar[dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioVerificationCase")
        cls.addClassCleanup(fermer, cls.doc)
        cls.pieces = poser_les_pieces(cls.doc)
        selectionner()
        vider_la_vue_rapport()

    @staticmethod
    def case() -> Any:
        return tableau().findChild(QtGui.QCheckBox, SELECTION_NAME)

    def resume_attendu(self, *noms: str) -> str:
        objets = [self.pieces[nom] for nom in noms] or None
        return summary_text(api.check_interferences(self.doc, objets), translate_text)

    def test_01_sans_selection_la_case_est_decochee_et_tout_le_document_est_verifie(self) -> None:
        selectionner()
        lancer(COMMANDE)
        self.assertTrue(calcule(lambda t: bool(t.rows)), "aucun rapport affiché")
        self.assertFalse(self.case().isChecked())
        self.assertTrue(lignes(Nature.UNJOINED_CONTACT))
        self.assertTrue(lignes(Nature.COLLISION))
        self.assertEqual(resume(), self.resume_attendu())

    def test_02_avec_une_selection_la_case_est_cochee_et_la_portee_est_la_selection(self) -> None:
        selectionner(self.pieces["C"], self.pieces["D"])
        lancer(COMMANDE)
        self.assertTrue(calcule(lambda t: t.only_selection and bool(t.rows)))
        self.assertTrue(self.case().isChecked())
        self.assertTrue(lignes(Nature.COLLISION))
        self.assertEqual(lignes(Nature.UNJOINED_CONTACT), [], "A et B ne sont pas dans la portée")
        self.assertEqual(resume(), self.resume_attendu("C", "D"))

    def test_03_decocher_verifie_tout_le_document(self) -> None:
        cliquer(self.case())
        self.assertTrue(calcule(lambda t: bool(lignes(Nature.UNJOINED_CONTACT))))
        self.assertFalse(self.case().isChecked())
        self.assertEqual(resume(), self.resume_attendu())

    def test_04_cocher_reprend_la_selection(self) -> None:
        selectionner(self.pieces["C"], self.pieces["D"])
        cliquer(self.case())
        self.assertTrue(calcule(lambda t: not lignes(Nature.UNJOINED_CONTACT)))
        self.assertTrue(self.case().isChecked())
        self.assertEqual(resume(), self.resume_attendu("C", "D"))

    def test_05_fermer_le_tableau(self) -> None:
        dock().close()
        traiter_les_evenements()
        self.assertFalse(dock().isVisible())
        self.assertEqual(erreurs_python(vue_rapport()), [])


class ReconstructionPendantUneAction(Etapes):
    """« Assembler… » ouvre un menu (boucle d'événements imbriquée) : une vérification qui
    finit pendant ce temps ne reconstruit pas le tableau, donc ne détruit pas le bouton cliqué ;
    le tableau est rafraîchi à la fin de l'action."""

    doc: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioVerificationMenu")
        cls.addClassCleanup(fermer, cls.doc)
        piece(cls.doc, PLANCHE, (0.0, 0.0, 0.0), repere="A")
        piece(cls.doc, PLANCHE, (0.0, 0.0, 20.0), repere="B")
        cls.doc.recompute()
        selectionner()
        vider_la_vue_rapport()

    def test_01_le_tableau_est_calcule(self) -> None:
        lancer(COMMANDE)
        self.assertTrue(calcule(lambda t: bool(t.rows)), "aucun rapport affiché")

    def test_02_le_menu_survit_a_une_reverification_qui_finit_pendant_qu_il_est_ouvert(
        self,
    ) -> None:
        ((rang, _ligne),) = lignes(Nature.UNJOINED_CONTACT)
        bouton = action_button(tableau().table, rang, RowAction.ASSEMBLE)
        self.assertIsNotNone(bouton)
        pendant_le_menu: list[tuple[bool, bool]] = []

        def constater() -> None:
            courant = action_button(tableau().table, rang, RowAction.ASSEMBLE)
            pendant_le_menu.append((not tableau().running, courant == bouton))

        QtCore.QTimer.singleShot(20, tableau().recheck)  # finit bien avant la réponse au menu
        QtCore.QTimer.singleShot(250, constater)
        with ReponseAuMenu("Collage"):
            cliquer(bouton)
        self.assertEqual(
            pendant_le_menu,
            [(True, True)],
            "le tableau a été reconstruit (bouton remplacé) pendant que le menu était ouvert",
        )
        self.assertTrue(panneau_ouvert(), "panneau de l'assemblage non ouvert")
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertTrue(calcule(lambda t: bool(t.rows)), "tableau non rafraîchi après l'action")
        self.assertIsNotNone(action_button(tableau().table, rang, RowAction.ASSEMBLE))
        self.assertEqual(erreurs_python(vue_rapport()), [])
        dock().close()
        traiter_les_evenements()


class DeuxDocuments(Etapes):
    """V9 : chaque document garde son rapport, affiché selon le document actif ; fermer un
    document efface le sien et sa mise en évidence (V7)."""

    docs: ClassVar[list[Any]]

    @classmethod
    def setUpClass(cls) -> None:
        premier = preparer("ScenarioVerificationUn")
        cls.addClassCleanup(_fermer_si_ouvert, premier.Name)
        second = preparer("ScenarioVerificationDeux")
        cls.addClassCleanup(_fermer_si_ouvert, second.Name)
        cls.docs = [premier, second]
        poser_les_pieces(premier)  # contact, collision et pièce dans le vide
        piece(second, PLANCHE, repere="Seule")
        second.recompute()
        selectionner()

    def test_01_chaque_document_garde_son_rapport(self) -> None:
        premier, second = self.docs
        passer_a(premier)
        lancer(COMMANDE)
        self.assertTrue(calcule(lambda t: t.reported(premier.Name)))
        rapport_un = resume()
        passer_a(second)
        self.assertTrue(attendre(lambda: not tableau().rows), "le rapport de l'autre est resté")
        self.assertFalse(tableau().reported(second.Name))
        lancer(COMMANDE)
        self.assertTrue(calcule(lambda t: t.reported(second.Name)))
        self.assertEqual(resume(), summary_text(api.check_interferences(second), translate_text))
        passer_a(premier)
        self.assertTrue(attendre(lambda: resume() == rapport_un), resume())
        self.assertTrue(tableau().rows)

    def test_02_fermer_un_document_efface_son_rapport_et_sa_mise_en_evidence(self) -> None:
        premier, second = self.docs
        passer_a(premier)
        self.assertTrue(calcule())
        ((rang, _),) = lignes(Nature.COLLISION)
        cliquer_la_ligne(rang)
        self.assertTrue(tableau().highlighted)
        nom = premier.Name
        fermer(premier)
        self.assertFalse(tableau().highlighted, "mise en évidence restée après la fermeture")
        self.assertFalse(tableau().reported(nom))
        self.assertTrue(tableau().reported(second.Name), "le rapport de l'autre document a disparu")
        self.assertEqual(erreurs_python(vue_rapport()), [])
        dock().close()


def _fermer_si_ouvert(nom: str) -> None:
    if nom in App.listDocuments():
        fermer(App.getDocument(nom))
