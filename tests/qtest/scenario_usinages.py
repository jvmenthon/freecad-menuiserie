# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest « usinages » : « Percer » et « Découper » (ADR 0083, lot U-d, maquette A de jv).

Une planche de 600 x 400 x 18 mm. « Percer » : trou Ø 8 par défaut, diamètre retapé, profondeur,
OK (une entrée d'annulation, la planche perd de la matière), Ctrl+Z. « Découper » : lumière par
défaut, forme triangle choisie sur sa vignette, cotes retapées, position refusée (hors de la
planche : message et OK grisé), Annuler (rien ne reste). Double-clic sur l'usinage : le panneau
revient prérempli, une cote changée est écrite à « OK ». Série et système 32. Le même panneau
sert deux familles : perçage lamé, rainure arrêtée. Références (lot U-b2) : ⌖ puis un clic sur une
autre pièce (la sélection simule le clic) légende « = Montant : milieu », ✕ détache ; la pièce
usinée elle-même est refusée ; une pièce supprimée laisse une référence perdue qui garde sa valeur.
"""

from __future__ import annotations

import unittest
from functools import partial
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from freecad.menuiserie.core.machining import DimKey
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels import active
from tests.gui.verifications_double_clic import vue_3d_active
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
    traiter_les_evenements,
)
from tests.qtest.angle_a_queues import controler_le_document
from tests.qtest.pieces import du_type, piece, retablir_tout, volume
from tests.qtest.qttest import QTest

PERCER = "Menuiserie_Drill"
DECOUPER = "Menuiserie_Cutout"
PANNEAU = "MachiningTaskPanel"
TYPE_USINAGE = "Menuiserie::PartMachining"
TYPE_PIECE_USINEE = "Menuiserie::MachinedPart"
LUMIERE, ENCOCHE, BORD, RAINURE, COIN = range(5)  # rangs de la liste « Type » de Découper
TROU, LAME, FRAISE = range(3)  # rangs de la liste « Type » de Percer
COTES = (600.0, 400.0, 18.0)


class Dessus:
    """Vue de dessus simulée du parement : 1 pixel par mm, origine au coin (0, 0)."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float] | None:
        return pixel

    def mm(self, pixels: float) -> float:
        return pixels


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


class Usinages(Etapes):
    """Étapes jouées dans l'ordre sur la même planche."""

    doc: ClassVar[Any]
    planche: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = preparer("ScenarioUsinages")
        cls.addClassCleanup(fermer, cls.doc)
        cls.planche = piece(cls.doc, COTES, repere="P")
        cls.doc.recompute()

    def usinages(self) -> list[Any]:
        return du_type(self.doc, TYPE_USINAGE)

    def matiere(self) -> float:
        usinee = [p for p in du_type(self.doc, TYPE_PIECE_USINEE) if p.Base == self.planche]
        return volume(usinee[0]) if usinee else volume(self.planche)

    @staticmethod
    def grisee(action: Any) -> bool:
        return not action.isEnabled()

    def ouvrir(self, commande: str) -> Any:
        selectionner(self.planche)
        lancer(commande)
        return formulaire(PANNEAU)

    def champ(self, form: Any, propriete: str) -> Any:
        return enfant(form, f"field_{propriete}")

    @staticmethod
    def regard_pose(attendu: float) -> float:
        """Composante z du regard une fois la caméra posée : l'animation de la vue (réglage de
        FreeCAD, actif chez jv) la fait tourner quelques instants."""
        vue = Gui.ActiveDocument.ActiveView
        attendre(lambda: abs(vue.getViewDirection().z - attendu) < 1e-7)
        return float(vue.getViewDirection().z)

    def test_01_les_commandes_demandent_une_piece(self) -> None:
        selectionner()
        for commande in (PERCER, DECOUPER):
            action = Gui.Command.get(commande).getAction()[0]
            attendre(partial(self.grisee, action))
            self.assertFalse(action.isEnabled(), commande)

    def test_02_percer_un_trou(self) -> None:
        pleine = self.matiere()
        form = self.ouvrir(PERCER)
        self.assertEqual(len(self.usinages()), 1, "aperçu : l'usinage existe dès l'ouverture")
        self.assertLess(self.matiere(), pleine, "aperçu : trou visible")
        regard = self.regard_pose(-1.0)
        self.assertAlmostEqual(regard, -1.0, places=6, msg="caméra face au parement (Z+)")
        face = enfant(form, "face")
        face.setCurrentIndex(face.findData("Z-"))
        attendre(lambda: self.usinages()[0].Face == "Z-")
        regard = self.regard_pose(1.0)
        self.assertAlmostEqual(regard, 1.0, places=6, msg="caméra face au contre-parement")
        face.setCurrentIndex(face.findData("Z+"))
        attendre(lambda: self.usinages()[0].Face == "Z+")
        self.assertTrue(enfant(form, "through").isChecked())
        taper(self.champ(form, "Diameter"), "10 mm")
        self.assertAlmostEqual(self.usinages()[0].Diameter.Value, 10.0)
        cliquer(enfant(form, "deep"))
        taper(enfant(form, "depth"), "12 mm")
        self.assertAlmostEqual(self.usinages()[0].Depth.Value, 12.0)
        self.assertTrue(enfant(form, "messageLabel").isHidden())
        cliquer(bouton_ok())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(len(self.usinages()), 1)
        self.assertLess(self.matiere(), pleine)
        controler_le_document(self, self.doc)

    def test_03_une_seule_entree_d_annulation(self) -> None:
        lancer("Std_Undo")
        self.assertEqual(self.usinages(), [], "un seul Ctrl+Z défait le perçage")
        self.assertAlmostEqual(self.matiere(), volume(self.planche))
        retablir_tout(self.doc)
        self.assertEqual(len(self.usinages()), 1)

    def test_04_annuler_ne_laisse_rien(self) -> None:
        avant, matiere = len(self.doc.Objects), self.matiere()
        form = self.ouvrir(DECOUPER)
        cliquer(enfant(form, "shape_triangle"))
        taper(self.champ(form, "ShapeLength"), "160 mm")
        self.assertEqual(self.usinages()[-1].ShapeKind, "triangle")
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        self.assertEqual(len(self.doc.Objects), avant)
        self.assertAlmostEqual(self.matiere(), matiere)
        controler_le_document(self, self.doc)

    def test_05_decouper_un_triangle(self) -> None:
        matiere = self.matiere()
        form = self.ouvrir(DECOUPER)
        cliquer(enfant(form, "shape_triangle"))
        taper(self.champ(form, "ShapeLength"), "160 mm")
        taper(self.champ(form, "ShapeWidth"), "80 mm")
        choisir(enfant(form, "reference_U"), 0)  # du début
        taper(enfant(form, "offset_U"), "40 mm")
        cliquer(bouton_ok())
        decoupe = self.usinages()[-1]
        self.assertEqual((decoupe.ShapeKind, decoupe.UReference), ("triangle", "start"))
        self.assertAlmostEqual(decoupe.UOffset.Value, 40.0)
        self.assertLess(self.matiere(), matiere)
        controler_le_document(self, self.doc)

    def test_06_position_hors_de_la_piece_refusee(self) -> None:
        """Une position tapée est celle de l'étiquette (jv, 2026-12-20, 21 h 13) : refusée, la
        dernière forme valide est gardée, le message dit pourquoi et le champ est rétabli."""
        matiere = self.matiere()
        form = self.ouvrir(PERCER)
        choisir(enfant(form, "reference_U"), 0)
        champ = enfant(form, "offset_U")
        avant = float(champ.property("rawValue"))
        taper(champ, "5000 mm")
        message = enfant(form, "messageLabel")
        self.assertTrue(attendre(lambda: not message.isHidden()), "refus non affiché")
        self.assertTrue(message.text())
        self.assertTrue(panneau_ouvert())
        self.assertAlmostEqual(float(champ.property("rawValue")), avant, delta=0.06)
        taper(champ, "50 mm")
        self.assertTrue(message.isHidden(), message.text())
        cliquer(bouton_annuler())
        self.assertAlmostEqual(self.matiere(), matiere)

    def test_07_double_clic_rouvre_le_panneau(self) -> None:
        usinage = self.usinages()[-1]  # le triangle
        selectionner()
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        self.assertAlmostEqual(float(self.champ(form, "ShapeLength").property("rawValue")), 160.0)
        taper(self.champ(form, "ShapeLength"), "120 mm")
        cliquer(bouton_ok())
        self.assertAlmostEqual(usinage.ShapeLength.Value, 120.0)
        self.assertFalse(panneau_ouvert())
        controler_le_document(self, self.doc)

    def test_08_double_clic_puis_annuler(self) -> None:
        usinage = self.usinages()[-1]
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        taper(self.champ(form, "ShapeLength"), "200 mm")
        cliquer(bouton_annuler())
        self.assertAlmostEqual(usinage.ShapeLength.Value, 120.0)

    def test_09_serie_en_ligne_et_systeme_32(self) -> None:
        form = self.ouvrir(PERCER)
        cliquer(enfant(form, "system32"))
        usinage = self.usinages()[-1]
        self.assertEqual(usinage.SeriesKind, "line")
        self.assertAlmostEqual(usinage.StepU.Value, 32.0)
        self.assertAlmostEqual(usinage.Diameter.Value, 5.0)
        cliquer(enfant(form, "system32"))  # second clic : les valeurs d'avant reviennent
        self.assertEqual(usinage.SeriesKind, "single")
        cliquer(enfant(form, "system32"))
        self.assertEqual(usinage.SeriesKind, "line")
        taper(self.champ(form, "CountU"), "8")
        self.assertEqual(usinage.CountU, 8)
        cliquer(bouton_ok())
        controler_le_document(self, self.doc)

    def test_10_lame_et_rainure(self) -> None:
        form = self.ouvrir(PERCER)
        choisir(enfant(form, "family"), LAME)
        taper(self.champ(form, "CounterboreDiameter"), "16 mm")
        self.assertEqual(self.usinages()[-1].Family, "counterbore")
        cliquer(bouton_annuler())
        form = self.ouvrir(DECOUPER)
        choisir(enfant(form, "family"), RAINURE)
        self.assertEqual(self.usinages()[-1].Family, "groove")
        self.assertAlmostEqual(self.usinages()[-1].Depth.Value, 8.0)
        cliquer(bouton_ok())
        controler_le_document(self, self.doc)

    def test_11_plusieurs_pieces_une_seule_transaction(self) -> None:
        autre = piece(self.doc, COTES, (0.0, 600.0, 0.0), repere="Q")
        self.doc.recompute()
        avant = len(self.usinages())
        selectionner(self.planche, autre)
        lancer(PERCER)
        self.assertEqual(len(self.usinages()), avant + 2, "un usinage par pièce")
        cliquer(bouton_ok())
        lancer("Std_Undo")
        self.assertEqual(len(self.usinages()), avant, "un seul Ctrl+Z défait les deux")
        retablir_tout(self.doc)

    def test_12_position_referencee_a_une_autre_piece(self) -> None:
        montant = piece(self.doc, (45.0, 45.0, 700.0), (100.0, 500.0, 0.0), repere="Montant")
        self.doc.recompute()
        form = self.ouvrir(PERCER)
        usinage = self.usinages()[-1]
        cliquer(enfant(form, "ref_U"))
        self.assertTrue(enfant(form, "ref_U").isChecked(), "⌖ enfoncé : la vue 3D attend un clic")
        selectionner(montant)  # le clic sur la pièce, dans la vue 3D
        self.assertTrue(attendre(lambda: usinage.PositionLinkU is not None), "référence non posée")
        self.assertEqual(usinage.PositionLinkU[0], montant)
        legende = enfant(form, "refcaption_U")
        self.assertTrue(attendre(lambda: not legende.isHidden()), "légende absente")
        self.assertIn("Montant", legende.text())
        self.assertIn("milieu", legende.text())
        self.assertTrue(enfant(form, "ref_U").isHidden(), "✕ remplace ⌖")
        taper(enfant(form, "offset_U"), "5 mm")
        self.assertIn("5 mm", legende.text())
        self.assertAlmostEqual(usinage.UOffset.Value, 5.0)
        cliquer(enfant(form, "unref_U"))  # ✕ : détachée
        self.assertTrue(legende.isHidden())
        self.assertIsNone(usinage.PositionLinkU)
        cliquer(bouton_annuler())
        self.assertFalse(panneau_ouvert())
        controler_le_document(self, self.doc)

    def test_13_refus_et_reference_perdue(self) -> None:
        montant = du_type(self.doc, "Menuiserie::WoodPart")[-1]
        form = self.ouvrir(PERCER)
        usinage = self.usinages()[-1]
        cliquer(enfant(form, "ref_U"))
        selectionner(self.planche)  # la pièce usinée elle-même : refusée
        message = enfant(form, "messageLabel")
        self.assertTrue(attendre(lambda: not message.isHidden()), "refus non affiché")
        self.assertIsNone(usinage.PositionLinkU)
        cliquer(enfant(form, "ref_U"))
        selectionner(montant)
        self.assertTrue(attendre(lambda: usinage.PositionLinkU is not None))
        cliquer(bouton_ok())
        nom = usinage.Name
        self.doc.removeObject(montant.Name)  # l'autre pièce disparaît : la référence est perdue
        self.doc.recompute()
        usinage = self.doc.getObject(nom)
        self.assertIsNone(usinage.PositionLinkU)
        self.assertLess(self.matiere(), volume(self.planche), "dernière valeur gardée")
        Gui.ActiveDocument.setEdit(usinage, 0)
        form = formulaire(PANNEAU)
        legende = enfant(form, "refcaption_U")
        self.assertFalse(legende.isHidden())
        self.assertIn("perdue", legende.text())
        cliquer(enfant(form, "unref_U"))  # ✕ : la cote reprend sa valeur saisie
        cliquer(bouton_annuler())
        # panneau ouvert par setEdit : FreeCAD le referme et abandonne sa transaction un peu
        # plus tard sous Windows (étape échouée sur le PC de jv le 2026-12-17)
        self.assertTrue(attendre(lambda: not panneau_ouvert()), "panneau resté ouvert")
        attendre(lambda: not self.doc.HasPendingTransaction)
        controler_le_document(self, self.doc)

    def test_14_forme_modifiee_dans_la_vue(self) -> None:
        """Maquette D (jv, 2026-12-10) : poignée du centre aimantée au milieu de la pièce,
        poignée d'un côté, cote tapée, rotation par la poignée de la tige (maquette E), case
        « Coter depuis le centre »."""
        form = self.ouvrir(DECOUPER)
        case = enfant(form, "fromCenter")
        self.assertTrue(case.isChecked(), "cotes depuis le centre par défaut")
        panneau: Any = active.current(task_control.panel_key(self.doc))
        outil = panneau._shape  # pylint: disable=protected-access
        self.assertTrue(outil.handles.shown(), "poignées de la forme posées dans la vue")
        capturer("panneau-decouper-forme")
        editeur, vue, usinage = outil.editor, Dessus(), self.usinages()[-1]
        self.assertTrue(editeur.press(vue, (300.0, 200.0)))  # poignée du centre
        self.assertTrue(editeur.move(vue, (250.4, 180.6)))  # au millimètre
        self.assertEqual(editeur.box().centre, (250.0, 181.0))
        self.assertAlmostEqual(usinage.UOffset.Value, editeur.values["UOffset"])
        self.assertTrue(editeur.move(vue, (305.0, 194.0)))  # aimanté au milieu de la pièce
        self.assertTrue(editeur.release())
        self.assertEqual(editeur.box().centre, (300.0, 200.0))
        [droite] = [at for key, at in editeur.layout(vue).sides if key is DimKey.RIGHT]
        self.assertTrue(editeur.press(vue, droite))  # côté droit : la largeur change
        self.assertTrue(editeur.move(vue, (droite[0] + 20.0, droite[1])))
        self.assertTrue(editeur.release())
        self.assertAlmostEqual(usinage.ShapeLength.Value, 120.0)
        editeur.type_value(DimKey.SIZE_V, 60.0)
        self.assertAlmostEqual(usinage.ShapeWidth.Value, 60.0)
        _pied, bout = editeur.layout(vue).stem  # maquette E : poignée de rotation
        self.assertTrue(editeur.press(vue, bout))
        centre = editeur.box().centre
        self.assertTrue(editeur.move(vue, (centre[0] - 80.0, centre[1] + 20.0)))  # ≈ 76° → 75°
        self.assertTrue(editeur.release())
        self.assertAlmostEqual(usinage.ShapeRotation.Value, 75.0)
        capturer("forme-tournee-dans-la-vue")
        cliquer(case)
        self.assertFalse(editeur.from_center)
        self.assertTrue(enfant(form, "messageLabel").isHidden())
        cliquer(bouton_annuler())
        self.assertFalse(outil.handles.shown(), "poignées retirées à la fermeture")
        controler_le_document(self, self.doc)

    def test_15_double_clic_sur_une_cote(self) -> None:
        """jv (2026-12-10) : un second clic rapide sur une étiquette arrive en double-clic ; il
        ouvre la saisie de la cote comme un clic, au lieu de la refermer."""
        self.ouvrir(DECOUPER)
        self.addCleanup(self.annuler_si_ouvert)
        self.assertFalse(self.saisie_ouverte(), "aucune saisie restée d'une étape précédente")
        panneau: Any = active.current(task_control.panel_key(self.doc))
        outil = panneau._shape  # pylint: disable=protected-access
        port = outil.handles._port  # pylint: disable=protected-access
        zone = vue_3d_active(self.doc)
        hauteur = round(zone.height() * zone.devicePixelRatioF())
        for cle, cote in outil.editor.layout(port).dims[:2]:
            x, y = port.to_screen(cote.label)  # pixels de FreeCAD, origine en bas à gauche
            ratio = zone.devicePixelRatioF()
            point = QtCore.QPoint(round(x / ratio), round((hauteur - 1 - y) / ratio))
            QTest.mouseDClick(
                zone, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier, point
            )
            self.assertTrue(attendre(self.saisie_ouverte), cle)

    def test_16_positions_lues_dans_le_rendu(self) -> None:
        """jv (2026-12-16) : sous Windows, ``getPointOnScreen`` s'écarte du dessin ; les poignées
        projettent avec la matrice relue pendant le rendu de la vue, ici égale à FreeCAD."""
        self.ouvrir(DECOUPER)
        self.addCleanup(self.annuler_si_ouvert)
        panneau: Any = active.current(task_control.panel_key(self.doc))
        port = panneau._shape.handles._port  # pylint: disable=protected-access
        vue = port.view
        vue.redraw()
        traiter_les_evenements()
        vue_port = port._port  # pylint: disable=protected-access
        self.assertIsNotNone(vue_port._drawn(), "rendu sondé")  # pylint: disable=protected-access
        for point in ((0.0, 0.0), (300.0, 200.0), (600.0, 400.0)):
            dessine = port.to_screen(point)
            centre = port.to_global(point)
            attendu = vue.getPointOnScreen(App.Vector(centre.x, centre.y, centre.z))
            self.assertAlmostEqual(dessine[0], attendu[0], delta=1.0)
            self.assertAlmostEqual(dessine[1], attendu[1], delta=1.0)
            retour = port.to_plane(dessine)
            self.assertIsNotNone(retour)
            self.assertAlmostEqual(retour[0], point[0], delta=0.5)
            self.assertAlmostEqual(retour[1], point[1], delta=0.5)

    def test_17_cadenas_d_une_cote_fixee(self) -> None:
        """jv (2026-12-18, maquette C) : une cote libre a un cadenas ouvert, une cote tapée un
        cadenas fermé et la souris ne la change plus ; un clic sur le cadenas fermé la libère, un
        clic sur le cadenas ouvert la fixe à sa valeur."""
        form = self.ouvrir(DECOUPER)
        self.addCleanup(self.annuler_si_ouvert)
        usinage = self.usinages()[-1]
        cadenas = enfant(form, "lock_UOffset")
        self.assertIn("libre", cadenas.toolTip(), "cote posée par défaut : cadenas ouvert")
        taper(enfant(form, "offset_U"), "40 mm")
        fermé = attendre(lambda: "fixée" in cadenas.toolTip())
        self.assertTrue(fermé, "cadenas ouvert après saisie")
        self.assertEqual(list(usinage.FixedDimensions), ["UOffset"])
        panneau: Any = active.current(task_control.panel_key(self.doc))
        editeur, vue = panneau._shape.editor, Dessus()  # pylint: disable=protected-access
        centre, avant = editeur.layout(vue).centre, usinage.VOffset.Value
        self.assertTrue(editeur.press(vue, centre))
        editeur.move(vue, (centre[0] + 60.0, centre[1] + 60.0))
        editeur.release()
        self.assertAlmostEqual(usinage.UOffset.Value, 40.0)  # fixée : la souris n'y touche pas
        self.assertNotAlmostEqual(usinage.VOffset.Value, avant)  # libre : elle suit
        cliquer(cadenas)
        self.assertEqual(list(usinage.FixedDimensions), [])
        self.assertTrue(attendre(lambda: "libre" in cadenas.toolTip()), "cadenas resté fermé")
        cliquer(cadenas)  # cadenas ouvert : fixe la valeur actuelle
        self.assertEqual(list(usinage.FixedDimensions), ["UOffset"])
        cliquer(enfant(form, "fromCenter"))  # depuis le bord : début et fin se fixent ensemble
        self.assertEqual(list(usinage.FixedDimensions), ["UOffset"])
        self.assertTrue(editeur.type_value(DimKey.RIGHT, 50.0))  # la longueur est calculée
        calculee = enfant(form, "lock_ShapeLength")
        self.assertTrue(attendre(lambda: not calculee.isEnabled()), "cadenas gris actif")
        self.assertFalse(calculee.isHidden())
        self.assertIn("Cote calculée", calculee.toolTip())
        fixees = list(usinage.FixedDimensions)
        calculee.click()  # inactif : le clic ne fait rien
        self.assertEqual(list(usinage.FixedDimensions), fixees, "le cadenas gris ne change rien")
        cliquer(cadenas)  # une autre cote libérée : la longueur redevient libre
        self.assertTrue(attendre(calculee.isEnabled), "longueur restée calculée")
        cliquer(bouton_annuler())
        controler_le_document(self, self.doc)

    def test_18_panneau_et_etiquettes_coherents(self) -> None:
        """jv (2026-12-20, 21 h 13) : le champ de position montre la cote de l'étiquette définie
        et sa saisie est celle de l'étiquette (point posé et cadenas compris), dans les deux modes
        de la case « Coter depuis le centre » ; changer la liste ne déplace pas la forme."""
        form = self.ouvrir(DECOUPER)
        self.addCleanup(self.annuler_si_ouvert)
        usinage = self.usinages()[-1]
        panneau: Any = active.current(task_control.panel_key(self.doc))
        editeur = panneau._shape.editor  # pylint: disable=protected-access
        champ, case = enfant(form, "offset_U"), enfant(form, "fromCenter")
        choisir(enfant(form, "reference_U"), 0)  # du début : l'étiquette de gauche
        milieu = editeur.box().middle
        self.assertAlmostEqual(float(champ.property("rawValue")), editeur.value(DimKey.LEFT), 1)
        cliquer(case)  # depuis le bord
        self.assertAlmostEqual(float(champ.property("rawValue")), editeur.value(DimKey.LEFT), 1)
        self.assertEqual(editeur.box().middle, milieu, "la case ne déplace pas la forme")
        taper(champ, "30 mm")
        self.assertEqual(usinage.ShapeAnchor, "u-", "comme sur l'étiquette : le bord est posé")
        self.assertAlmostEqual(editeur.value(DimKey.LEFT), 30.0)
        self.assertAlmostEqual(float(champ.property("rawValue")), 30.0, 1)
        self.assertEqual(list(usinage.FixedDimensions), ["UOffset"])
        cadenas = enfant(form, "lock_UOffset")
        self.assertTrue(attendre(lambda: "fixée" in cadenas.toolTip()), "cadenas ouvert")
        choisir(enfant(form, "reference_U"), 2)  # de la fin : l'étiquette de droite
        self.assertAlmostEqual(float(champ.property("rawValue")), editeur.value(DimKey.RIGHT), 1)
        self.assertAlmostEqual(editeur.value(DimKey.LEFT), 30.0, msg="la forme n'a pas bougé")
        cliquer(case)  # depuis le centre
        self.assertAlmostEqual(float(champ.property("rawValue")), editeur.value(DimKey.RIGHT), 1)
        cliquer(bouton_annuler())
        controler_le_document(self, self.doc)

    @staticmethod
    def bouger(zone: Any, point: Any) -> None:
        """Mouvement de la souris envoyé à la zone d'affichage, comme la souris réelle (le
        mouvement simulé de QTest n'atteint pas FreeCAD à une échelle d'écran de 150 %)."""
        locale = QtCore.QPointF(point)
        mouvement = QtGui.QMouseEvent(
            QtCore.QEvent.Type.MouseMove,
            locale,
            QtCore.QPointF(zone.mapToGlobal(point)),
            QtCore.Qt.MouseButton.NoButton,
            QtCore.Qt.MouseButton.NoButton,
            QtCore.Qt.KeyboardModifier.NoModifier,
        )
        QtGui.QApplication.sendEvent(zone, mouvement)
        traiter_les_evenements()

    @staticmethod
    def annuler_si_ouvert() -> None:
        """Panneau refermé même si l'étape échoue, pour ne pas gêner les suivantes."""
        if panneau_ouvert():
            cliquer(bouton_annuler())

    @staticmethod
    def saisie_ouverte() -> bool:
        """Vrai si le champ de saisie d'une cote est visible dans la vue."""
        champs = QtGui.QApplication.allWidgets()
        return any(w.objectName() == "shapeDimensionField" and w.isVisible() for w in champs)


if __name__ == "__main__":
    unittest.main()
