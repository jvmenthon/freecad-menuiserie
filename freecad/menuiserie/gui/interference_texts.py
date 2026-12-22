# SPDX-License-Identifier: LGPL-2.1-or-later
"""Textes du tableau « Vérifier l'assemblage » (ADR 0085), à traduire : boutons, infobulles et
messages de l'état du rapport. Utilisés par :mod:`freecad.menuiserie.gui.interference_panel`."""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP

RECHECK: Final = QT_TRANSLATE_NOOP("Menuiserie", "Revérifier")
RECHECK_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Refait la vérification du document actif (même portée qu'avant)."
)
CANCEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "Annuler")
CANCEL_TIP: Final = QT_TRANSLATE_NOOP("Menuiserie", "Arrête la vérification en cours.")
SELECTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Uniquement la sélection")
SELECTION_TIP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Coché : seules les pièces sélectionnées sont vérifiées (contre tout le document). Décoché : "
    "tout le document.",
)
NO_SELECTION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Sélectionnez des pièces pour ne vérifier que la sélection."
)
NO_DOCUMENT: Final = QT_TRANSLATE_NOOP("Menuiserie", "Aucun document ouvert.")
NOT_CHECKED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Ce document n'a pas été vérifié : lancez « Vérifier l'assemblage »."
)
RUNNING: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérification en cours…")
FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La vérification a échoué (détails dans la vue Rapport)."
)
BAD_SCOPE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Vérification impossible : {error}")
ACTION_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'action a échoué : rien n'a été modifié (détails dans la vue Rapport)."
)
