# SPDX-License-Identifier: LGPL-2.1-or-later
"""Formulaires du panneau d'assemblage des faux tenons, biscuits, rainure-languette et feuillure
(audit des tests d'assemblage, lot 5).

Liste des tailles du commerce, taille personnalisée, champs masqués pour le biscuit, cases
« Filante » de la rainure et de la feuillure, profondeur de feuillure. Module importé par
``verifier_atelier.py`` (lancé par FreeCAD hors écran) : chaque vérification renvoie la liste de
ses problèmes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCAD as App

from freecad.menuiserie import api
from tests.gui.verifications_assemblages import assembler, cadre, usinee_de
from tests.gui.verifications_panneau import annuler, ecarts, nouveau_document, saisir
from tests.gui.verifications_panneau_assemblage import panneau, valeur, widget

FAUX_TENONS = "Menuiserie_LooseTenon"
BISCUITS = "Menuiserie_Biscuit"
RAINURE = "Menuiserie_TongueGroove"
FEUILLURE = "Menuiserie_Rabbet"
TAILLES_FAUX_TENONS = [
    "Automatique : 6 x 40 mm",
    "4 x 20 mm",
    "5 x 30 mm",
    "6 x 40 mm",
    "8 x 40 mm",
    "8 x 50 mm",
    "10 x 50 mm",
]
TAILLES_BISCUITS = [
    "Automatique : Lamelle n° 20 (56 x 23 mm)",
    "Lamelle n° 0 (47 x 15 mm)",
    "Lamelle n° 10 (53 x 19 mm)",
    "Lamelle n° 20 (56 x 23 mm)",
]
CHAMPS_PERSONNALISES = ("Thickness", "Along", "TotalDepth")

Widget = Any


def libelles(combo: Widget) -> list[str]:
    return [str(combo.itemText(i)) for i in range(combo.count())]


def choisir(combo: Widget, identifiant: str) -> None:
    """Choisit l'entrée de données ``identifiant`` comme le ferait un clic dans la liste."""
    combo.setCurrentIndex(combo.findData(identifiant))


def masques(form: Widget, noms: tuple[str, ...]) -> list[bool]:
    """Pour chaque champ de ``noms`` : vrai s'il est masqué par le panneau."""
    return [widget(form, nom).isHidden() for nom in noms]


# --- Faux tenons --------------------------------------------------------------------------


def verifier_taille_standard_du_faux_tenon() -> list[str]:
    """Liste des six tailles du commerce plus « Automatique » (qui nomme la taille retenue) ;
    le choix d'une taille est écrit dans l'assemblage."""
    with cadre("VerifPanneauFauxTenon") as (doc, pieces):
        joint = assembler(doc, pieces["M1"], pieces["T1"], commande=FAUX_TENONS, ok=False)
        form = panneau()
        if joint is None or form is None:
            return ["faux tenons non créés ou panneau non ouvert"]
        taille = widget(form, "Size")
        problemes = [
            *ecarts("titre", form.windowTitle(), "Nouvel assemblage : Faux tenons"),
            *ecarts("tailles", libelles(taille), TAILLES_FAUX_TENONS),
            *ecarts("taille automatique", joint.Size, "auto"),
            *ecarts("taille visible", taille.isHidden(), False),
            *ecarts("taille personnalisée décochée", widget(form, "CustomSize").isChecked(), False),
            *ecarts(
                "champs personnalisés masqués", masques(form, CHAMPS_PERSONNALISES), [True] * 3
            ),
        ]
        choisir(taille, "8x40")
        problemes += [
            *ecarts("taille choisie", joint.Size, "8x40"),
            *ecarts("taille affichée", taille.currentText(), "8 x 40 mm"),
        ]
        choisir(taille, "auto")
        problemes += ecarts("retour à l'automatique", joint.Size, "auto")
        annuler()
        return problemes


def verifier_taille_personnalisee_du_faux_tenon() -> list[str]:
    """La case « taille personnalisée » masque la liste des tailles et montre les trois cotes ;
    les cotes saisies sont écrites dans l'assemblage."""
    with cadre("VerifPanneauTaillePerso") as (doc, pieces):
        joint = assembler(doc, pieces["M1"], pieces["T1"], commande=FAUX_TENONS, ok=False)
        form = panneau()
        if joint is None or form is None:
            return ["faux tenons non créés ou panneau non ouvert"]
        widget(form, "CustomSize").setChecked(True)
        problemes = [
            *ecarts("personnalisée", joint.CustomSize, True),
            *ecarts("liste masquée", widget(form, "Size").isHidden(), True),
            *ecarts("cotes visibles", masques(form, CHAMPS_PERSONNALISES), [False] * 3),
        ]
        for nom, valeur_saisie in zip(CHAMPS_PERSONNALISES, (5.0, 20.0, 30.0), strict=True):
            widget(form, f"{nom}Auto").setChecked(False)
            saisir(widget(form, nom), valeur_saisie)
        problemes += [
            *ecarts("épaisseur", joint.Thickness.Value, 5.0),
            *ecarts("longueur", joint.Along.Value, 20.0),
            *ecarts("pénétration", joint.TotalDepth.Value, 30.0),
        ]
        widget(form, "CustomSize").setChecked(False)
        problemes += [
            *ecarts("liste de nouveau visible", widget(form, "Size").isHidden(), False),
            *ecarts("cotes de nouveau masquées", masques(form, CHAMPS_PERSONNALISES), [True] * 3),
        ]
        annuler()
        return problemes


# --- Biscuits -----------------------------------------------------------------------------


def verifier_formulaire_du_biscuit() -> list[str]:
    """Le biscuit n'a que les trois lamelles du commerce : ni case « personnalisée » ni cotes
    saisies (champs masqués) ; le choix d'une lamelle est écrit dans l'assemblage."""
    with cadre("VerifPanneauBiscuit") as (doc, pieces):
        joint = assembler(doc, pieces["M1"], pieces["T1"], commande=BISCUITS, ok=False)
        form = panneau()
        if joint is None or form is None:
            return ["biscuits non créés ou panneau non ouvert"]
        taille = widget(form, "Size")
        problemes = [
            *ecarts("titre", form.windowTitle(), "Nouvel assemblage : Biscuits"),
            *ecarts("lamelles", libelles(taille), TAILLES_BISCUITS),
            *ecarts("case personnalisée masquée", widget(form, "CustomSize").isHidden(), True),
            *ecarts("cotes masquées", masques(form, CHAMPS_PERSONNALISES), [True] * 3),
            *ecarts("entraxe visible", widget(form, "MaxSpacing").isHidden(), False),
            *ecarts("jeu visible", valeur(widget(form, "HoleClearance")), 1.0),
        ]
        choisir(taille, "10")
        problemes += [
            *ecarts("lamelle choisie", joint.Size, "10"),
            *ecarts("lamelle affichée", taille.currentText(), "Lamelle n° 10 (53 x 19 mm)"),
        ]
        annuler()
        return problemes


# --- Rainure-languette et feuillure ---------------------------------------------------------


def planches(doc: Any, longueur_invitee: float) -> tuple[Any, Any]:
    """Deux planches chant contre chant : hôte de 1000 mm, invitée de ``longueur_invitee``."""
    hote = api.make_wood_part(1000.0, 100.0, 22.0, "chene", mark="H", doc=doc)
    invitee = api.make_wood_part(longueur_invitee, 100.0, 22.0, "chene", mark="I", doc=doc)
    hote.Label, invitee.Label = "H", "I"
    invitee.Placement = App.Placement(App.Vector(0, 100, 0), App.Rotation())
    doc.recompute()
    return hote, invitee


def verifier_formulaire_de_la_rainure() -> list[str]:
    """Champs de la rainure-languette, valeurs par défaut ; la case « filante » prolonge la
    rainure sur toute la longueur de l'hôte ou la limite à la languette."""
    doc = nouveau_document("VerifPanneauRainure")
    try:
        hote, invitee = planches(doc, 600.0)
        joint = assembler(doc, hote, invitee, commande=RAINURE, ok=False)
        form = panneau()
        if joint is None or form is None:
            return ["rainure non créée ou panneau non ouvert"]
        epaisseur = widget(form, "TongueThickness")
        problemes = [
            *ecarts("titre", form.windowTitle(), "Nouvel assemblage : Rainure-languette"),
            *ecarts("épaisseur auto", widget(form, "TongueThicknessAuto").isChecked(), True),
            *ecarts("épaisseur effective", valeur(epaisseur), 7.0),
            *ecarts("longueur de languette", valeur(widget(form, "TongueLength")), 10.0),
            *ecarts("jeu de rainure", valeur(widget(form, "GrooveClearance")), 1.0),
            *ecarts("décalage", valeur(widget(form, "ThicknessOffset")), 0.0),
            *ecarts("rainure filante", widget(form, "ThroughGroove").isChecked(), True),
            *ecarts(
                "référence en biais masquée", widget(form, "ObliqueReference").isHidden(), True
            ),
            *ecarts(
                "filante : volume",
                round(usinee_de(hote).Shape.Volume),
                1000 * 100 * 22 - 1000 * 11 * 7,
            ),
        ]
        widget(form, "ThroughGroove").setChecked(False)
        problemes += [
            *ecarts("rainure arrêtée", joint.ThroughGroove, False),
            *ecarts(
                "arrêtée : volume",
                round(usinee_de(hote).Shape.Volume),
                1000 * 100 * 22 - 600 * 11 * 7,
            ),
        ]
        widget(form, "ThroughGroove").setChecked(True)
        saisir(widget(form, "TongueLength"), 15.0)
        saisir(widget(form, "GrooveClearance"), 2.0)
        problemes += [
            *ecarts("longueur écrite", joint.TongueLength.Value, 15.0),
            *ecarts("jeu écrit", joint.GrooveClearance.Value, 2.0),
            *ecarts("volume", round(usinee_de(hote).Shape.Volume), 1000 * 100 * 22 - 1000 * 17 * 7),
        ]
        annuler()
        return problemes
    finally:
        _fermer(doc)


def verifier_formulaire_de_la_feuillure() -> list[str]:
    """Champs de la feuillure : case « filante » (``Through``) et profondeur (``Depth``, « Auto »
    par défaut)."""
    doc = nouveau_document("VerifPanneauFeuillure")
    try:
        joue = api.make_wood_part(600.0, 300.0, 18.0, "chene", mark="J", doc=doc)
        fond = api.make_wood_part(200.0, 400.0, 6.0, "chene", mark="F", doc=doc)
        joue.Label, fond.Label = "J", "F"
        fond.Placement = App.Placement(App.Vector(100, 290, 0), App.Rotation())
        doc.recompute()
        joint = assembler(doc, joue, fond, commande=FEUILLURE, ok=False)
        form = panneau()
        if joint is None or form is None:
            return ["feuillure non créée ou panneau non ouvert"]
        problemes = [
            *ecarts("titre", form.windowTitle(), "Nouvel assemblage : Feuillure"),
            *ecarts("filante", widget(form, "Through").isChecked(), True),
            *ecarts("profondeur auto", widget(form, "DepthAuto").isChecked(), True),
            *ecarts("profondeur inactive", widget(form, "Depth").isEnabled(), False),
            *ecarts(
                "filante : volume",
                round(usinee_de(joue).Shape.Volume),
                600 * 300 * 18 - 600 * 10 * 6,
            ),
        ]
        widget(form, "Through").setChecked(False)
        problemes += [
            *ecarts("feuillure arrêtée", joint.Through, False),
            *ecarts(
                "arrêtée : volume",
                round(usinee_de(joue).Shape.Volume),
                600 * 300 * 18 - 200 * 10 * 6,
            ),
        ]
        widget(form, "DepthAuto").setChecked(False)
        widget(form, "Depth").setEnabled(True)
        saisir(widget(form, "Depth"), 12.0)
        problemes += [
            *ecarts("profondeur saisie", joint.Depth.Value, 12.0),
            *ecarts("profondeur active", widget(form, "Depth").isEnabled(), True),
        ]
        widget(form, "DepthAuto").setChecked(True)
        problemes += ecarts("retour à l'automatique", joint.Depth.Value, 0.0)
        annuler()
        return problemes
    finally:
        _fermer(doc)


def _fermer(doc: Any) -> None:
    import FreeCADGui as Gui

    if Gui.Control.activeDialog():
        annuler()
    Gui.Selection.clearSelection()
    App.closeDocument(doc.Name)


VERIFICATIONS_PANNEAU_ASSEMBLAGE_FORMULAIRES: tuple[Callable[[], list[str]], ...] = (
    verifier_taille_standard_du_faux_tenon,
    verifier_taille_personnalisee_du_faux_tenon,
    verifier_formulaire_du_biscuit,
    verifier_formulaire_de_la_rainure,
    verifier_formulaire_de_la_feuillure,
)
