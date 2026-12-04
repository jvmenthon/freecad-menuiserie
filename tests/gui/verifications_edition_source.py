# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pièce en bois dont l'esquisse est ouverte dans Sketcher : elle garde sa forme, sans erreur,
tant que l'esquisse est en édition (dessin momentanément à plusieurs profils), puis se recalcule
à la fermeture ; une seule attente par document, retirée à la fin (pas d'observateur laissé en
place) ; une édition sans rapport ne retient rien ; annuler rend la forme d'avant."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
import Part

from freecad.menuiserie import api
from freecad.menuiserie.features import repeat
from freecad.menuiserie.gui.source_edit import waiting_documents
from tests.etat_objets import objet_casse
from tests.gui.aides_reparation import attendre, laisser_passer
from tests.gui.verifications_panneau import avec_document, ecarts, nouveau_document
from tests.integration.test_reference_encombrement import redraw, sketched

LARGEUR = 120.0
AVANT, APRES = 300.0, 500.0


def _longueur(part: Any) -> float:
    return float(round(part.Length.Value, 3))


def _invalide(obj: Any) -> bool:
    return objet_casse(obj) or "Touched" in obj.State


def _ouvrir(doc: Any, sketch: Any) -> bool:
    gui_doc = Gui.getDocument(doc.Name)
    gui_doc.setEdit(sketch.Name)
    return attendre(lambda: gui_doc.getInEdit() is not None)


def _fermer(doc: Any) -> None:
    Gui.getDocument(doc.Name).resetEdit()


def _deux_profils(doc: Any, sketch: Any) -> None:
    """Dessin allongé puis second profil : la source a momentanément deux profils."""
    redraw(sketch, 0.0, 0.0, APRES, LARGEUR)
    sketch.addGeometry(Part.Circle(App.Vector(800, 60, 0), App.Vector(0, 0, 1), 20), False)
    doc.recompute()


def _edition(doc: Any) -> list[str]:
    sketch, part = sketched(doc)
    rep = api.make_repeat([part], api.RepeatParams(count=1, step=200.0, axis=api.RepeatAxis.Y))
    doc.recompute()
    (copie,) = repeat.copies_of(rep)
    doc.openTransaction("Modifier l'esquisse")
    if not _ouvrir(doc, sketch):
        return ["esquisse non ouverte en édition"]
    _deux_profils(doc, sketch)
    problemes = [
        *ecarts("forme gardée pendant l'édition", _longueur(part), AVANT),
        *ecarts("copie gardée pendant l'édition", _longueur(copie), AVANT),
        *ecarts("pas d'erreur pendant l'édition", objet_casse(part), False),
        *ecarts("une seule attente pour la pièce et sa copie", waiting_documents(), (doc.Name,)),
    ]
    sketch.delGeometry(sketch.GeometryCount - 1)
    doc.recompute()
    _fermer(doc)
    doc.recompute()  # comme Sketcher à la fermeture, dans la transaction de l'édition
    doc.commitTransaction()
    recalculees = attendre(lambda: _longueur(part) == APRES and _longueur(copie) == APRES)
    laisser_passer(200)
    problemes += [
        *ecarts("pièce et copie recalculées à la fermeture", recalculees, True),
        *ecarts("pièce valide après la fermeture", _invalide(part), False),
        *ecarts("observateur retiré après la fermeture", waiting_documents(), ()),
    ]
    while "Modifier l'esquisse" in doc.UndoNames:  # réparation éventuelle, puis l'édition
        doc.undo()
    doc.recompute()
    return [*problemes, *ecarts("annuler rend la forme d'avant", _longueur(part), AVANT)]


def verifier_piece_attend_la_fermeture_de_l_esquisse() -> list[str]:
    """La pièce en bois (et sa copie) attend la fermeture de son esquisse pour se recalculer."""
    return avec_document("VerifEditionSource", _edition)


def _edition_sans_rapport(doc: Any) -> list[str]:
    sketch, part = sketched(doc)
    autre = doc.addObject("Sketcher::SketchObject", "Autre")
    redraw(autre, 0.0, 0.0, 50.0, 50.0)
    if not _ouvrir(doc, autre):
        return ["esquisse sans rapport non ouverte en édition"]
    redraw(sketch, 0.0, 0.0, APRES, LARGEUR)
    problemes = [
        *ecarts("recalculée tout de suite (édition sans rapport)", _longueur(part), APRES),
        *ecarts("aucune attente pour une édition sans rapport", waiting_documents(), ()),
    ]
    _fermer(doc)
    return problemes


def verifier_edition_sans_rapport_ne_retient_rien() -> list[str]:
    """Une esquisse sans rapport ouverte en édition ne retient pas le recalcul de la pièce."""
    return avec_document("VerifEditionSansRapport", _edition_sans_rapport)


def verifier_document_ferme_pendant_l_edition() -> list[str]:
    """Le document fermé pendant l'édition de la source : l'attente est retirée."""
    doc = nouveau_document("VerifEditionFermeture")
    sketch, _part = sketched(doc)
    if not _ouvrir(doc, sketch):
        App.closeDocument(doc.Name)
        return ["esquisse non ouverte en édition"]
    _deux_profils(doc, sketch)
    avant = waiting_documents()
    App.closeDocument(doc.Name)
    retiree = attendre(lambda: waiting_documents() == ())
    return [
        *ecarts("attente posée pendant l'édition", avant, ("VerifEditionFermeture",)),
        *ecarts("attente retirée à la fermeture du document", retiree, True),
    ]


VERIFICATIONS_EDITION_SOURCE: tuple[Callable[[], list[str]], ...] = (
    verifier_piece_attend_la_fermeture_de_l_esquisse,
    verifier_edition_sans_rapport_ne_retient_rien,
    verifier_document_ferme_pendant_l_edition,
)
