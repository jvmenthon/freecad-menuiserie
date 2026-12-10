# SPDX-License-Identifier: LGPL-2.1-or-later
"""Prérequis de chaque commande de l'atelier qui attend une sélection (issue #221, ADR 0052).

Une telle commande reste grisée tant que la sélection ne convient pas ; son infobulle se termine
par « Prérequis : » suivi d'une de ces phrases (``tool_tip`` de
:mod:`freecad.menuiserie.gui.commands.base`), la même que le bouton soit grisé ou non. Elles
citent Ctrl+clic, qui ajoute une pièce à la sélection native de FreeCAD.
"""

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP

PAIR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "deux pièces sélectionnées (Ctrl+clic sur chacune, dans la vue 3D ou le panneau "
    "« Structure »).",
)
SINGLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "une seule pièce sélectionnée.")
CLOSE_CARCASS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "une seule pièce de bois rectangulaire sélectionnée (le dessous ou le dessus du caisson, "
    "brute ou usinée ; une face choisie donne le sens du caisson).",
)
SLIDE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "le côté du caisson puis le côté du tiroir sélectionnés (Ctrl+clic sur chacun).",
)
FURNITURE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "les pièces ou les ensembles à regrouper sélectionnés (Ctrl+clic sur chacun).",
)
FURNITURE_ADD: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "un ensemble et les pièces à y ajouter sélectionnés (Ctrl+clic sur chacun).",
)
FURNITURE_REMOVE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "une ou plusieurs pièces rangées dans un ensemble sélectionnées (Ctrl+clic).",
)
FURNITURE_REBIND: Final = QT_TRANSLATE_NOOP("Menuiserie", "un seul ensemble sélectionné.")
REPEAT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "les pièces ou l'ensemble à répéter sélectionnés (Ctrl+clic pour une pièce d'un ensemble).",
)
REPEAT_EDIT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "une répétition ou l'une de ses copies sélectionnée."
)
REPEAT_DISSOCIATE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "une répétition ou l'une de ses copies sélectionnée."
)
DISTANCE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "deux éléments (face, arête ou sommet) de deux objets différents sélectionnés (Ctrl+clic "
    "sur chacun dans la vue 3D).",
)
ALIGN_FACES: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "deux faces planes de deux objets différents sélectionnées (Ctrl+clic sur chacune dans la "
    "vue 3D).",
)
SHAPED_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "un corps PartDesign, une forme Part ou une esquisse fermée sélectionné, qui n'est pas déjà "
    "une pièce en bois.",
)
REPAIR_JOINTS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "une pièce en bois dont le dessin a changé depuis ses assemblages (dans la sélection, ou dans "
    "le document si aucune pièce n'est sélectionnée).",
)
FOOTPRINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "une pièce de bois sélectionnée, à découper ; les autres pièces sélectionnées sont les pièces "
    "traversantes (sinon à désigner dans la vue 3D).",
)
CONTOUR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "une pièce de bois sélectionnée (brute ou usinée) : son contour se modifie dans la vue 3D.",
)
MACHINING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "une ou plusieurs pièces de bois sélectionnées (brutes ou usinées)."
)
