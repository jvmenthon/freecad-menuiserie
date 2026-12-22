# SPDX-License-Identifier: LGPL-2.1-or-later
"""Captures d'écran de l'atelier pour les PR : vue 3D, fenêtre complète, gros plan texture,
panneau de tâche de la pièce de bois, panneau d'une pièce tournée de 15 degrés
(``panneau-rotation.png``), panneau d'un assemblage (``panneau-assemblage.png``) et
panneau de l'ensemble (``panneau-ensemble.png``), l'ensemble sélectionné seul dans la vue 3D
(``ensemble-selectionne.png`` : boîte en transparence, doubles flèches de face, flèches de
déplacement et anneaux de rotation), puis la feuille « Liste de débit » du
document (``feuille-de-debit.png``, commande « Liste de débit » lancée sans sélection), enfin le
panneau « Fermer le caisson » ouvert sur une planche de 600 x 400 x 18 mm, aperçu visible
(``panneau-fermer-le-caisson.png`` et ``vue-fermer-le-caisson.png``), et le panneau « Réparer les
assemblages » d'un caisson dont la tablette dessinée a été allongée de 10 mm
(``panneau-reparer-les-assemblages.png``, aperçu en direct, pièces touchées en surbrillance), et
les panneaux « Percer » (``panneau-percer.png`` : ligne de trous au pas de 32 mm) et « Découper »
(``panneau-decouper.png`` : triangle de 160 x 80 mm à 100 mm du début) ouverts sur une planche
de 600 x 400 x 18 mm, aperçu visible, et le panneau « Empreinte » (``panneau-empreinte.png`` : un
montant de 45 x 45 mm qui traverse une étagère de 600 x 400 x 18 mm, trou de 46 x 46 mm) et le
panneau « Contour » (``panneau-contour.png`` : étagère au coin coupé en biseau, poignées carrées et
cotes dans la vue 3D, point actif en orange), et le tableau « Vérifier l'assemblage » sous la vue
3D, collision choisie, volume commun en rouge (``tableau-verifier-l-assemblage.png``).

Exécuté par FreeCAD lui-même, avec un serveur X virtuel (le rendu 3D a besoin d'OpenGL),
l'atelier étant installé dans le dossier ``Mod`` de ``FREECAD_USER_HOME`` :

    CAPTURES=dossier LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=softpipe \
        xvfb-run -a -s "-screen 0 1600x1000x24" freecad tools/captures_interface.py

Le pilote logiciel ``softpipe`` est nécessaire : avec ``llvmpipe`` (par défaut), la vue 3D
hors écran sort blanche ou tronquée.

Les images PNG sont écrites dans le dossier ``CAPTURES`` ; le fichier ``CAPTURES/OK`` signale
la réussite (la sortie standard est captée par la console de FreeCAD).

La scène utilise une bibliothèque utilisateur temporaire (paramètre ``UserLibraryPath``, rétabli
à la fin) qui ajoute un chêne muni d'une texture de test produite par le script : un quadrillage
tous les 100 mm, veiné dans le sens du fil (la largeur de l'image) et marqué « fil → ». Les
carreaux doivent mesurer 100 mm sur toutes les pièces, quelles que soient leurs cotes (gros plan
``texture.png``). Le meuble de ``vue-3d.png`` montre les photos des matériaux intégrés ; à côté,
un cadre (cadre de référence de la spécification J3) est assemblé par quatre tenons-mortaises,
traversants dans le montant de devant pour que leurs bouts soient visibles. Les pièces du meuble
forment l'ensemble « Meuble » (J4) : l'arbre les range sous lui, et son panneau montre ses
cotes, ce que fait chaque pièce quand une cote change et les distances aux bords du côté gauche.
"""

import faulthandler
import json
import os
import sys
import tempfile
import time
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui

faulthandler.enable(sys.__stderr__ or sys.stderr)  # trace Python d'un plantage de FreeCAD

QUADRILLE = "chene-quadrille"
# (longueur, largeur, épaisseur, matériau, repère, position en mm) : un petit caisson.
PIECES = (
    (800.0, 400.0, 22.0, "chene", "Dessus", (0.0, 0.0, 600.0)),
    (600.0, 400.0, 22.0, "chene", "Côté gauche", (22.0, 0.0, 0.0)),
    (600.0, 400.0, 22.0, "chene", "Côté droit", (800.0, 0.0, 0.0)),
    (756.0, 380.0, 19.0, "mdf", "Étagère", (22.0, 10.0, 280.0)),
    (756.0, 580.0, 8.0, "cp-bouleau", "Fond", (22.0, 400.0, 0.0)),
)
# Cadre assemblé : (repère, longueur, position x, y en mm, rotation autour de Z en degrés).
CADRE = (
    ("Montant avant", 600.0, 1000.0, 0.0, 0.0),
    ("Montant arrière", 600.0, 1000.0, 340.0, 0.0),
    ("Traverse gauche", 280.0, 1060.0, 60.0, 90.0),
    ("Traverse droite", 280.0, 1600.0, 60.0, 90.0),
)
# Tenons-mortaises (mortaise, tenon, traversant) du cadre.
TENONS = (
    ("Montant avant", "Traverse gauche", True),
    ("Montant avant", "Traverse droite", True),
    ("Montant arrière", "Traverse gauche", False),
    ("Montant arrière", "Traverse droite", False),
)
# Gros plan : deux planches de 800 sur 200 mm, fil en long puis en travers (décalage en Y).
PLANCHES = (("Length", 0.0), ("Width", 300.0))
TAILLE = (1600, 1000)
# Pièce ouverte dans le panneau de tâche : contreplaqué de 8 mm, hors épaisseur standard, pour
# montrer aussi l'avertissement.
PIECE_DU_PANNEAU = "Fond"
# Assemblage dont le panneau est capturé (premier tenon-mortaise du cadre, traversant).
ASSEMBLAGE_DU_PANNEAU = "Tenon-mortaise"
# Ensemble formé des pièces du meuble, et membre choisi dans son panneau.
ENSEMBLE = "Meuble"
MEMBRE_DU_PANNEAU = "Côté gauche"
# Pièce hors ensemble, tournée de 15 degrés autour de Z, dont le panneau montre les champs d'angle
# (lot RO-c de la rotation libre) ; position en mm.
PIECE_INCLINEE = "Tablette inclinée"
ANGLE_INCLINE = 15.0
POSITION_INCLINEE = (0.0, -700.0, 0.0)
ATTENTE_DU_VOLET_MS = 1500
TEXTURE_MM = (600, 200)  # largeur (sens du fil) et hauteur couvertes par l'image
PIXELS_PAR_MM = 2
PAS_MM = 100
PARAMETRES = "User parameter:BaseApp/Preferences/Mod/Menuiserie"


def dessiner_quadrillage(chemin: Path) -> None:
    """Image de test : fond bois, veinage dans le sens de la largeur, quadrillage tous les
    100 mm et mention « fil → » dans le premier carreau."""
    from PySide import QtCore, QtGui

    largeur, hauteur = (cote * PIXELS_PAR_MM for cote in TEXTURE_MM)
    pas = PAS_MM * PIXELS_PAR_MM
    image = QtGui.QImage(largeur, hauteur, QtGui.QImage.Format.Format_RGB888)
    image.fill(QtGui.QColor("#E3C595"))
    peintre = QtGui.QPainter(image)
    peintre.setPen(QtGui.QPen(QtGui.QColor("#B98A57"), 2))
    for y in range(6, hauteur, 14):
        peintre.drawLine(0, y, largeur, y)
    peintre.setPen(QtGui.QPen(QtGui.QColor("#4A2C14"), 6))
    for x in range(0, largeur + 1, pas):
        peintre.drawLine(x, 0, x, hauteur)
    for y in range(0, hauteur + 1, pas):
        peintre.drawLine(0, y, largeur, y)
    peintre.setFont(QtGui.QFont("Sans", 36, QtGui.QFont.Weight.Bold))
    peintre.drawText(QtCore.QRect(0, 0, pas, pas), QtCore.Qt.AlignmentFlag.AlignCenter, "fil →")
    peintre.end()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(chemin), "PNG"):
        raise OSError(f"image non écrite : {chemin}")


@contextmanager
def bibliotheque_de_captures() -> Iterator[None]:
    """Bibliothèque utilisateur temporaire avec le chêne quadrillé ; rétablie à la fin."""
    from freecad.menuiserie.features.library import reload_library
    from freecad.menuiserie.features.settings import USER_LIBRARY_PARAM

    parametres = App.ParamGet(PARAMETRES)
    precedent = parametres.GetString(USER_LIBRARY_PARAM, "")
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "materiaux.json"
        dessiner_quadrillage(fichier.parent / "textures" / "quadrillage.png")
        quadrille = {
            "id": QUADRILLE,
            "kind": "solid",
            "name": "Chêne quadrillé (texture de test)",
            "density": 710,
            "thicknesses": [22],
            "color": "#B8875A",
            "texture": {"image": "textures/quadrillage.png", "size": list(TEXTURE_MM)},
        }
        contenu = {"format": 1, "materials": [quadrille]}
        fichier.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
        parametres.SetString(USER_LIBRARY_PARAM, str(fichier))
        try:
            reload_library()
            yield
        finally:
            parametres.SetString(USER_LIBRARY_PARAM, precedent)
            reload_library()


def construire() -> None:
    """Crée le document et ses pièces avec l'API publique de l'atelier."""
    from freecad.menuiserie import api

    doc = App.newDocument("Captures")
    for longueur, largeur, epaisseur, materiau, repere, position in PIECES:
        piece = api.make_wood_part(longueur, largeur, epaisseur, materiau, mark=repere, doc=doc)
        piece.Label = repere
        if repere in ("Côté gauche", "Côté droit"):
            # Les côtés sont debout : longueur verticale, largeur en profondeur.
            rotation = App.Rotation(App.Vector(0, 1, 0), -90)
            piece.Placement = App.Placement(App.Vector(*position), rotation)
        elif repere == "Fond":
            rotation = App.Rotation(App.Vector(1, 0, 0), 90)
            piece.Placement = App.Placement(App.Vector(*position), rotation)
        else:
            piece.Placement.Base = App.Vector(*position)
    doc.recompute()
    meuble = [doc.getObjectsByLabel(repere)[0] for *_cotes, repere, _position in PIECES]
    api.make_furniture(meuble, label=ENSEMBLE)
    construire_le_cadre(doc)
    construire_la_piece_en_bois(doc)
    construire_la_piece_inclinee(doc)
    afficher_la_vue_du_document(doc.Name)
    Gui.Selection.clearSelection()


def construire_le_cadre(doc: Any) -> None:
    """Cadre à plat assemblé par quatre tenons-mortaises (fabrique de l'api)."""
    from freecad.menuiserie import api

    pieces = {}
    for repere, longueur, x, y, angle in CADRE:
        piece = api.make_wood_part(longueur, 60.0, 22.0, "chene", mark=repere, doc=doc)
        piece.Label = repere
        rotation = App.Rotation(App.Vector(0, 0, 1), angle)
        piece.Placement = App.Placement(App.Vector(x, y, 0.0), rotation)
        pieces[repere] = piece
    doc.recompute()
    for mortaise, tenon, traversant in TENONS:
        api.make_mortise_tenon(pieces[mortaise], pieces[tenon], through=traversant)


def construire_la_piece_en_bois(doc: Any) -> None:
    """Pied tourné dessiné avec Part (cylindre), converti en pièce en bois de noyer."""
    from freecad.menuiserie import api

    rond = doc.addObject("Part::Cylinder", "PiedTourne")
    rond.Radius, rond.Height = 25.0, 600.0
    rond.Placement = App.Placement(App.Vector(1300.0, 600.0, 0.0), App.Rotation())
    doc.recompute()
    piece = api.make_shaped_part(rond, "noyer", "Pied tourné")
    piece.Label = "Pied tourné"
    doc.recompute()


def construire_la_piece_inclinee(doc: Any) -> None:
    """Tablette hors ensemble, tournée de 15 degrés autour de Z (champs d'angle du panneau)."""
    from freecad.menuiserie import api

    piece = api.make_wood_part(600.0, 300.0, 22.0, "chene", mark=PIECE_INCLINEE, doc=doc)
    piece.Label = PIECE_INCLINEE
    rotation = App.Rotation(App.Vector(0, 0, 1), ANGLE_INCLINE)
    piece.Placement = App.Placement(App.Vector(*POSITION_INCLINEE), rotation)
    doc.recompute()


def afficher_la_vue_du_document(nom_document: str) -> None:
    """Met la vue 3D du document au premier plan, devant la page d'accueil."""
    from PySide import QtWidgets

    zone = Gui.getMainWindow().findChild(QtWidgets.QMdiArea)
    for fenetre in zone.subWindowList():
        if fenetre.windowTitle().startswith(nom_document):
            zone.setActiveSubWindow(fenetre)
    Gui.updateGui()


def capturer_fermer_le_caisson(dossier: Path) -> None:
    """Document « Fermer le caisson » : une planche de 600 x 400 x 18 mm sélectionnée, la commande
    lancée, le panneau ouvert avec son aperçu ; fenêtre complète (``panneau-fermer-le-caisson.png``)
    puis vue 3D seule (``vue-fermer-le-caisson.png``). Le panneau est refermé par « Annuler »."""
    from freecad.menuiserie import api

    doc = App.newDocument("FermerLeCaisson")
    planche = api.make_wood_part(600.0, 400.0, 18.0, "chene", mark="Dessous", doc=doc)
    planche.Label = "Dessous"
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(planche)
    Gui.updateGui()
    Gui.Command.get("Menuiserie_CloseCarcass").run()
    Gui.updateGui()
    vue.fitAll()
    volet = volet_des_taches(fenetre)
    fenetre_complete(fenetre, vue, devant=volet).save(
        str(dossier / "panneau-fermer-le-caisson.png")
    )
    vue.saveImage(str(dossier / "vue-fermer-le-caisson.png"), TAILLE[0], TAILLE[1], "White")
    Gui.Control.activeTaskDialog().reject()
    Gui.Selection.clearSelection()


# Caisson réparé : (repère, cotes, position) des planches ; les joues sont debout (épaisseur sur X).
JOUE = (200.0, 120.0, 20.0)
PORTEE = 320.0
PLANCHES_DU_CAISSON = (
    ("G", JOUE, (0.0, 0.0, 200.0)),
    ("D", JOUE, (20.0 + PORTEE, 0.0, 200.0)),
    ("S", (PORTEE, 120.0, 20.0), (20.0, 0.0, 180.0)),
    ("F", (PORTEE, 120.0, 20.0), (20.0, 0.0, 0.0)),
)


def dessiner_rectangle(esquisse: Any, x1: float, y1: float) -> None:
    """Remplace le dessin de ``esquisse`` par un rectangle fermé de (0, 0) à (``x1``, ``y1``)."""
    import Part
    import Sketcher

    esquisse.deleteAllGeometry()
    coins = [App.Vector(0, 0, 0), App.Vector(x1, 0, 0), App.Vector(x1, y1, 0), App.Vector(0, y1, 0)]
    for rang, depart in enumerate(coins):
        esquisse.addGeometry(Part.LineSegment(depart, coins[(rang + 1) % 4]), False)
    for rang in range(4):
        esquisse.addConstraint(Sketcher.Constraint("Coincident", rang, 2, (rang + 1) % 4, 1))
    esquisse.Document.recompute()


def construire_le_caisson_a_reparer(doc: Any) -> Any:
    """Caisson de deux joues, d'un dessus, d'un fond et d'une tablette dessinée (pièce en bois),
    chacun assemblé aux joues par un tenon-mortaise ; renvoie l'esquisse de la tablette."""
    from freecad.menuiserie import api

    debout = App.Rotation(App.Vector(0, 1, 0), 90)
    pieces = {}
    for repere, cotes, base in PLANCHES_DU_CAISSON:
        planche = api.make_wood_part(*cotes, "chene", mark=repere, doc=doc)
        planche.Label = repere
        tournee = debout if repere in ("G", "D") else App.Rotation()
        planche.Placement = App.Placement(App.Vector(*base), tournee)
        pieces[repere] = planche
    esquisse = doc.addObject("Sketcher::SketchObject", "Profil")
    dessiner_rectangle(esquisse, PORTEE, 120.0)
    tablette = api.make_shaped_part(esquisse, mark="T", profile_thickness=20.0)
    tablette.Label = "T"
    tablette.Placement = App.Placement(App.Vector(20.0, 0.0, 100.0), App.Rotation())
    pieces["T"] = tablette
    doc.recompute()
    for joue in ("G", "D"):
        for autre in ("S", "T", "F"):
            api.make_mortise_tenon(pieces[joue], pieces[autre])
    doc.recompute()
    return esquisse


def capturer_reparer_les_assemblages(dossier: Path) -> None:
    """Document « Réparer » : la tablette dessinée allongée de 10 mm à droite, la commande « Réparer
    les assemblages » lancée ; fenêtre complète avec le panneau et son aperçu
    (``panneau-reparer-les-assemblages.png``). Le panneau est refermé par « Annuler »."""
    doc = App.newDocument("Reparer")
    esquisse = construire_le_caisson_a_reparer(doc)
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    dessiner_rectangle(esquisse, PORTEE + 10.0, 120.0)  # allongée de 10 mm à droite
    Gui.Selection.clearSelection()
    Gui.updateGui()
    Gui.Command.get("Menuiserie_RepairJoints").run()
    Gui.updateGui()
    vue.fitAll()
    volet = volet_des_taches(fenetre)
    fenetre_complete(fenetre, vue, devant=volet).save(
        str(dossier / "panneau-reparer-les-assemblages.png")
    )
    Gui.Control.activeTaskDialog().reject()
    Gui.Selection.clearSelection()


def regler_le_triangle(formulaire, qt_widgets) -> None:
    """Forme « Triangle » de 160 x 80 mm posée à 100 mm du début de u (elle reste entièrement sur
    la planche : le centre de sa boîte est la position, un triangle à 0 mm du début serait coupé
    par le bord en une encoche rectangulaire) ; v reste centré. La position est appliquée en
    dernier : changer la référence relit tous les champs."""
    formulaire.findChild(qt_widgets.QToolButton, "shape_triangle").click()
    for propriete, valeur in (("ShapeLength", 160.0), ("ShapeWidth", 80.0)):
        formulaire.findChild(qt_widgets.QWidget, f"field_{propriete}").setProperty(
            "rawValue", valeur
        )
    formulaire.findChild(qt_widgets.QWidget, "offset_U").setProperty("rawValue", 100.0)
    formulaire.findChild(qt_widgets.QComboBox, "reference_U").setCurrentIndex(0)


def capturer_percer_et_decouper(dossier: Path) -> None:
    """Document « Usinages » : une planche de 600 x 400 x 18 mm sélectionnée, « Percer » lancée
    avec le préréglage système 32 (``panneau-percer.png``), puis « Découper » avec un triangle de
    160 x 80 mm à 100 mm du début (``panneau-decouper.png``) ; fenêtre complète avec le panneau et
    l'aperçu. Chaque panneau est refermé par « Annuler »."""
    from PySide import QtWidgets

    from freecad.menuiserie import api

    doc = App.newDocument("Usinages")
    planche = api.make_wood_part(600.0, 400.0, 18.0, "chene", mark="Plateau", doc=doc)
    planche.Label = "Plateau"
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    for commande, fichier in (
        ("Menuiserie_Drill", "panneau-percer.png"),
        ("Menuiserie_Cutout", "panneau-decouper.png"),
    ):
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(planche)
        Gui.updateGui()
        Gui.Command.get(commande).run()
        Gui.updateGui()
        volet = volet_des_taches(fenetre)
        formulaire = volet.findChild(QtWidgets.QWidget, "MachiningTaskPanel")
        if commande == "Menuiserie_Drill":
            formulaire.findChild(QtWidgets.QPushButton, "system32").click()
        else:
            regler_le_triangle(formulaire, QtWidgets)
        Gui.updateGui()
        vue.fitAll()
        fenetre_complete(fenetre, vue, devant=volet).save(str(dossier / fichier))
        Gui.Control.activeTaskDialog().reject()
    Gui.Selection.clearSelection()


def capturer_empreinte(dossier: Path) -> None:
    """Document « Empreinte » : une étagère de 600 x 400 x 18 mm et un montant de 45 x 45 x 700 mm
    qui la traverse ; les deux pièces sélectionnées, « Empreinte » lancée (``panneau-empreinte.png``
    : les trois étapes, jeu de 0,5 mm, débouchant, trou de 46 x 46 mm visible) ; fenêtre complète
    avec le panneau et l'aperçu. Le panneau est refermé par « Annuler »."""
    from PySide import QtWidgets

    from freecad.menuiserie import api

    doc = App.newDocument("Empreinte")
    etagere = api.make_wood_part(600.0, 400.0, 18.0, "chene", mark="Etagere", doc=doc)
    etagere.Label = "Étagère 2"
    montant = api.make_wood_part(45.0, 45.0, 700.0, "chene", mark="Montant", doc=doc)
    montant.Label = "Montant gauche"
    montant.Placement.Base = App.Vector(277.5, 177.5, -300.0)
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(etagere)
    Gui.Selection.addSelection(montant)
    Gui.updateGui()
    Gui.Command.get("Menuiserie_Footprint").run()
    Gui.updateGui()
    volet = volet_des_taches(fenetre)
    if volet.findChild(QtWidgets.QWidget, "FootprintTaskPanel") is None:
        raise RuntimeError("panneau « Empreinte » non ouvert")
    Gui.updateGui()
    vue.fitAll()
    fenetre_complete(fenetre, vue, devant=volet).save(str(dossier / "panneau-empreinte.png"))
    Gui.Control.activeTaskDialog().reject()
    Gui.Selection.clearSelection()


def capturer_contour(dossier: Path) -> None:
    """Document « Contour » : une étagère de 600 x 400 x 18 mm dont le coin (fin, fin) est coupé en
    biseau de 100 x 100 mm ; « Contour » lancée (``panneau-contour.png`` : panneau « Contour —
    Étagère 2 » sur le point actif, poignées carrées, cotes de chaque côté et du point actif dans la
    vue 3D) ; fenêtre complète avec le panneau. Le panneau est refermé par « Annuler »."""
    from PySide import QtWidgets

    from freecad.menuiserie import api
    from freecad.menuiserie.gui import task_control
    from freecad.menuiserie.gui.task_panels import active

    doc = App.newDocument("Contour")
    etagere = api.make_wood_part(600.0, 400.0, 18.0, "chene", mark="Etagere", doc=doc)
    etagere.Label = "Étagère 2"
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(etagere)
    Gui.updateGui()
    Gui.Command.get("Menuiserie_Contour").run()
    Gui.updateGui()
    volet = volet_des_taches(fenetre)
    if volet.findChild(QtWidgets.QWidget, "ContourTaskPanel") is None:
        raise RuntimeError("panneau « Contour » non ouvert")
    panneau = active.current(task_control.panel_key(doc))
    if panneau is None:
        raise RuntimeError("panneau « Contour » non inscrit pour le document")
    if not panneau.handles.shown():
        raise RuntimeError(
            f"poignées du contour absentes de la vue 3D (vue active : {type(Gui.activeView())})"
        )
    editeur = panneau.editor
    depart = api.ContourPoint(
        api.Anchored(api.Anchor.START, 0.0), api.Anchored(api.Anchor.START, 0.0)
    )
    fin = api.Anchored(api.Anchor.END, 0.0)
    biseau = api.ContourCut(
        (
            depart,
            api.ContourPoint(fin, depart.v),
            api.ContourPoint(fin, api.Anchored(api.Anchor.END, 100.0)),
            api.ContourPoint(api.Anchored(api.Anchor.END, 100.0), fin),
            api.ContourPoint(depart.u, fin),
        )
    )
    if not editeur.propose(biseau):
        raise RuntimeError(editeur.message)
    editeur.select(3)  # le point actif (orange) et ses cotes
    Gui.updateGui()
    vue.fitAll()
    fenetre_complete(fenetre, vue, devant=volet).save(str(dossier / "panneau-contour.png"))
    Gui.Control.activeTaskDialog().reject()
    Gui.Selection.clearSelection()


def attendre_le_tableau(tableau: Any) -> None:
    """Laisse tourner la boucle d'événements jusqu'à la fin du calcul par paquets du tableau."""
    from PySide import QtCore

    for _ in range(100):
        boucle = QtCore.QEventLoop()
        QtCore.QTimer.singleShot(100, boucle.quit)
        boucle.exec()
        if tableau.settled:
            return


def capturer_verifier_l_assemblage(dossier: Path) -> None:
    """Document « Vérifier » : deux planches qui se traversent et une troisième posée sur l'une ;
    la commande « Vérifier l'assemblage » lancée sans sélection, le tableau ouvert sous la vue 3D,
    la ligne de la collision choisie (volume commun en rouge) ; fenêtre complète
    (``tableau-verifier-l-assemblage.png``). Le tableau est refermé ensuite."""
    from freecad.menuiserie import api
    from freecad.menuiserie.core.interference import Nature
    from freecad.menuiserie.gui.interference_dock import panel

    doc = App.newDocument("Verifier")
    for repere, position in (
        ("Fond", (0, 0, 0)),
        ("Tablette", (300, 0, 10)),
        ("Dessus", (0, 0, 22)),
    ):
        planche = api.make_wood_part(600.0, 200.0, 22.0, "chene", mark=repere, doc=doc)
        planche.Label = repere
        planche.Placement = App.Placement(App.Vector(*position), App.Rotation())
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    fenetre, vue = Gui.getMainWindow(), Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.Selection.clearSelection()
    Gui.Command.get("Menuiserie_CheckInterferences").run()
    tableau = panel()
    attendre_le_tableau(tableau)
    rang = next(i for i, ligne in enumerate(tableau.rows) if ligne.nature is Nature.COLLISION)
    tableau.table.selectRow(rang)
    Gui.updateGui()
    vue.fitAll()
    fenetre_complete(fenetre, vue).save(str(dossier / "tableau-verifier-l-assemblage.png"))
    tableau.parent().close()
    Gui.Selection.clearSelection()


def construire_gros_plan() -> None:
    """Document « Texture » : deux planches quadrillées, fil en long puis en travers."""
    from freecad.menuiserie import api

    doc = App.newDocument("Texture")
    for fil, y in PLANCHES:
        planche = api.make_wood_part(800.0, 200.0, 22.0, QUADRILLE, mark=f"Fil {fil}", doc=doc)
        planche.Label = f"Fil {fil}"
        planche.GrainDirection = fil
        planche.Placement.Base = App.Vector(0.0, y, 0.0)
    doc.recompute()
    afficher_la_vue_du_document(doc.Name)
    Gui.Selection.clearSelection()


def capturer_gros_plan(dossier: Path) -> None:
    """Vue isométrique rapprochée des deux planches (texture et arêtes)."""
    vue = Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.updateGui()
    vue.fitAll()
    Gui.updateGui()
    vue.saveImage(str(dossier / "texture.png"), TAILLE[0], TAILLE[1], "White")


def capturer(dossier: Path) -> None:
    """Vue 3D isométrique seule, puis fenêtre complète (arbre, propriétés, vue)."""
    fenetre = Gui.getMainWindow()
    fenetre.resize(*TAILLE)
    fenetre.showMaximized()
    Gui.updateGui()
    vue = Gui.ActiveDocument.ActiveView
    vue.setCameraType("Orthographic")
    vue.viewIsometric()
    Gui.updateGui()
    vue.fitAll()
    Gui.updateGui()
    vue.saveImage(str(dossier / "vue-3d.png"), TAILLE[0], TAILLE[1], "White")
    # La fenêtre montre aussi l'arbre et les propriétés de la première pièce.
    Gui.Selection.addSelection(App.ActiveDocument.Objects[0])
    Gui.updateGui()
    fenetre_complete(fenetre, vue).save(str(dossier / "fenetre.png"))
    capturer_le_panneau(dossier, fenetre, vue)


def capturer_le_panneau(dossier: Path, fenetre, vue) -> None:
    """Fenêtre complète avec le panneau de tâche ouvert sur une pièce (comme au double-clic)."""
    Gui.Selection.clearSelection()
    piece = App.ActiveDocument.getObjectsByLabel(PIECE_DU_PANNEAU)[0]
    Gui.ActiveDocument.setEdit(piece, 0)
    Gui.updateGui()
    volet = volet_des_taches(fenetre)
    fenetre_complete(fenetre, vue, devant=volet).save(str(dossier / "panneau.png"))
    Gui.Control.activeTaskDialog().reject()
    capturer_le_panneau_de_rotation(dossier, fenetre, vue)


def capturer_le_panneau_de_rotation(dossier: Path, fenetre, vue) -> None:
    """Fenêtre complète avec le panneau d'une pièce tournée de 15 degrés : groupe « Rotation »
    avec ses boutons de quart de tour et ses champs d'angle X, Y, Z."""
    piece = App.ActiveDocument.getObjectsByLabel(PIECE_INCLINEE)[0]
    Gui.ActiveDocument.setEdit(piece, 0)
    Gui.updateGui()
    volet = volet_des_taches(fenetre)
    fenetre_complete(fenetre, vue, devant=volet).save(str(dossier / "panneau-rotation.png"))
    Gui.Control.activeTaskDialog().reject()
    capturer_le_panneau_d_assemblage(dossier, fenetre, vue)


def capturer_le_panneau_d_assemblage(dossier: Path, fenetre, vue) -> None:
    """Fenêtre complète avec le panneau d'un tenon-mortaise du cadre (comme au double-clic)."""
    assemblage = next(
        obj
        for obj in App.ActiveDocument.Objects
        if str(obj.Label).startswith(f"{ASSEMBLAGE_DU_PANNEAU} : ")
    )
    Gui.ActiveDocument.setEdit(assemblage, 0)
    Gui.updateGui()
    volet = volet_des_taches(fenetre)
    image = fenetre_complete(fenetre, vue, devant=volet)
    image.save(str(dossier / "panneau-assemblage.png"))
    Gui.Control.activeTaskDialog().reject()
    capturer_le_panneau_d_ensemble(dossier, fenetre, vue)


def capturer_le_panneau_d_ensemble(dossier: Path, fenetre, vue) -> None:
    """Fenêtre complète avec le panneau de l'ensemble (comme au double-clic), un côté choisi
    dans la liste des membres pour montrer ses six distances aux bords."""
    from PySide import QtCore, QtGui

    ensemble = App.ActiveDocument.getObjectsByLabel(ENSEMBLE)[0]
    membre = App.ActiveDocument.getObjectsByLabel(MEMBRE_DU_PANNEAU)[0]
    Gui.ActiveDocument.setEdit(ensemble, 0)
    Gui.updateGui()
    arbre = fenetre.findChild(QtGui.QTreeWidget, "membersTree")
    for i in range(arbre.topLevelItemCount()):
        item = arbre.topLevelItem(i)
        item.setSelected(item.data(0, QtCore.Qt.ItemDataRole.UserRole) == membre.Name)
    volet = volet_des_taches(fenetre)
    image = fenetre_complete(fenetre, vue, devant=volet)
    image.save(str(dossier / "panneau-ensemble.png"))
    Gui.Control.activeTaskDialog().reject()
    capturer_l_ensemble_selectionne(dossier, vue)
    capturer_la_feuille_de_debit(dossier, fenetre)


def capturer_l_ensemble_selectionne(dossier: Path, vue) -> None:
    """Vue 3D isométrique avec l'ensemble sélectionné seul dans l'arbre : la session de glissement
    dessine sa boîte, ses six poignées de face, ses trois flèches et ses trois anneaux (EN-c)."""
    ensemble = App.ActiveDocument.getObjectsByLabel(ENSEMBLE)[0]
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(ensemble)
    Gui.updateGui()  # l'observateur de sélection dessine au tour de boucle suivant
    vue.fitAll()
    Gui.updateGui()
    vue.saveImage(str(dossier / "ensemble-selectionne.png"), TAILLE[0], TAILLE[1], "White")
    Gui.Selection.clearSelection()


def capturer_la_feuille_de_debit(dossier: Path, fenetre) -> None:
    """Fenêtre complète avec la feuille « Liste de débit » de tout le document, ouverte dans
    son onglet par la commande (la vue Spreadsheet n'est pas une zone OpenGL : ``grab()``
    suffit)."""
    Gui.Selection.clearSelection()
    Gui.Command.get("Menuiserie_CutList").run()
    Gui.updateGui()
    fenetre.grab().save(str(dossier / "feuille-de-debit.png"))


MAX_PLANS = 4  # plans de pièce capturés au plus
LARGEUR_PLAN_PX = 2000


def rendre_la_page(page: Any, chemin: Path) -> None:
    """Page TechDraw exportée en SVG par TechDraw puis rendue en PNG par Qt, fond blanc."""
    import TechDrawGui
    from PySide import QtGui, QtSvg

    with tempfile.TemporaryDirectory() as dossier:
        svg = os.path.join(dossier, "page.svg")
        TechDrawGui.exportPageAsSvg(page, svg)
        rendu = QtSvg.QSvgRenderer(svg)
        taille = rendu.defaultSize()
        echelle = LARGEUR_PLAN_PX / max(taille.width(), 1)
        image = QtGui.QImage(
            int(taille.width() * echelle),
            int(taille.height() * echelle),
            QtGui.QImage.Format_ARGB32,
        )
        image.fill(QtGui.QColor("white"))
        peintre = QtGui.QPainter(image)
        rendu.render(peintre)
        peintre.end()
        image.save(str(chemin))


ATTENTE_DES_VUES_MS = 3000  # calcul des lignes cachées (HLR) des vues, en tâche de fond


def attendre_les_vues(doc: Any) -> None:
    """Laisse TechDraw finir ses vues (calculées dans des fils à part dans l'interface), puis
    recalcule le document pour que les cotes lisent la géométrie finie."""
    from PySide import QtCore

    for _ in range(2):
        boucle = QtCore.QEventLoop()
        QtCore.QTimer.singleShot(ATTENTE_DES_VUES_MS, boucle.quit)
        boucle.exec()
        doc.recompute()
        Gui.updateGui()


def capturer_les_plans(dossier: Path) -> None:
    """Plan de l'ensemble de tout le document de la scène et ses premiers plans de pièce
    (``plan-ouvrage.png``, ``plan-piece-<n>.png``) : pour juger la lisibilité des pages."""
    from freecad.menuiserie import api
    from freecad.menuiserie.features.drawing import document_scope
    from freecad.menuiserie.gui.drawing_hlr import HlrWait
    from freecad.menuiserie.gui.drawing_pdf import show_page

    doc = App.ActiveDocument
    attente = api.DrawingOptions(settle=HlrWait(60.0))  # comme les commandes de l'atelier
    pages = [
        ("plan-ouvrage", api.make_overall_drawing(doc, document_scope(doc), attente)),
        ("plan-eclate", api.make_exploded_drawing(doc, document_scope(doc))),
    ]
    pieces = api.make_part_drawings(doc, [], attente)[:MAX_PLANS]
    pages += [(f"plan-piece-{rang}", page) for rang, page in enumerate(pieces, start=1)]
    for nom, page in pages:
        show_page(page)
        attendre_les_vues(doc)
        rendre_la_page(page, dossier / f"{nom}.png")
    capturer_l_export_pdf(dossier, pages[0][1])


def capturer_l_export_pdf(dossier: Path, page: Any) -> None:
    """Panneau « Exporter en PDF » (maquette B), le plan de l'ensemble sélectionné avant le clic
    donc précoché (``panneau-export-pdf.png``)."""
    from freecad.menuiserie.gui.task_panels.drawing_export import ExportPdfTaskPanel

    panneau = ExportPdfTaskPanel(App.ActiveDocument, [page])
    Gui.Control.showDialog(panneau)
    volet = volet_des_taches(Gui.getMainWindow())
    volet.grab().save(str(dossier / "panneau-export-pdf.png"))
    panneau.reject()


def volet_des_taches(fenetre):
    """Volet « Tasks », une fois affiché. FreeCAD 1.1 le place dans un panneau superposé à la
    vue 3D, qui glisse depuis le bord de la fenêtre : on laisse l'animation se terminer."""
    from PySide import QtCore, QtGui

    boucle = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(ATTENTE_DU_VOLET_MS, boucle.quit)
    boucle.exec()
    return fenetre.findChild(QtGui.QDockWidget, "Tasks")


def fenetre_complete(fenetre, vue, devant=None):
    """Capture de la fenêtre où la zone OpenGL, que ``grab()`` laisse vide, est remplacée
    par un rendu de la vue 3D à la même taille ; ``devant`` (widget superposé à la vue 3D,
    comme le volet des tâches de FreeCAD 1.1) est redessiné par-dessus."""
    from PySide import QtCore, QtGui

    image = fenetre.grab()
    zone_3d = vue.graphicsView()
    origine = zone_3d.mapTo(fenetre, QtCore.QPoint(0, 0))
    with tempfile.TemporaryDirectory() as dossier:
        rendu = os.path.join(dossier, "vue.png")
        vue.saveImage(rendu, zone_3d.width(), zone_3d.height(), "Current")
        peintre = QtGui.QPainter(image)
        peintre.drawImage(origine, QtGui.QImage(rendu))
        if devant is not None:
            peintre.drawPixmap(devant.mapTo(fenetre, QtCore.QPoint(0, 0)), devant.grab())
        peintre.end()
    return image


def main() -> None:
    dossier = Path(os.environ.get("CAPTURES", "captures")).resolve()
    dossier.mkdir(parents=True, exist_ok=True)
    # Blocage (boîte modale, boucle sans fin) : traces Python de tous les fils écrites dans
    # ERREUR (affiché par le workflow) avant son délai de 900 s, puis sortie.
    blocage = (dossier / "ERREUR").open("w", encoding="utf-8")  # pylint: disable=consider-using-with
    faulthandler.dump_traceback_later(840, exit=True, file=blocage)
    durees = (dossier / "DUREES").open("w", encoding="utf-8")  # pylint: disable=consider-using-with
    debut = time.monotonic()

    def etape(action: Any, *arguments: Any) -> None:
        """``action`` jouée, sa durée notée dans DUREES (affiché par le workflow)."""
        avant = time.monotonic()
        action(*arguments)
        maintenant = time.monotonic()
        durees.write(
            f"{action.__name__} : {maintenant - avant:.0f} s ({maintenant - debut:.0f} s)\n"
        )
        durees.flush()

    try:
        Gui.activateWorkbench("MenuiserieWorkbench")
        with bibliotheque_de_captures():
            etape(construire)
            etape(capturer, dossier)
            try:  # avant « Fermer le caisson », qui ouvre son propre document
                etape(capturer_les_plans, dossier)
            except Exception:  # les captures de l'interface restent utiles sans les plans
                (dossier / "ERREUR-PLANS").write_text(traceback.format_exc(), encoding="utf-8")
            etape(capturer_fermer_le_caisson, dossier)
            etape(capturer_reparer_les_assemblages, dossier)
            etape(capturer_percer_et_decouper, dossier)
            etape(capturer_empreinte, dossier)
            etape(capturer_contour, dossier)
            try:
                etape(capturer_verifier_l_assemblage, dossier)
            except Exception:  # la capture du gros plan reste utile sans le tableau
                trace = traceback.format_exc()
                (dossier / "ERREUR-VERIFICATION").write_text(trace, encoding="utf-8")
            etape(construire_gros_plan)
            etape(capturer_gros_plan, dossier)
        (dossier / "OK").write_text("OK\n", encoding="utf-8")
    except Exception:
        (dossier / "ERREUR").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        # Sortie immédiate : fermer la fenêtre demanderait d'enregistrer le document.
        os._exit(0)


main()
