# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest S24 : réparer les assemblages après la modification d'un corps (ADR 0074).

Une tablette dessinée par un corps PartDesign (pièce en bois) entre deux joues, chacune assemblée
par un tenon-mortaise. On passe dans l'atelier Part, on allonge le corps, on revient : l'atelier
propose le panneau « Réparer les assemblages » (chemin principal : l'édition du dessin se fait
ailleurs). « OK » écrit en une entrée d'annulation ; Ctrl+Z puis Ctrl+Y ne proposent rien ; la
commande est grisée quand il n'y a rien à réparer, active quand un dessin a changé ; « Annuler » ne
repropose pas le même dessin. Une seconde partie joue la règle à choisir (joue épaissie) : « OK »
inactif tant qu'aucun des deux boutons radio n'est cliqué.

Non simulés : le dessin du corps dans PartDesign (modifié par le script) et le choix de l'atelier
dans la liste de FreeCAD (``Gui.activateWorkbench``).
"""

from __future__ import annotations

import unittest
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import api
from tests.gui.aides_reparation import (
    actions,
    caisson_epaissi,
    conflits,
    radios,
    texte,
    x_de,
)
from tests.qtest.aides import (
    ATELIER,
    Etapes,
    activer_faulthandler,
    attendre,
    bouton_annuler,
    bouton_ok,
    cliquer,
    enfant,
    fermer,
    formulaire,
    lancer,
    panneau_ouvert,
    preparer,
    traiter_les_evenements,
    vider_la_vue_rapport,
    vue_rapport,
)
from tests.qtest.angle_a_queues import controler_le_document
from tests.qtest.pieces import AXE_Y, erreurs_python, piece

PART = "PartWorkbench"
COMMANDE = "Menuiserie_RepairJoints"
PANNEAU = "RepairJointsTaskPanel"
ENTREE = "Réparer les assemblages"
EPAISSEUR = 20.0
PORTEE = 320.0
HAUTEUR = 200.0
ALLONGEE = PORTEE + 10.0
DELAI_SANS_PROPOSITION_MS = 1500


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


def action() -> Any:
    return Gui.Command.get(COMMANDE).getAction()[0]


def grisee() -> bool:
    """Vrai quand la commande se grise (FreeCAD rafraîchit ses boutons périodiquement)."""
    return attendre(lambda: not action().isEnabled(), 5000)


def propose(delai_ms: int = 5000) -> bool:
    """Vrai si le panneau « Réparer les assemblages » s'ouvre dans le délai."""
    return attendre(lambda: panneau_ouvert(), delai_ms)


def joue(doc: Any, repere: str, x: float) -> Any:
    """Joue debout (épaisseur selon +X) dont le bas touche le sol, à l'abscisse ``x``."""
    return piece(doc, (HAUTEUR, 120.0, EPAISSEUR), (x, 0.0, HAUTEUR), AXE_Y, 90.0, repere)


def tablette_en_corps(doc: Any) -> tuple[Any, Any]:
    """Corps PartDesign (une planche) entre les joues ; renvoie le corps et sa planche."""
    corps = doc.addObject("PartDesign::Body", "Corps")
    planche = corps.newObject("PartDesign::AdditiveBox", "Planche")
    planche.Length, planche.Width, planche.Height = PORTEE, 120.0, EPAISSEUR
    corps.Placement = App.Placement(App.Vector(EPAISSEUR, 0.0, 100.0), App.Rotation())
    doc.recompute()
    return corps, planche


class ReparerApresLeCorps(Etapes):
    """Étapes jouées dans l'ordre sur le même document."""

    doc: ClassVar[Any]
    gauche: ClassVar[Any]
    droite: ClassVar[Any]
    tablette: ClassVar[Any]
    planche: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioReparerCorps")
        cls.addClassCleanup(fermer, cls.doc)
        cls.gauche = joue(cls.doc, "G", 0.0)
        cls.droite = joue(cls.doc, "D", EPAISSEUR + PORTEE)
        corps, cls.planche = tablette_en_corps(cls.doc)
        cls.tablette = api.make_shaped_part(corps, mark="T")
        cls.doc.recompute()
        api.make_mortise_tenon(cls.gauche, cls.tablette)
        api.make_mortise_tenon(cls.droite, cls.tablette)
        cls.doc.recompute()
        cls.doc.clearUndos()
        vider_la_vue_rapport()

    def x(self, obj: Any) -> float:
        return round(float(obj.Placement.Base.x), 3)

    def test_1_commande_grisee_sans_rien_a_reparer(self) -> None:
        self.assertFalse(attendre(action().isEnabled, 800), "active sans dessin modifié")
        infobulle = str(Gui.Command.get(COMMANDE).getInfo()["toolTip"])
        self.assertIn("Prérequis : une pièce en bois dont le dessin a changé", infobulle)
        self.assertFalse(panneau_ouvert())

    def test_2_retour_dans_l_atelier_apres_la_modification_du_corps(self) -> None:
        Gui.activateWorkbench(PART)
        traiter_les_evenements()
        self.planche.Length = ALLONGEE
        self.doc.recompute()
        self.assertFalse(propose(DELAI_SANS_PROPOSITION_MS), "proposé hors de l'atelier")
        Gui.activateWorkbench(ATELIER)
        self.assertTrue(propose(), "aucune proposition au retour dans l'atelier")
        form = formulaire(PANNEAU)
        self.assertIn("« T » : longueur +", texte(form, "modifiedText_0"))
        self.assertEqual(len(actions(form)), 1 + 0, actions(form))
        self.assertIn("« D »", actions(form)[0])
        self.assertEqual(
            radios(form), {"keepOutside": (False, False), "keepInside": (False, False)}
        )
        self.assertEqual(conflits(form), [])
        self.assertTrue(bouton_ok().isEnabled())
        self.assertEqual(self.x(self.droite), EPAISSEUR + ALLONGEE, "aperçu en direct")

    def test_3_ok_ecrit_en_une_entree_d_annulation(self) -> None:
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(self.doc.UndoNames, [ENTREE])
        self.assertEqual(self.x(self.droite), EPAISSEUR + ALLONGEE)
        self.assertEqual(self.x(self.gauche), 0.0)
        self.assertTrue(grisee(), "plus rien à réparer")
        controler_le_document(self, self.doc)

    def test_4_annuler_puis_retablir_ne_proposent_rien(self) -> None:
        lancer("Std_Undo")
        self.doc.recompute()
        self.assertEqual(self.x(self.droite), EPAISSEUR + PORTEE, "la réparation est annulée")
        self.assertFalse(propose(DELAI_SANS_PROPOSITION_MS), "proposé après Annuler")
        lancer("Std_Redo")
        self.doc.recompute()
        self.assertEqual(self.x(self.droite), EPAISSEUR + ALLONGEE)
        self.assertFalse(propose(DELAI_SANS_PROPOSITION_MS), "proposé après Rétablir")
        lancer("Std_Undo")  # retour au dessin modifié, non réparé
        self.doc.recompute()
        self.assertFalse(propose(DELAI_SANS_PROPOSITION_MS))

    def test_5_la_commande_repropose_et_annuler_n_ecrit_rien(self) -> None:
        self.assertTrue(attendre(action().isEnabled), "commande grisée avec un dessin modifié")
        lancer(COMMANDE)
        self.assertTrue(panneau_ouvert())
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(self.x(self.droite), EPAISSEUR + PORTEE, "rien d'écrit")
        self.assertEqual(self.doc.UndoNames, [])
        self.assertFalse(propose(DELAI_SANS_PROPOSITION_MS), "même dessin reproposé")
        lancer(COMMANDE)  # la commande, elle, reste disponible
        cliquer(bouton_ok())
        self.assertEqual(self.doc.UndoNames, [ENTREE])
        self.assertEqual(self.x(self.droite), EPAISSEUR + ALLONGEE)
        self.assertTrue(grisee(), "plus rien à réparer")
        controler_le_document(self, self.doc)
        self.assertEqual(erreurs_python(vue_rapport()), [])


class RegleAChoisir(Etapes):
    """Joue gauche épaissie : dessus, tablette et fond sont tenus des deux côtés."""

    doc: ClassVar[Any]
    caisson: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioReparerRegle")
        cls.addClassCleanup(fermer, cls.doc)
        cls.caisson = caisson_epaissi(cls.doc)
        vider_la_vue_rapport()

    def test_1_ok_inactif_tant_qu_aucune_regle_n_est_choisie(self) -> None:
        self.assertTrue(propose(), "aucune proposition")
        form = formulaire(PANNEAU)
        self.assertEqual(radios(form), {"keepOutside": (True, False), "keepInside": (True, False)})
        self.assertFalse(bouton_ok().isEnabled())
        self.assertEqual(actions(form), [])

    def test_2_une_regle_active_ok_et_montre_les_actions(self) -> None:
        form = formulaire(PANNEAU)
        cliquer(enfant(form, "keepInside"))
        self.assertTrue(bouton_ok().isEnabled())
        self.assertEqual(radios(form)["keepInside"], (True, True))
        self.assertEqual(len(actions(form)), 4, actions(form))
        self.assertEqual(x_de(self.caisson, "D"), EPAISSEUR + PORTEE + 8.0)
        cliquer(enfant(form, "keepOutside"))  # l'aperçu est refait de zéro
        self.assertEqual(radios(form)["keepInside"], (True, False))
        self.assertEqual(x_de(self.caisson, "D"), EPAISSEUR + PORTEE)

    def test_3_ok_ecrit_la_regle_choisie(self) -> None:
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(self.doc.UndoNames, [ENTREE])
        self.assertEqual(x_de(self.caisson, "D"), EPAISSEUR + PORTEE)
        self.assertEqual(round(self.caisson.parts["S"].Length.Value, 3), PORTEE - 8.0)
        controler_le_document(self, self.doc)
        self.assertEqual(erreurs_python(vue_rapport()), [])
