# SPDX-License-Identifier: LGPL-2.1-or-later
"""Choisir les corrections à appliquer dans « Réparer les assemblages » (jv, 2026-12-02, maquette
B : une case par action). Toutes les cases cochées à l'ouverture ; une action décochée disparaît
de l'aperçu, reste listée, et ce qu'elle devait réparer s'affiche parmi les conflits ; « OK »
n'écrit que les actions cochées.

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran).
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import api
from tests.gui.aides_reparation import (
    actions,
    bouton_ok_actif,
    caisson_allonge,
    cases,
    cocher,
    conflits,
    longueur_de,
    ouvrir,
    x_de,
)
from tests.gui.verifications_panneau import avec_document, ecarts, valider

MM = App.Units.Quantity(10, App.Units.Length).UserString  # « 10.00 mm » selon la langue
DESSUS = f"Allonger « S » de {MM}."


def _choisir(doc: Any) -> list[str]:
    caisson = caisson_allonge(doc)
    form = ouvrir()
    if form is None:
        return ["panneau non ouvert par la commande"]
    rang = actions(form).index(DESSUS)
    problemes = [
        *ecarts("toutes cochées à l'ouverture", cases(form), [True, True, True]),
        *ecarts("aperçu : dessus allongé", longueur_de(caisson, "S"), 330.0),
    ]
    cocher(form, rang, False)
    problemes += [
        *ecarts("action décochée encore listée", actions(form)[rang], DESSUS),
        *ecarts("case décochée", cases(form)[rang], False),
        *ecarts("aperçu : dessus non allongé", longueur_de(caisson, "S"), 320.0),
        *ecarts("aperçu : joue toujours déplacée", x_de(caisson, "D"), 350.0),
        *ecarts(
            "assemblage défait en conflit", any(": D S »" in c[0] for c in conflits(form)), True
        ),
        *ecarts("« OK » actif", bouton_ok_actif(), True),
    ]
    cocher(form, rang, True)
    problemes += ecarts("recochée : dessus allongé", longueur_de(caisson, "S"), 330.0)
    cocher(form, rang, False)
    valider()
    return [
        *problemes,
        *ecarts("panneau fermé", Gui.Control.activeDialog(), False),
        *ecarts("une seule entrée d'annulation", doc.UndoNames, ["Réparer les assemblages"]),
        *ecarts("dessus laissé", longueur_de(caisson, "S"), 320.0),
        *ecarts("fond allongé", longueur_de(caisson, "F"), 330.0),
        *ecarts("joue droite déplacée", x_de(caisson, "D"), 350.0),
        *ecarts("dessin accepté : rien à reproposer", api.repair_joints().actions, ()),
    ]


def verifier_reparation_choix_des_actions() -> list[str]:
    """Une case par action : décocher l'allongement du dessus le retire de l'aperçu et le signale
    en conflit ; « OK » n'écrit que les actions cochées."""
    return avec_document("VerifReparerChoix", _choisir)


VERIFICATIONS_REPARATION_CHOIX = (verifier_reparation_choix_des_actions,)
