# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblage défait sans erreur FreeCAD (ADR 0077, jv 2026-12-02) : pièces qui ne se touchent
plus après un déplacement, l'assemblage est recalculé sans trace ni erreur dans la vue rapport
(donc sans notification de FreeCAD), il n'est pas « Invalid », ses tourillons disparaissent et
son icône de l'arbre porte le triangle rouge ; il tient de nouveau une fois la pièce remise.

Module importé par ``verifier_atelier.py`` (lancé par FreeCAD hors écran).
"""

from __future__ import annotations

from typing import Any

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie import api
from tests.gui.verifications_panneau import avec_document, ecarts
from tests.integration.aides_reparation import build_caisson


def _rapport() -> str:
    """Texte de la vue rapport (vide si elle est introuvable)."""
    textes = Gui.getMainWindow().findChildren(QtGui.QTextEdit)
    return "\n".join(t.toPlainText() for t in textes if "Report" in str(t.objectName()))


def _cle_icone(obj: Any) -> int:
    return int(obj.ViewObject.Icon.cacheKey()) if obj.ViewObject is not None else 0


def _defait(doc: Any) -> list[str]:
    caisson = build_caisson(doc, joints=True)
    joint = caisson.joints["D", "F"]
    icone = _cle_icone(joint)
    avant = len(_rapport())
    fond = caisson.parts["F"]
    fond.Placement.Base = fond.Placement.Base + App.Vector(0, 0, 900)
    doc.recompute()
    Gui.updateGui()
    nouveau = _rapport()[avant:]
    problemes = [
        *ecarts(
            "raison de l'assemblage défait", "ne se touchent pas" in api.joint_problem(joint), True
        ),
        *ecarts("pas d'erreur FreeCAD", "Invalid" in joint.State, False),
        *ecarts("aucune trace dans la vue rapport", "pyException" in nouveau, False),
        *ecarts("aucune erreur dans la vue rapport", "ne se touchent pas" in nouveau, False),
        *ecarts("pièces rapportées retirées", joint.Shape.isNull(), True),
        *ecarts("icône de l'arbre avec alerte", _cle_icone(joint) != icone, True),
    ]
    alerte = _cle_icone(joint)
    fond.Placement.Base = fond.Placement.Base - App.Vector(0, 0, 900)
    doc.recompute()
    return [
        *problemes,
        *ecarts("tient de nouveau", api.joint_problem(joint), ""),
        *ecarts("icône sans alerte", _cle_icone(joint) != alerte, True),
    ]


def verifier_assemblage_defait_sans_erreur() -> list[str]:
    """Assemblage défait : ni trace ni erreur FreeCAD, icône d'alerte, rétabli ensuite."""
    return avec_document("VerifAssemblageDefait", _defait)


VERIFICATIONS_ASSEMBLAGE_DEFAIT = (verifier_assemblage_defait_sans_erreur,)
