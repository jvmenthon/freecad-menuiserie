# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scénario QTest : la texture du bois reste affichée quand la pièce est survolée ou sélectionnée
(ADR 0086).

FreeCAD 26.3 désactive l'unité de texture 0 de toute la forme dès qu'une de ses faces est
survolée ou sélectionnée : une texture posée sur cette unité disparaissait et la pièce devenait
unie. La vue 3D est rendue (softpipe en CI) puis mesurée : sur le parement d'une pièce texturée
de rayures noires et blanches, l'écart de luminosité reste grand dans chaque état ; une pièce
unie n'a aucun écart. Pièce sélectionnée entière : les arêtes du contour restent sombres (ADR
0086, jv 2026-12-14). Les seuils valent pour le rendu de softpipe (Mesa logiciel, comme en CI) :
ne pas lancer ce scénario avec un autre pilote.

    SCENARIO=tests.qtest.scenario_textures_selection RAPPORT_QTEST=rapport.txt \\
        xvfb-run -a freecad tests/qtest/lanceur.py
"""

from __future__ import annotations

import json
import os
import unittest
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Any, ClassVar

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from tests.gui.noeuds_texture import commutateur, voile_pose
from tests.gui.temporaire import dossier_temporaire
from tests.qtest.aides import (
    DOSSIER_DES_CAPTURES,
    activer_faulthandler,
    fermer,
    preparer,
    selectionner,
    selectionner_des_faces,
    traiter_les_evenements,
)
from tests.qtest.pieces import AXE_Z, face_vers

COTES = (1200.0, 200.0, 22.0)  # longueur, largeur, épaisseur : parement vu de dessus
IMAGE_PIXELS = (64, 32)
LARGEUR_DE_RAYURE = 4  # pixels de l'image : 32 rayures sur la longueur de la pièce
RENDU = (1200, 800)
# Bande centrée du rendu, dans le parement (la pièce, six fois plus longue que large, occupe
# toute la largeur de l'image après « Tout afficher »).
BANDE_X = (0.3, 0.7)
BANDE_Y = (0.48, 0.52)
PAS_DE_MESURE = 3  # pixels
ECART_TEXTURE = 60  # luminosité (0 à 255) : rayures noires et blanches bien au-delà
ECART_UNI = 10  # pièce unie : seul le lissage des couleurs peut varier
# Bleu moins rouge, en moyenne : 0 sur les rayures grises ; voile bleu de sélection de FreeCAD
# 26.3 (0, 171, 255) à 40 % : environ 100.
TEINTE_DU_VOILE = 40
BLANC = 250  # fond du rendu
ROUGE_MINIMAL = 200  # arête rouge (LineColor 1, 0, 0)
ARETE_SOMBRE = 40  # luminosité (0 à 255) : trait noir ; à la couleur de sélection, environ 130


MATERIAU_RAYE = {
    "id": "raye",
    "kind": "solid",
    "name": "Rayé",
    "density": 650,
    "thicknesses": [22],
    "color": "#E8D2A8",
    "texture": {"image": "textures/raye.png", "size": [600.0, 200.0]},
}
# Matériau uni de la pièce cachée : ses faces ne peuvent pas fournir de fausses rayures.
MATERIAU_UNI = {key: value for key, value in MATERIAU_RAYE.items() if key != "texture"}
MATERIAU_UNI.update(id="uni", name="Uni")


@contextmanager
def bibliotheque_rayee() -> Iterator[Path]:
    """Bibliothèque utilisateur temporaire des matériaux rayé et uni (``tests/gui/verifier_atelier``
    s'exécute à l'import : sa version n'est pas réutilisable ici) ; renvoie son dossier. Le
    paramètre ``UserLibraryPath`` est restauré à la fin ; seul un plantage de FreeCAD le
    laisserait sur ce dossier : lancer le scénario avec un ``FREECAD_USER_HOME`` jetable."""
    from freecad.menuiserie.features.library import reload_library
    from freecad.menuiserie.features.settings import PARAM_PATH, USER_LIBRARY_PARAM

    reglages = App.ParamGet(PARAM_PATH)
    avant = reglages.GetString(USER_LIBRARY_PARAM, "")
    dossier = dossier_temporaire()
    fichier = dossier / "materiaux.json"
    contenu = {"format": 1, "materials": [MATERIAU_RAYE, MATERIAU_UNI]}
    fichier.write_text(json.dumps(contenu), encoding="utf-8")
    ecrire_rayures(dossier / "textures" / "raye.png")
    reglages.SetString(USER_LIBRARY_PARAM, str(fichier))
    try:
        reload_library()
        yield dossier
    finally:
        if avant:
            reglages.SetString(USER_LIBRARY_PARAM, avant)
        else:
            reglages.RemString(USER_LIBRARY_PARAM)
        reload_library()


def ecrire_rayures(chemin: Path) -> None:
    """Image PNG de rayures verticales noires et blanches."""
    largeur, hauteur = IMAGE_PIXELS
    image = QtGui.QImage(largeur, hauteur, QtGui.QImage.Format.Format_RGB888)
    for x in range(largeur):
        gris = 255 if (x // LARGEUR_DE_RAYURE) % 2 else 0
        for y in range(hauteur):
            image.setPixelColor(x, y, QtGui.QColor(gris, gris, gris))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(chemin), "PNG"):
        raise OSError(f"image non écrite : {chemin}")


def rendu(nom: str) -> QtGui.QImage:
    """Rend la vue 3D vue de dessus ; le rendu est gardé dans ``CAPTURES_QTEST`` s'il est
    défini, sinon dans un dossier temporaire."""
    dossier = Path(os.environ.get(DOSSIER_DES_CAPTURES) or dossier_temporaire())
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"textures-{nom}.png"
    vue = Gui.activeView()
    vue.viewTop()
    vue.fitAll()
    traiter_les_evenements()
    vue.saveImage(str(chemin), *RENDU, "White")
    image = QtGui.QImage(str(chemin))
    if image.isNull():
        raise AssertionError(f"rendu illisible : {chemin}")
    return image


def pixels_de_la_bande(image: QtGui.QImage) -> list[QtGui.QColor]:
    """Pixels de la bande centrale du parement, un sur ``PAS_DE_MESURE``."""
    largeur, hauteur = image.width(), image.height()
    return [
        image.pixelColor(x, y)
        for x in range(int(largeur * BANDE_X[0]), int(largeur * BANDE_X[1]), PAS_DE_MESURE)
        for y in range(int(hauteur * BANDE_Y[0]), int(hauteur * BANDE_Y[1]), PAS_DE_MESURE)
    ]


def teinte_bleue(nom: str) -> float:
    """Excès moyen du bleu sur le rouge dans la bande (0 sur des rayures grises)."""
    pixels = pixels_de_la_bande(rendu(nom))
    return float(sum(p.blue() - p.red() for p in pixels) / len(pixels))


def luminosite_des_aretes(nom: str) -> int:
    """Luminosité la plus forte des arêtes du contour : premier pixel non blanc en partant du
    bord gauche (milieu de la hauteur) et du bord haut (milieu de la largeur)."""
    image = rendu(nom)
    largeur, hauteur = image.width(), image.height()
    rangee = (image.pixelColor(x, hauteur // 2) for x in range(largeur))
    colonne = (image.pixelColor(largeur // 2, y) for y in range(hauteur))
    return max(int(QtGui.qGray(_premier_non_blanc(pixels).rgb())) for pixels in (rangee, colonne))


def couleur_des_aretes(nom: str) -> QtGui.QColor:
    """Couleur de l'arête gauche du contour : premier pixel non blanc au milieu de la hauteur."""
    image = rendu(nom)
    return _premier_non_blanc(
        image.pixelColor(x, image.height() // 2) for x in range(image.width())
    )


def _premier_non_blanc(pixels: Iterator[QtGui.QColor]) -> QtGui.QColor:
    for pixel in pixels:
        if QtGui.qGray(pixel.rgb()) < BLANC:
            return pixel
    raise AssertionError("aucune arête : la pièce n'est pas dans le rendu")


def ecart_de_luminosite(nom: str) -> int:
    """Écart de luminosité (maximum moins minimum) dans la bande centrale du parement."""
    valeurs = [QtGui.qGray(p.rgb()) for p in pixels_de_la_bande(rendu(nom))]
    return int(max(valeurs) - min(valeurs))


def setUpModule() -> None:
    unittest.addModuleCleanup(activer_faulthandler())


class TextureAuSurvolEtALaSelection(unittest.TestCase):
    """Une pièce texturée de rayures, rendue dans chaque état de survol et de sélection."""

    doc: ClassVar[Any]
    piece: ClassVar[Any]
    parement: ClassVar[str]

    @classmethod
    def setUpClass(cls) -> None:
        from freecad.menuiserie.api import make_wood_part

        pile = ExitStack()
        cls.addClassCleanup(pile.close)
        pile.enter_context(bibliotheque_rayee())
        cls.doc = preparer("ScenarioTexturesSelection")
        cls.addClassCleanup(fermer, cls.doc)
        cls.piece = make_wood_part(*COTES, "raye", doc=cls.doc)
        # Pièce cachée sous la première : transparente quand la première est en édition.
        dessous = make_wood_part(600.0, 100.0, 18.0, "uni", doc=cls.doc)
        dessous.Placement = App.Placement(App.Vector(300, 50, -200), App.Rotation())
        cls.doc.recompute()
        cls.parement = face_vers(cls.piece, AXE_Z)
        traiter_les_evenements()

    def setUp(self) -> None:
        Gui.Selection.clearPreselection()
        Gui.Selection.clearSelection()
        traiter_les_evenements()

    def verifier_texture(self, etat: str) -> None:
        ecart = ecart_de_luminosite(etat)
        self.assertGreater(ecart, ECART_TEXTURE, f"{etat} : texture absente (écart {ecart})")

    def test_sans_selection(self) -> None:
        self.verifier_texture("sans-selection")

    def test_face_survolee(self) -> None:
        Gui.Selection.setPreselection(self.piece, self.parement)
        traiter_les_evenements()
        self.verifier_texture("face-survolee")

    def test_face_selectionnee(self) -> None:
        """Face seule : rendu de FreeCAD (bois multiplié par la couleur), sans voile."""
        selectionner_des_faces((self.piece, self.parement))
        self.assertFalse(voile_pose(self.piece.ViewObject))
        self.verifier_texture("face-selectionnee")

    def test_piece_selectionnee(self) -> None:
        """Pièce entière : voile de la couleur de sélection (bleu par défaut), bois visible."""
        selectionner(self.piece)
        self.assertTrue(voile_pose(self.piece.ViewObject))
        self.verifier_texture("piece-selectionnee")
        self.assertGreater(teinte_bleue("piece-selectionnee-teinte"), TEINTE_DU_VOILE)

    def test_aretes_noires_d_une_piece_selectionnee(self) -> None:
        """Pièce sélectionnée entière : arêtes dans leur couleur, pas dans celle de la sélection."""
        selectionner(self.piece)
        self.assertTrue(voile_pose(self.piece.ViewObject))
        luminosite = luminosite_des_aretes("aretes-piece-selectionnee")
        self.assertLess(luminosite, ARETE_SOMBRE, f"arêtes colorées (luminosité {luminosite})")

    def test_aretes_dans_leur_couleur(self) -> None:
        """Le second tracé reprend ``LineColor`` : rien n'est noir en dur."""
        vobj = self.piece.ViewObject
        avant = vobj.LineColor
        self.addCleanup(setattr, vobj, "LineColor", avant)
        vobj.LineColor = (1.0, 0.0, 0.0)
        selectionner(self.piece)
        rouge = couleur_des_aretes("aretes-rouges")
        self.assertGreater(rouge.red(), ROUGE_MINIMAL, f"arêtes {rouge.name()}")
        self.assertLess(max(rouge.green(), rouge.blue()), ARETE_SOMBRE, f"arêtes {rouge.name()}")

    def test_voile_retire_avec_la_selection(self) -> None:
        selectionner(self.piece)
        self.assertTrue(voile_pose(self.piece.ViewObject))
        Gui.Selection.clearSelection()
        traiter_les_evenements()
        self.assertFalse(voile_pose(self.piece.ViewObject))
        self.assertLess(abs(teinte_bleue("voile-retire")), TEINTE_DU_VOILE)

    def test_survol_d_une_piece_selectionnee(self) -> None:
        selectionner(self.piece)
        Gui.Selection.setPreselection(self.piece, self.parement)
        traiter_les_evenements()
        self.verifier_texture("survol-piece-selectionnee")

    def test_pick_sur_la_piece(self) -> None:
        """Garde contre le plantage, pas contre la perte de texture : le pick (ce que fait la
        souris au survol et au clic) calcule les primitives de la face texturée, et Coin plante
        sans projection sur l'unité 0 (ADR 0086)."""
        vue = Gui.activeView()
        vue.viewTop()
        vue.fitAll()
        traiter_les_evenements()
        centre = tuple(cote // 2 for cote in vue.getSize())
        info = vue.getObjectInfo(centre)
        self.assertIsNotNone(info, "rien sous la souris au centre de la vue")
        self.assertEqual(info["Object"], self.piece.Name)

    def test_piece_en_edition(self) -> None:
        """Panneau ouvert : les autres pièces passent en transparence (rendu trié, qui calcule
        aussi les primitives). Garde surtout contre le plantage de Coin (ADR 0086) ; la pièce
        éditée reste texturée."""
        from freecad.menuiserie.gui import task_control

        Gui.ActiveDocument.setEdit(self.piece, 0)
        traiter_les_evenements()
        try:
            self.assertIsNotNone(task_control.active_task_dialog(self.doc), "panneau non ouvert")
            self.verifier_texture("piece-en-edition")
        finally:
            tache = task_control.active_task_dialog(self.doc)
            if tache is not None:
                tache.reject()
            traiter_les_evenements()

    def test_piece_transparente(self) -> None:
        """Rendu trié de la transparence (primitives calculées) : garde contre le plantage."""
        vobj = self.piece.ViewObject
        vobj.Transparency = 50
        try:
            self.verifier_texture("piece-transparente")
        finally:
            vobj.Transparency = 0

    def test_mesure_d_une_piece_unie(self) -> None:
        """Témoin de la mesure : sans texture, le parement est uni."""
        vobj = self.piece.ViewObject
        switch = commutateur(vobj)
        if switch is None:
            self.fail("switch MenuiserieTexture absent")
        visible = switch.whichChild.getValue()
        switch.whichChild = -1
        try:
            ecart = ecart_de_luminosite("piece-unie")
        finally:
            switch.whichChild = visible
        self.assertLess(ecart, ECART_UNI, f"pièce unie : écart {ecart}")
