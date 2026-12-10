# SPDX-License-Identifier: LGPL-2.1-or-later
"""Socle commun des commandes de l'atelier : :class:`TransactionCommand` (ressources d'une
commande qui porte une entrée d'annulation) et affichage d'un refus (:func:`report_refusal`).

Une commande qui attend une sélection reste grisée tant que la sélection ne convient pas ; son
infobulle se termine par la ligne « Prérequis : … » (:func:`tool_tip`, issue #221, ADR 0052).

Un refus de l'api est expliqué dans une boîte d'avertissement non modale, la barre d'état et la
vue rapport, sans rien créer (demande de jv) ; les commandes d'assemblage, d'ensemble et de
liste de débit le signalent toutes de la même façon.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, ClassVar, Final

import FreeCAD as App
import FreeCADGui as Gui

from freecad.menuiserie import icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import Document
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.gui import task_control
from freecad.menuiserie.gui.task_panels.base import close_transaction

REFUSAL_DISPLAY_MS: Final = 15_000  # durée d'affichage d'un refus dans la barre d'état
REFUSAL_BOX_NAME: Final = "MenuiserieRefusal"
REFUSAL_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Menuiserie : action refusée")
PREREQUISITE_LINE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Prérequis : {prerequisite}")
_REFUSAL_BOX: dict[str, Any] = {}  # boîte réutilisée, gardée en vie entre deux refus


class TransactionCommand:
    """Base des commandes de l'atelier qui portent une entrée d'annulation (assemblages,
    ensembles, liste de débit) : nom (aussi celui de l'icône), textes et nom de la
    transaction."""

    NAME: ClassVar[str]
    MENU_TEXT: ClassVar[str]
    TOOL_TIP: ClassVar[str]
    TRANSACTION: ClassVar[str]
    PREREQUISITE: ClassVar[str] = ""  # sélection attendue (hints), ajoutée à l'infobulle
    ICON: ClassVar[str] = ""  # fichier d'icône si ce n'est pas « <NAME>.svg » (icône partagée)

    def GetResources(self) -> dict[str, str]:
        """Icône, libellé et infobulle (traduits par FreeCAD, contexte = nom de la commande) ;
        l'infobulle d'une commande à sélection se termine par son prérequis."""
        return {
            "Pixmap": icon_path(self.ICON or f"{self.NAME}.svg"),
            "MenuText": self.MENU_TEXT,
            "ToolTip": tool_tip(self.NAME, self.TOOL_TIP, self.PREREQUISITE),
        }


def tool_tip(name: str, tip: str, prerequisite: str) -> str:
    """Infobulle de la commande ``name`` : ``tip`` tel quel sans prérequis (FreeCAD le traduit) ;
    sinon ``tip`` traduit suivi de la ligne « Prérequis : … ». Le texte est le même que le bouton
    soit grisé ou non : l'infobulle dit toujours ce qu'il faut sélectionner (issue #221)."""
    if not prerequisite:
        return tip
    line = translated(PREREQUISITE_LINE, {"prerequisite": translated(prerequisite)})
    return f"{App.Qt.translate(name, tip)}\n\n{line}"


@contextmanager
def refusable_transaction(doc: Document, title: str) -> Iterator[None]:
    """Bloc exécuté dans une transaction de ``doc`` (``title``, gabarit traduisible) : validée
    (une entrée d'annulation) à la sortie normale ; sur un refus de l'api (``TypeError`` ou
    ``ValueError``), abandonnée et signalée par :func:`report_refusal`, le bloc étant alors
    interrompu sans exception ; toute autre exception l'abandonne et se propage."""
    transaction = task_control.open_transaction(doc, translated(title))
    try:
        yield
    except (TypeError, ValueError) as error:
        close_transaction(transaction, abort=True, doc=doc)
        report_refusal(str(error))
        return
    except BaseException:
        close_transaction(transaction, abort=True, doc=doc)
        raise
    close_transaction(transaction, abort=False, doc=doc)


def report_refusal(message: str) -> None:
    """Refus de la fabrique : boîte d'avertissement (non modale, au premier plan), barre d'état
    de la fenêtre principale et vue rapport."""
    report_warning(message)
    window = Gui.getMainWindow()
    if window is not None:
        window.statusBar().showMessage(message, REFUSAL_DISPLAY_MS)
        show_refusal_box(window, message)


def show_refusal_box(window: Any, message: str) -> Any:
    """Affiche ``message`` dans la boîte d'avertissement de l'atelier (une seule à la fois,
    remplacée au refus suivant) ; non modale, elle ne bloque ni FreeCAD ni les scripts."""
    from PySide import QtCore, QtGui

    box = _REFUSAL_BOX.get("box")
    if box is None:
        box = QtGui.QMessageBox(window)
        box.setObjectName(REFUSAL_BOX_NAME)
        box.setIcon(QtGui.QMessageBox.Warning)
        box.setWindowTitle(translated(REFUSAL_TITLE))
        box.setModal(False)
        _REFUSAL_BOX["box"] = box
    box.setTextFormat(QtCore.Qt.PlainText)
    box.setText(message)
    box.show()
    box.raise_()
    return box
