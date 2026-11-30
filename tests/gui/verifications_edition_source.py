# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pièce en bois dont l'esquisse est ouverte dans Sketcher : elle garde sa forme, sans erreur,
tant que l'esquisse est en édition (dessin momentanément à plusieurs profils), puis se recalcule
à la fermeture."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
import Part

from tests.gui.aides_reparation import attendre, laisser_passer
from tests.gui.verifications_panneau import avec_document, ecarts
from tests.integration.test_reference_encombrement import redraw, sketched

LARGEUR = 120.0


def _invalide(obj: Any) -> bool:
    return "Invalid" in obj.State or "Touched" in obj.State


def _edition(doc: Any) -> list[str]:
    sketch, part = sketched(doc)
    gui_doc = Gui.getDocument(doc.Name)
    gui_doc.setEdit(sketch.Name)
    if not attendre(lambda: gui_doc.getInEdit() is not None):
        return ["esquisse non ouverte en édition"]
    redraw(sketch, 0.0, 0.0, 500.0, LARGEUR)
    sketch.addGeometry(Part.Circle(App.Vector(800, 60, 0), App.Vector(0, 0, 1), 20), False)
    doc.recompute()  # deux profils : la pièce ne doit pas passer en erreur
    problemes = [
        *ecarts("forme gardée pendant l'édition", round(part.Length.Value, 3), 300.0),
        *ecarts("pas d'erreur pendant l'édition", "Invalid" in part.State, False),
    ]
    sketch.delGeometry(sketch.GeometryCount - 1)
    doc.recompute()
    gui_doc.resetEdit()
    recalculee = attendre(lambda: round(part.Length.Value, 3) == 500.0)
    laisser_passer(200)
    return [
        *problemes,
        *ecarts("recalculée à la fermeture de l'esquisse", recalculee, True),
        *ecarts("pièce valide après la fermeture", _invalide(part), False),
    ]


def verifier_piece_attend_la_fermeture_de_l_esquisse() -> list[str]:
    """La pièce en bois attend la fermeture de son esquisse pour se recalculer."""
    return avec_document("VerifEditionSource", _edition)


VERIFICATIONS_EDITION_SOURCE: tuple[Callable[[], list[str]], ...] = (
    verifier_piece_attend_la_fermeture_de_l_esquisse,
)
