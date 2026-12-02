# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des vérifications d'interface de « Réparer les assemblages » (ADR 0074, lot RA-e) : le
caisson de référence de l'intégration (joues G et D, dessus S, tablette T, fond F), un dessin
modifié, et la lecture du panneau (textes, actions, conflits, boutons) par les noms d'objets Qt.

Module d'aide importé par ``verifications_reparation*.py`` (lancés par FreeCAD hors écran).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui

from tests.etat_objets import objet_casse
from tests.gui.verifications_panneau import formulaire_nomme
from tests.integration.aides_reparation import SPAN, Caisson, build_caisson
from tests.integration.test_reference_encombrement import redraw

COMMANDE = "Menuiserie_RepairJoints"
FORMULAIRE = "RepairJointsTaskPanel"
LARGEUR = 120.0
Widget = Any


def caisson_allonge(doc: Any, shaped: str = "T", de: float = 10.0) -> Caisson:
    """Caisson dont la tablette ``T`` (pièce en bois) a été allongée de ``de`` mm à droite dans
    son esquisse : les tenons tiennent encore, mais le dessin n'est plus celui des assemblages.
    Historique d'annulation vidé."""
    caisson = build_caisson(doc, shaped=shaped)
    doc.clearUndos()
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + de, LARGEUR)
    return caisson


def caisson_epaissi(doc: Any, epaisseur: float = 28.0) -> Caisson:
    """Caisson dont la joue ``G`` (pièce en bois) a été épaissie : une pièce est tenue des deux
    côtés (dessus, tablette et fond entre les joues), une règle est à choisir."""
    caisson = build_caisson(doc, shaped="G")
    doc.clearUndos()
    caisson.parts["G"].ProfileThickness = epaisseur
    doc.recompute()
    return caisson


def panneau() -> Widget:
    """Formulaire du panneau « Réparer les assemblages » ouvert (``None`` s'il n'y en a pas)."""
    return formulaire_nomme(FORMULAIRE)


def ouvrir() -> Widget:
    """Panneau ouvert par la commande, comme depuis la barre d'outils."""
    Gui.Command.get(COMMANDE).run()
    return panneau()


def enfant(form: Widget, nom: str) -> Widget:
    """Widget ``nom`` du formulaire, ``None`` s'il n'existe pas."""
    for widget in form.findChildren(QtGui.QWidget):
        if widget.objectName() == nom:
            return widget
    return None


def texte(form: Widget, nom: str) -> str:
    """Texte du libellé ``nom``, vide s'il est masqué."""
    label = enfant(form, nom)
    return "" if label is None or label.isHidden() else str(label.text())


def actions(form: Widget) -> list[str]:
    """Lignes de la liste des actions."""
    liste = enfant(form, "actionsList")
    return [liste.item(rang).text() for rang in range(liste.count())]


def cases(form: Widget) -> list[bool]:
    """Case de chaque action : cochée (action appliquée) ou non."""
    liste = enfant(form, "actionsList")
    return [liste.item(rang).checkState() == QtCore.Qt.Checked for rang in range(liste.count())]


def cocher(form: Widget, rang: int, cochee: bool) -> None:
    """Coche ou décoche l'action ``rang`` comme un clic, puis laisse l'aperçu se refaire (différé
    hors du signal de la liste)."""
    item = enfant(form, "actionsList").item(rang)
    item.setCheckState(QtCore.Qt.Checked if cochee else QtCore.Qt.Unchecked)
    del item  # la liste est vidée par l'aperçu : aucune enveloppe gardée
    laisser_passer(200)


def conflits(form: Widget) -> list[tuple[str, list[str], str]]:
    """Conflits affichés : (raison, solutions proposées, solution choisie)."""
    trouves = []
    rang = 0
    while (label := enfant(form, f"conflictText_{rang}")) is not None:
        if not label.isHidden():
            liste = enfant(form, f"conflictSolution_{rang}")
            choix = [liste.itemText(i) for i in range(liste.count())]
            trouves.append((str(label.text()), choix, str(liste.currentText())))
        rang += 1
    return trouves


def liste(form: Widget, rang: int) -> Widget:
    """Liste déroulante des solutions du conflit ``rang``."""
    return enfant(form, f"conflictSolution_{rang}")


def radios(form: Widget) -> dict[str, tuple[bool, bool]]:
    """Boutons radio de la règle : nom -> (affiché, coché)."""
    return {
        nom: (not enfant(form, nom).isHidden(), bool(enfant(form, nom).isChecked()))
        for nom in ("keepOutside", "keepInside")
    }


def bouton_ok_actif() -> bool:
    """Vrai si « OK » du panneau est actif."""
    from tests.gui.verifications_panneau_ensemble import bouton_ok

    bouton = bouton_ok()
    return bouton is not None and bool(bouton.isEnabled())


def attendre(condition: Callable[[], bool], delai_ms: int = 3000) -> bool:
    """Laisse tourner la boucle d'évènements jusqu'à ``condition`` (au plus ``delai_ms``)."""
    restant = delai_ms
    while not condition() and restant > 0:
        QtGui.QApplication.processEvents()
        QtCore.QThread.msleep(20)
        restant -= 20
    return bool(condition())


def laisser_passer(delai_ms: int = 700) -> None:
    """Boucle d'évènements tournée ``delai_ms`` : ce que l'observateur a différé est joué."""
    restant = delai_ms
    while restant > 0:
        QtGui.QApplication.processEvents()
        QtCore.QThread.msleep(20)
        restant -= 20


def observateur() -> Any:
    """Observateur des réparations de l'atelier actif."""
    return Gui.activeWorkbench().repair_watch


def x_de(caisson: Caisson, repere: str) -> float:
    """Position X de la pièce ``repere`` (mm)."""
    return round(float(caisson.parts[repere].Placement.Base.x), 3)


def longueur_de(caisson: Caisson, repere: str) -> float:
    """Longueur de la pièce ``repere`` (mm)."""
    return round(float(caisson.parts[repere].Length.Value), 3)


def invalides(doc: Any) -> list[str]:
    """Objets du document invalides ou encore à recalculer."""
    return [o.Name for o in doc.Objects if objet_casse(o) or "Touched" in o.State]


def documents_ouverts() -> list[str]:
    """Noms des documents ouverts."""
    return list(App.listDocuments())
