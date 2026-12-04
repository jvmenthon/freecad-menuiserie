# SPDX-License-Identifier: LGPL-2.1-or-later
"""« Réparer les assemblages » dans l'interface (ADR 0074, lot RA-e, maquette A) : commande et
icône, panneau (pièce modifiée, actions, règle à choisir sans bouton coché, conflits et solutions),
« OK », « Laisser en l'état » et « Annuler », aperçu en direct dans la transaction du panneau.

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran). L'observateur qui
propose la réparation est vérifié dans ``verifications_reparation_observateur.py``.
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import api, icon_path
from tests.gui.aides_reparation import (
    COMMANDE,
    LARGEUR,
    actions,
    attendre,
    bouton_ok_actif,
    caisson_allonge,
    caisson_epaissi,
    conflits,
    enfant,
    invalides,
    laisser_passer,
    liste,
    longueur_de,
    observateur,
    ouvrir,
    panneau,
    radios,
    texte,
    x_de,
)
from tests.gui.verifications_panneau import (
    annuler,
    avec_document,
    ecarts,
    emplacements,
    emplacements_attendus,
    valider,
)
from tests.integration.aides_reparation import SPAN, Caisson
from tests.integration.test_reference_encombrement import redraw

ENTREE = "Réparer les assemblages"
MM = App.Units.Quantity(10, App.Units.Length).UserString  # « 10.00 mm » selon la langue


def verifier_reparation_commande() -> list[str]:
    """Libellé, infobulle avec son prérequis, icône, barre d'outils et menu des assemblages ;
    grisée sans document, sans pièce modifiée et avec un panneau ouvert, active dès qu'un dessin a
    changé."""
    infos = Gui.Command.get(COMMANDE).getInfo()
    problemes = [
        *ecarts("libellé", infos["menuText"], ENTREE),
        *ecarts("icône", infos["pixmap"], icon_path("Menuiserie_RepairJoints.svg")),
        *ecarts(
            "prérequis dans l'infobulle", "Prérequis : une pièce en bois" in infos["toolTip"], True
        ),
        *ecarts(  # menus recréés à chaque activation de l'atelier : sans doublons
            "emplacements", sorted(set(emplacements(COMMANDE))), emplacements_attendus(COMMANDE)
        ),
        *ecarts("grisée sans document", Gui.Command.get(COMMANDE).isActive(), False),
    ]

    def avec_dessin(doc: Any) -> list[str]:
        caisson_allonge(doc)
        return ecarts("active : un dessin a changé", Gui.Command.get(COMMANDE).isActive(), True)

    def sans_dessin(doc: Any) -> list[str]:
        from tests.integration.aides_reparation import build_caisson

        build_caisson(doc, shaped="T")
        return ecarts("grisée : rien à réparer", Gui.Command.get(COMMANDE).isActive(), False)

    return [
        *problemes,
        *avec_document("VerifReparerSans", sans_dessin),
        *avec_document("VerifReparerAvec", avec_dessin),
    ]


def _panneau_simple(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    problemes = [
        *ecarts(
            "pièce modifiée", texte(form, "modifiedText_0"), f"« T » : longueur +{MM} (côté droit)"
        ),
        *ecarts("aucune copie", texte(form, "modifiedCopies_0"), ""),
        *ecarts("règle non demandée", radios(form), {k: (False, False) for k in radios(form)}),
        *ecarts(
            "actions",
            actions(form),
            [
                f"Déplacer « D » de {MM} (+X).",
                f"Allonger « S » de {MM}.",
                f"Allonger « F » de {MM}.",
            ],
        ),
        *ecarts("aucun conflit", conflits(form), []),
        *ecarts("« OK » actif", bouton_ok_actif(), True),
        # aperçu en direct, dans la transaction du panneau
        *ecarts("aperçu : joue droite déplacée", x_de(caisson, "D"), 350.0),
        *ecarts("aperçu : dessus allongé", longueur_de(caisson, "S"), 330.0),
        *ecarts("aperçu : une transaction ouverte", App.getActiveTransaction() is not None, True),
    ]
    valider()
    return [
        *problemes,
        *ecarts("panneau fermé", Gui.Control.activeDialog(), False),
        *ecarts("une seule entrée d'annulation", doc.UndoNames, [ENTREE]),
        *ecarts("aucune transaction ouverte", App.getActiveTransaction(), None),
        *ecarts("joue droite déplacée", x_de(caisson, "D"), 350.0),
        *ecarts("fond allongé", longueur_de(caisson, "F"), 330.0),
        *ecarts("plus rien à réparer", api.repair_joints().actions, ()),
        *ecarts("objets valides et à jour", invalides(doc), []),
    ]


def verifier_reparation_panneau() -> list[str]:
    """Tablette allongée à droite : pièce modifiée, actions, aucun conflit, aperçu écrit dans la
    transaction du panneau ; « OK » : une entrée d'annulation, plus rien à réparer."""
    return avec_document("VerifReparerPanneau", _panneau_simple)


def _regle_a_choisir(doc: Any) -> list[str]:
    caisson = caisson_epaissi(doc)
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    problemes = [
        *ecarts(
            "boutons radio affichés, aucun coché",
            radios(form),
            {"keepOutside": (True, False), "keepInside": (True, False)},
        ),
        *ecarts("« OK » inactif", bouton_ok_actif(), False),
        *ecarts("aide", "tenue des deux côtés" in texte(form, "repairHint"), True),
        *ecarts("aucune action sans règle", actions(form), []),
        *ecarts(
            "rien d'écrit sans règle",
            (x_de(caisson, "D"), longueur_de(caisson, "S")),
            (340.0, 320.0),
        ),
    ]
    valider()  # « OK » inactif : le panneau reste ouvert
    problemes += ecarts("« OK » refusé, panneau ouvert", bool(Gui.Control.activeDialog()), True)
    enfant(form, "keepOutside").click()
    problemes += [
        *ecarts("extérieur coché", radios(form)["keepOutside"], (True, True)),
        *ecarts("extérieur : « OK » actif", bouton_ok_actif(), True),
        *ecarts("extérieur : dessus raccourci", longueur_de(caisson, "S"), 312.0),
        *ecarts("extérieur : joue droite en place", x_de(caisson, "D"), 340.0),
        *ecarts("extérieur : aide masquée", texte(form, "repairHint"), ""),
    ]
    enfant(form, "keepInside").click()
    problemes += [
        *ecarts(
            "intérieur coché seul",
            radios(form),
            {"keepOutside": (True, False), "keepInside": (True, True)},
        ),
        *ecarts(
            "intérieur : aperçu refait de zéro, dessus à sa cote", longueur_de(caisson, "S"), 320.0
        ),
        *ecarts("intérieur : joue droite déplacée", x_de(caisson, "D"), 348.0),
    ]
    valider()
    return [
        *problemes,
        *ecarts("panneau fermé", Gui.Control.activeDialog(), False),
        *ecarts("une seule entrée d'annulation", doc.UndoNames, [ENTREE]),
        *ecarts("joue droite déplacée", x_de(caisson, "D"), 348.0),
        *ecarts("objets valides et à jour", invalides(doc), []),
    ]


def verifier_reparation_regle_a_choisir() -> list[str]:
    """Joue épaissie (pièces tenues des deux côtés) : deux boutons radio sans coche, « OK »
    inactif tant que la règle n'est pas choisie, aperçu refait à chaque règle cliquée."""
    return avec_document("VerifReparerRegle", _regle_a_choisir)


def _annuler(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    annuler()
    return [
        *ecarts("panneau fermé", Gui.Control.activeDialog(), False),
        *ecarts("rien d'écrit : joue", x_de(caisson, "D"), 340.0),
        *ecarts("rien d'écrit : dessus", longueur_de(caisson, "S"), 320.0),
        *ecarts("aucune entrée d'annulation", doc.UndoNames, []),
        *ecarts("aucune transaction ouverte", App.getActiveTransaction(), None),
        *ecarts("dessin à nouveau réparable", bool(api.repair_joints().actions), True),
        *ecarts("refus mémorisé", Gui.activeWorkbench().repair_watch.refused_count, 1),
    ]


def verifier_reparation_annuler() -> list[str]:
    """« Annuler » : rien n'est écrit, aucune entrée d'annulation, le dessin refusé est mémorisé."""
    return avec_document("VerifReparerAnnuler", _annuler)


def _laisser_en_l_etat(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    bouton = enfant(form, "acceptDrawingButton")
    problemes = ecarts("bouton « Laisser en l'état »", bouton.text(), "Laisser en l'état")
    bouton.click()
    return [
        *problemes,
        *ecarts("panneau fermé", Gui.Control.activeDialog(), False),
        *ecarts("entrée « Accepter le dessin »", doc.UndoNames, ["Accepter le dessin"]),
        *ecarts("rien déplacé : joue", x_de(caisson, "D"), 340.0),
        *ecarts("rien déplacé : dessus", longueur_de(caisson, "S"), 320.0),
        *ecarts("dessin accepté : plus rien à réparer", api.repair_joints().actions, ()),
        *ecarts("aucune transaction ouverte", App.getActiveTransaction(), None),
    ]


def verifier_reparation_laisser_en_l_etat() -> list[str]:
    """« Laisser en l'état » : le dessin est accepté sans rien déplacer, transaction « Accepter le
    dessin »."""
    return avec_document("VerifReparerLaisser", _laisser_en_l_etat)


def _ligne_de(form: Any, etiquette: str) -> int:
    """Rang du conflit dont la raison cite « ``etiquette`` » (-1 s'il n'y en a pas)."""
    for rang, (raison, _solutions, _choix) in enumerate(conflits(form)):
        if f"« {etiquette} »" in raison:
            return rang
    return -1


def _conflits(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc, shaped="TS")
    caisson.parts["D"].setExpression("Placement.Base.x", "340")
    doc.recompute()
    doc.clearUndos()
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    rang = _ligne_de(form, "D")
    if rang < 0:
        return [f"conflit de « D » absent : {conflits(form)}"]
    autre = _ligne_de(form, "S")
    problemes = [
        *ecarts(
            "conflit de « D » : raison et solutions",
            conflits(form)[rang][1:],
            (["Laisser défait", "Retirer l'expression"], "Laisser défait"),
        ),
        *ecarts(
            "conflit de « S » : solutions",
            conflits(form)[autre][1],
            ["Laisser défait", "Modifier son dessin"],
        ),
        *ecarts(
            "titre rouge", "color: #c0392b" in enfant(form, "conflictsTitle").styleSheet(), True
        ),
        *ecarts("joue gardée en place", x_de(caisson, "D"), 340.0),
    ]
    liste(form, rang).setCurrentIndex(1)  # « Retirer l'expression »
    problemes += [
        *ecarts("expression retirée à l'aperçu", caisson.parts["D"].ExpressionEngine, []),
        *ecarts("joue déplacée à l'aperçu", x_de(caisson, "D"), 350.0),
        *ecarts(
            "la solution choisie reste affichée", conflits(form)[rang][2], "Retirer l'expression"
        ),
    ]
    liste(form, rang).setCurrentIndex(0)  # retour : l'aperçu repart de zéro
    problemes += [
        *ecarts("retour : expression rétablie", len(caisson.parts["D"].ExpressionEngine), 1),
        *ecarts("retour : joue en place", x_de(caisson, "D"), 340.0),
    ]
    liste(form, rang).setCurrentIndex(1)
    valider()
    return [
        *problemes,
        *ecarts("une seule entrée d'annulation", doc.UndoNames, [ENTREE]),
        *ecarts("joue déplacée", x_de(caisson, "D"), 350.0),
        *ecarts("expression retirée", caisson.parts["D"].ExpressionEngine, []),
    ]


def verifier_reparation_conflits() -> list[str]:
    """Conflits en rouge avec leur liste de solutions (« Laisser défait » par défaut) ; « Retirer
    l'expression » choisie puis abandonnée : l'aperçu est refait de zéro ; « OK » l'écrit."""
    return avec_document("VerifReparerConflits", _conflits)


def _modifier_son_dessin(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc, shaped="TS")
    refus = observateur().refused_count
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    rang = _ligne_de(form, "S")
    if rang < 0:
        return [f"conflit de « S » absent : {conflits(form)}"]
    liste(form, rang).setCurrentIndex(1)  # « Modifier son dessin »
    fermee = attendre(lambda: not Gui.Control.activeDialog())
    laisser_passer(900)
    return [
        *ecarts("panneau fermé", fermee, True),
        *ecarts("rien d'écrit", doc.UndoNames, []),
        *ecarts("rien déplacé", x_de(caisson, "D"), 340.0),
        *ecarts(
            "pièce à modifier sélectionnée",
            [o.Name for o in Gui.Selection.getSelection()],
            [caisson.parts["S"].Name],
        ),
        *ecarts("aucune transaction ouverte", App.getActiveTransaction(), None),
        *ecarts("pas reproposé aussitôt (l'abandon de l'aperçu recalcule)", panneau(), None),
        *ecarts("dessin mémorisé comme vu", observateur().refused_count, refus + 1),
        *_dessin_corrige(caisson),
    ]


def _dessin_corrige(caisson: Caisson) -> list[str]:
    """Le dessin de « S » est modifié à son tour : la proposition revient avec les deux pièces
    (le dessin de « T », déjà vu, est réparé avec son groupe, spécification § 4.7)."""
    redraw(caisson.sketches["S"], 0.0, 0.0, SPAN + 10.0, LARGEUR)
    if not attendre(lambda: panneau() is not None):
        return ["proposition non revenue après la modification de « S »"]
    form = panneau()
    problemes = ecarts(
        "deux pièces modifiées proposées",
        bool(texte(form, "modifiedText_0") and texte(form, "modifiedText_1")),
        True,
    )
    annuler()
    return problemes


def verifier_reparation_modifier_son_dessin() -> list[str]:
    """« Modifier son dessin » : le panneau se ferme sans rien écrire et la pièce fautive est
    sélectionnée, sans que le panneau se rouvre aussitôt (le dessin est mémorisé comme vu)."""
    return avec_document("VerifReparerDessin", _modifier_son_dessin)


VERIFICATIONS_REPARATION = (
    verifier_reparation_commande,
    verifier_reparation_panneau,
    verifier_reparation_regle_a_choisir,
    verifier_reparation_annuler,
    verifier_reparation_laisser_en_l_etat,
    verifier_reparation_conflits,
    verifier_reparation_modifier_son_dessin,
)
