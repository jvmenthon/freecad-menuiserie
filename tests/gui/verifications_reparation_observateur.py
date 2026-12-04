# SPDX-License-Identifier: LGPL-2.1-or-later
"""Observateur qui propose de réparer les assemblages (ADR 0074, lot RA-e) : contrôle à
l'activation de l'atelier (retour de Part ou de Sketcher), report pendant un panneau ou une
édition, refus mémorisé par dessin, rien après annuler ou rétablir, compensation seule d'une pièce
sans assemblage, référence absente initialisée au contrôle, demande d'un document inactif reprise
à son activation, refus gardés à travers les activations et vidés à la fermeture du document.

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran).
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import api
from freecad.menuiserie.features.drawn_reference import reference_state
from freecad.menuiserie.features.joint_repair_check import modified_parts
from tests.gui.aides_reparation import (
    LARGEUR,
    actions,
    attendre,
    caisson_allonge,
    laisser_passer,
    observateur,
    panneau,
    texte,
    x_de,
)
from tests.gui.verifications_panneau import (
    annuler,
    avec_document,
    ecarts,
    nouveau_document,
    valider,
)
from tests.integration.aides_reparation import SPAN, build_caisson
from tests.integration.test_reference_encombrement import redraw

ATELIER = "MenuiserieWorkbench"
AUTRE = "PartWorkbench"
ENTREE = "Réparer les assemblages"
INITIALISATION = "Initialiser les références"
REFERENCE = ("DrawnBounds", "SourceBounds", "SourceBoundsAxes")


def _dans_un_autre_atelier(doc: Any, modifier: Callable[[], None]) -> None:
    """``modifier`` joué dans l'atelier Part (aucun observateur de l'atelier), comme l'édition
    d'une esquisse dans Sketcher."""
    Gui.activateWorkbench(AUTRE)
    modifier()
    laisser_passer(100)


def _retour(doc: Any) -> list[str]:
    caisson = build_caisson(doc, shaped="T")
    doc.clearUndos()
    Gui.activateWorkbench(AUTRE)
    problemes = ecarts(
        "observateur retiré hors de l'atelier", Gui.getWorkbench(ATELIER).repair_watch, None
    )
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, LARGEUR)
    laisser_passer(300)
    problemes += ecarts("rien proposé hors de l'atelier", panneau(), None)
    Gui.activateWorkbench(ATELIER)
    ouvert = attendre(lambda: panneau() is not None)
    problemes += ecarts("panneau proposé au retour dans l'atelier", ouvert, True)
    if panneau() is None:
        return problemes
    problemes += [
        *ecarts("pièce modifiée", "« T » : longueur" in texte(panneau(), "modifiedText_0"), True),
        *ecarts("actions", len(actions(panneau())), 3),
    ]
    annuler()
    laisser_passer(700)
    problemes += [
        *ecarts("annulé : rien d'écrit", doc.UndoNames, []),
        *ecarts("refus : pas reproposé", panneau(), None),
        *ecarts("refus mémorisé", observateur().refused_count, 1),
    ]
    # autre dessin : nouvelle proposition
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 20.0, LARGEUR)
    problemes += ecarts("autre dessin proposé", attendre(lambda: panneau() is not None), True)
    annuler()
    laisser_passer(700)
    # sortir de l'atelier puis y revenir (Sketcher, PartDesign) garde les refus : rien de reproposé
    Gui.activateWorkbench(AUTRE)
    Gui.activateWorkbench(ATELIER)
    laisser_passer(900)
    problemes += [
        *ecarts("refus gardés à travers les activations", observateur().refused_count, 2),
        *ecarts("rien reproposé au retour", panneau(), None),
    ]
    return problemes


def verifier_observateur_retour_dans_l_atelier() -> list[str]:
    """Retour dans l'atelier après une modification faite ailleurs : le panneau est proposé ; un
    refus n'est pas reproposé pour ce dessin mais l'est pour un autre ; sortir de l'atelier puis y
    revenir garde les refus."""
    return avec_document("VerifObservateurRetour", _retour)


def _compensation_seule(doc: Any) -> list[str]:
    caisson = build_caisson(doc, shaped="T", joints=False)
    doc.clearUndos()
    messages: list[str] = []
    ancien = App.Console.PrintWarning
    App.Console.PrintWarning = messages.append
    try:
        redraw(caisson.sketches["T"], -10.0, 0.0, SPAN, LARGEUR)  # allongée à gauche
        laisser_passer(700)
    finally:
        App.Console.PrintWarning = ancien
    return [
        *ecarts("aucun panneau", panneau(), None),
        *ecarts("pièce replacée : face de droite en place", x_de(caisson, "T"), 10.0),
        *ecarts("une entrée d'annulation", doc.UndoNames, [ENTREE]),
        *ecarts(
            "dit dans la vue rapport", any("n'a pas d'assemblage" in m for m in messages), True
        ),
        *ecarts("plus rien à réparer", api.repair_joints().actions, ()),
    ]


def verifier_observateur_compensation_seule() -> list[str]:
    """Pièce modifiée sans assemblage : sa compensation est appliquée sans panneau et dite dans la
    vue rapport."""
    return avec_document("VerifObservateurSeule", _compensation_seule)


def _reference_absente(doc: Any) -> list[str]:
    caisson = build_caisson(doc, shaped="T")
    tablette = caisson.parts["T"]
    tablette.SourceBounds = []  # fichier ancien : pas encore de référence du dessin
    doc.clearUndos()
    observateur().request(doc.Name)
    laisser_passer(900)
    problemes = [
        *ecarts("référence initialisée sans panneau", panneau(), None),
        *ecarts("référence écrite", reference_state(tablette) is not None, True),
        *ecarts("une entrée d'annulation", doc.UndoNames, [INITIALISATION]),
    ]
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + 10.0, LARGEUR)  # le dessin change ensuite
    problemes += ecarts("dessin modifié proposé", attendre(lambda: panneau() is not None), True)
    return problemes


def verifier_observateur_reference_absente() -> list[str]:
    """Pièce sans référence (fichier ancien) : elle est initialisée au contrôle, sans panneau ;
    le dessin modifié ensuite est proposé."""
    return avec_document("VerifObservateurReference", _reference_absente)


def _ancien_fichier(dossier: str) -> Any:
    """Caisson enregistré sans les propriétés de référence (fichier d'avant l'ADR 0074), rouvert."""
    doc = nouveau_document("VerifObservateurAncien")
    build_caisson(doc, shaped="T")
    for obj in doc.Objects:
        for prop in REFERENCE:
            if prop in obj.PropertiesList:
                obj.removeProperty(prop)
    chemin = os.path.join(dossier, "ancien.FCStd")
    doc.saveAs(chemin)
    App.closeDocument(doc.Name)
    return App.openDocument(chemin)


def verifier_observateur_ancien_fichier_esquisse_editee() -> list[str]:
    """Fichier d'avant l'ADR 0074 : l'esquisse ouverte dans Sketcher puis refermée, la réparation
    est proposée dès la fin de l'édition (la référence est le dessin enregistré)."""
    with tempfile.TemporaryDirectory() as dossier:
        doc = _ancien_fichier(dossier)
        try:
            return _esquisse_editee(doc)
        finally:
            if Gui.Control.activeDialog():
                annuler()
            App.closeDocument(doc.Name)


def _esquisse_editee(doc: Any) -> list[str]:
    laisser_passer(300)
    problemes = ecarts("rien proposé à l'ouverture", panneau(), None)
    esquisse, vue = doc.getObject("ProfilT"), Gui.getDocument(doc.Name)
    vue.setEdit(esquisse.Name)
    if not attendre(lambda: vue.getInEdit() is not None):
        return [*problemes, "esquisse non ouverte en édition"]
    redraw(esquisse, 0.0, 0.0, SPAN + 10.0, LARGEUR)
    doc.recompute()
    vue.resetEdit()
    doc.recompute()  # comme Sketcher à la fermeture
    propose = attendre(lambda: panneau() is not None)
    problemes += ecarts("proposé à la fin de l'édition", propose, True)
    if panneau() is not None:
        modifiee = "« T » : longueur" in texte(panneau(), "modifiedText_0")
        problemes += ecarts("pièce modifiée", modifiee, True)
        annuler()
        laisser_passer(500)
    actif = Gui.Command.get("Menuiserie_RepairJoints").isActive()
    return [*problemes, *ecarts("commande active après « Annuler »", actif, True)]


def _document_inactif(doc: Any) -> list[str]:
    autre = nouveau_document("VerifObservateurInactif")  # devient le document actif
    try:
        caisson_allonge(doc)  # modifié pendant qu'il n'est pas actif
        laisser_passer(900)
        problemes = ecarts("rien proposé pour un document inactif", panneau(), None)
        App.setActiveDocument(doc.Name)
        problemes += ecarts(
            "proposé quand il redevient actif", attendre(lambda: panneau() is not None), True
        )
        return problemes
    finally:
        if Gui.Control.activeDialog():
            annuler()
        App.closeDocument(autre.Name)


def verifier_observateur_document_inactif() -> list[str]:
    """La demande d'un document qui n'est pas actif est gardée et reprise à son activation."""
    return avec_document("VerifObservateurAutre", _document_inactif)


def _annuler_retablir(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    attendre(lambda: panneau() is not None)
    annuler()  # le dessin est refusé : on le répare par l'api
    api.repair_joints(apply=True)
    laisser_passer(300)
    problemes = ecarts("réparé", x_de(caisson, "D"), 350.0)
    doc.undo()  # le dessin est de nouveau modifié
    laisser_passer(1000)
    problemes += [
        *ecarts("annuler : joue revenue", x_de(caisson, "D"), 340.0),
        *ecarts("annuler : aucune proposition", panneau(), None),
    ]
    doc.redo()
    laisser_passer(1000)
    problemes += [
        *ecarts("rétablir : joue déplacée", x_de(caisson, "D"), 350.0),
        *ecarts("rétablir : aucune proposition", panneau(), None),
    ]
    return problemes


def verifier_observateur_annuler_retablir() -> list[str]:
    """Rien n'est proposé après annuler ni après rétablir, même si le dessin est de nouveau
    modifié."""
    return avec_document("VerifObservateurAnnuler", _annuler_retablir)


def _refus_et_fermeture(doc: Any) -> list[str]:
    caisson_allonge(doc)
    observateur().refuse(modified_parts(doc.Objects))
    avant = observateur().refused_count
    nom = doc.Name
    App.closeDocument(nom)
    return [
        *ecarts("refus mémorisé", avant, 1),
        *ecarts("mémoire vidée à la fermeture", observateur().refused_count, 0),
    ]


def verifier_observateur_document_ferme() -> list[str]:
    """Fermer le document vide la mémoire de ses refus."""
    doc = App.newDocument("VerifObservateurFerme")
    doc.UndoMode = 1
    try:
        return _refus_et_fermeture(doc)
    finally:
        if "VerifObservateurFerme" in App.listDocuments():
            App.closeDocument("VerifObservateurFerme")


def _pieces_a_recalculer(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    piece = caisson.parts["T"]
    avant = [p.Name for p in modified_parts(doc.Objects)]
    piece.touch()
    ignoree = [p.Name for p in modified_parts(doc.Objects)]
    apres = [p.Name for p in modified_parts(doc.Objects, settled_only=False)]
    doc.recompute()
    return [
        *ecarts("pièce modifiée vue", avant, [piece.Name]),
        *ecarts("pièce à recalculer ignorée", ignoree, []),
        *ecarts("sauf pour la mémoire des annulations", apres, [piece.Name]),
        *ecarts(
            "revue après recalcul", [p.Name for p in modified_parts(doc.Objects)], [piece.Name]
        ),
    ]


def verifier_observateur_pieces_a_recalculer() -> list[str]:
    """Une pièce encore à recalculer n'est pas contrôlée jusqu'au recalcul suivant."""
    return avec_document("VerifObservateurTouche", _pieces_a_recalculer)


def _report_pendant_un_panneau(doc: Any) -> list[str]:
    caisson_allonge(doc)
    attendre(lambda: panneau() is not None)  # proposé à la modification
    problemes = ecarts("panneau ouvert", panneau() is not None, True)
    observateur().request(doc.Name)
    laisser_passer(900)
    problemes += ecarts("un seul panneau, une seule transaction", doc.UndoNames, [ENTREE])
    valider()
    laisser_passer(700)
    return [
        *problemes,
        *ecarts("réparé par « OK »", doc.UndoNames, [ENTREE]),
        *ecarts("aucune nouvelle proposition", panneau(), None),
    ]


def verifier_observateur_report_pendant_un_panneau() -> list[str]:
    """Demande reportée tant qu'un panneau est ouvert ; rien de reproposé une fois réparé."""
    return avec_document("VerifObservateurReport", _report_pendant_un_panneau)


VERIFICATIONS_REPARATION_OBSERVATEUR = (
    verifier_observateur_retour_dans_l_atelier,
    verifier_observateur_compensation_seule,
    verifier_observateur_reference_absente,
    verifier_observateur_ancien_fichier_esquisse_editee,
    verifier_observateur_document_inactif,
    verifier_observateur_annuler_retablir,
    verifier_observateur_document_ferme,
    verifier_observateur_pieces_a_recalculer,
    verifier_observateur_report_pendant_un_panneau,
)
