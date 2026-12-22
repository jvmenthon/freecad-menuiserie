# SPDX-License-Identifier: LGPL-2.1-or-later
"""Actions d'une ligne du tableau de la vérification (ADR 0085) : « Assembler… », « Empreinte… »,
« Coller », « Rapprocher… » et « Réparer les assemblages ».

Rien de nouveau dans le calcul des assemblages : chaque action sélectionne les deux pièces puis
passe par les commandes et l'api existantes (choix du type d'assemblage, Collage, fenêtre
« Pièces proches » de l'ADR 0039, panneau de réparation de l'ADR 0074). Les actions qui écrivent le
font dans une transaction (une entrée d'annulation) ; un refus est expliqué comme celui d'une
commande, sans exception.

Toutes les actions ont la même signature ``(document, paire, ancre)`` (:data:`ActionHandler`) : la
table :data:`HANDLERS` les range par :class:`~freecad.menuiserie.core.interference.RowAction`.
Certaines ouvrent une boucle d'événements imbriquée (menu, fenêtre modale) : leur appelant ne doit
rien reconstruire du tableau pendant qu'elles agissent (``InterferencePanel._acting``), et le menu
a pour parent le dock, jamais le bouton cliqué (qu'une reconstruction détruirait).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Final

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from freecad.menuiserie import api, icon_path
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.interference import PairKey, RowAction
from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.core.structure.actions import plain_tooltip
from freecad.menuiserie.features.drag_joints import DragCancelledError
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.availability import (
    closing_ways,
    fits_once_closed,
    kind_problem,
)
from freecad.menuiserie.features.joints.feasible import feasible_joint
from freecad.menuiserie.gui import joint_choice, near_gap, task_control
from freecad.menuiserie.gui.commands import joints
from freecad.menuiserie.gui.commands.base import refusable_transaction, report_refusal

__all__ = [
    "ASSEMBLY_COMMANDS",
    "HANDLERS",
    "IMPRINT_COMMAND",
    "REPAIR_COMMAND",
    "ActionHandler",
    "assemble",
    "glue",
    "imprint",
    "imprint_available",
    "move_closer",
    "repair",
    "select_parts",
]

# Types d'assemblage proposés par « Assembler… » : les commandes à deux pièces de l'atelier.
ASSEMBLY_COMMANDS: Final[Mapping[str, JointKind]] = {
    joints.MORTISE_TENON: JointKind.MORTISE_TENON,
    joints.TONGUE_GROOVE: JointKind.TONGUE_GROOVE,
    joints.RABBET: JointKind.RABBET,
    joints.DOWELS: JointKind.DOWELS,
    joints.HALF_LAP: JointKind.HALF_LAP,
    joints.DOVETAIL: JointKind.DOVETAIL,
    joints.MITER: JointKind.MITER,
    joints.LOOSE_TENON: JointKind.LOOSE_TENON,
    joints.BISCUIT: JointKind.BISCUIT,
    joints.GLUE: JointKind.GLUE,
}
# Commande Empreinte (ADR 0083, pas encore dans l'atelier) : le lien n'apparaît que si elle existe.
IMPRINT_COMMAND: Final = "Menuiserie_Footprint"
# Commande « Réparer les assemblages » (ADR 0074) : elle travaille sur la sélection.
REPAIR_COMMAND: Final = "Menuiserie_RepairJoints"
_GLUE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Créer un collage")
_CLOSE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rapprocher deux pièces")
_BUSY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Terminez d'abord l'action en cours : un panneau de tâche est ouvert."
)
_NOTHING_TO_REPAIR: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« Réparer les assemblages » n'a rien à réparer ici : modifiez d'abord le dessin d'une pièce "
    "en bois, ou replacez les pièces pour que l'assemblage tienne de nouveau.",
)
_CLOSED_FIRST: Final = QT_TRANSLATE_NOOP("Menuiserie", "Les pièces seront d'abord rapprochées.")
_GONE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Une des pièces n'existe plus : revérifiez l'assemblage."
)


def _objects(doc: Document, pair: PairKey) -> tuple[DocumentObject, DocumentObject] | None:
    """Les deux objets de ``pair`` dans ``doc``, ``None`` (et un message) si l'un a disparu."""
    first, second = doc.getObject(pair[0]), doc.getObject(pair[1])
    if first is None or second is None:
        report_refusal(translated(_GONE))
        return None
    return first, second


def select_parts(doc: Document, names: tuple[str, ...]) -> None:
    """Sélectionne dans la vue 3D les pièces ``names`` de ``doc`` (celles qui existent)."""
    Gui.Selection.clearSelection()
    for name in names:
        if doc.getObject(name) is not None:
            Gui.Selection.addSelection(doc.Name, name)


def _menu_entries() -> list[tuple[str, str]]:
    """(commande, libellé) des types d'assemblage que FreeCAD connaît et que l'état actuel
    permet."""
    found = []
    for name in ASSEMBLY_COMMANDS:
        command = Gui.Command.get(name)
        if command is not None and command.isActive():
            found.append((name, str(command.getInfo()["menuText"])))
    return found


def _dock_of(widget: QtGui.QWidget) -> QtGui.QWidget:
    """Dock qui contient ``widget`` (la fenêtre principale à défaut) : un parent qui survit à la
    reconstruction du tableau."""
    parent = widget
    while parent is not None and not isinstance(parent, QtGui.QDockWidget):
        parent = parent.parentWidget()
    return Gui.getMainWindow() if parent is None else parent


def _assembly_menu(
    parent: QtGui.QWidget, host: DocumentObject, guest: DocumentObject
) -> QtGui.QMenu:
    """Menu des types d'assemblage ; un type impossible entre ``host`` et ``guest`` tels qu'ils
    sont posés est grisé, sa raison en infobulle. S'il devient possible une fois les pièces
    rapprochées (ADR 0039), il reste actif et l'infobulle l'annonce."""
    menu = QtGui.QMenu(parent)
    menu.setToolTipsVisible(True)
    ways = closing_ways(host, guest)
    for name, text in _menu_entries():
        action = menu.addAction(QtGui.QIcon(icon_path(f"{name}.svg")), text)
        action.setData(name)
        kind = ASSEMBLY_COMMANDS[name]
        problem = kind_problem(kind, host, guest)
        if problem is None:
            continue
        if fits_once_closed(kind, host, guest, ways):
            action.setToolTip(plain_tooltip(translated(_CLOSED_FIRST)))
        else:
            action.setEnabled(False)
            action.setToolTip(plain_tooltip(problem))
    return menu


def assemble(doc: Document, pair: PairKey, anchor: QtGui.QWidget) -> bool:
    """« Assembler… » : sélectionne la paire et propose le type d'assemblage dans un menu sous
    ``anchor`` (le bouton cliqué) ; le menu a pour parent le dock, pas le bouton. Les types
    impossibles sont grisés. La commande choisie ouvre son panneau. Vrai si une commande a été
    lancée."""
    objects = _objects(doc, pair)
    if objects is None:
        return False
    select_parts(doc, pair)
    menu = _assembly_menu(_dock_of(anchor), *joints.ordered_roles(*objects))
    if menu.isEmpty():
        return False
    chosen = menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
    if chosen is None:
        return False
    Gui.runCommand(str(chosen.data()))
    return True


def imprint_available() -> bool:
    """Vrai si la commande Empreinte (ADR 0083) existe dans cette version de l'atelier."""
    return Gui.Command.get(IMPRINT_COMMAND) is not None


def imprint(doc: Document, pair: PairKey, _anchor: QtGui.QWidget) -> bool:
    """« Empreinte… » : sélectionne la paire et lance la commande Empreinte."""
    if not imprint_available():
        return False
    select_parts(doc, pair)
    Gui.runCommand(IMPRINT_COMMAND)
    return True


def glue(doc: Document, pair: PairKey, _anchor: QtGui.QWidget) -> bool:
    """« Coller » : un assemblage Collage entre les deux pièces, dans une transaction (une
    entrée d'annulation). Vrai s'il est créé ; un refus de l'api est expliqué sans rien créer."""
    objects = _objects(doc, pair)
    if objects is None:
        return False
    if task_control.dialog_open(doc):
        report_refusal(translated(_BUSY))
        return False
    host, guest = joints.ordered_roles(*objects)
    created = False
    with refusable_transaction(doc, _GLUE_TRANSACTION):
        api.make_glue(host, guest, check=feasible_joint)
        created = True  # un refus interrompt le bloc avant cette ligne
    return created


def move_closer(doc: Document, pair: PairKey, _anchor: QtGui.QWidget) -> bool:
    """« Rapprocher… » : la fenêtre « Pièces proches » (ADR 0039) propose de déplacer ou d'agrandir
    une pièce jusqu'au contact ; le rapprochement est une entrée d'annulation. Vrai s'il est
    fait."""
    objects = _objects(doc, pair)
    if objects is None:
        return False
    if task_control.dialog_open(doc):
        report_refusal(translated(_BUSY))
        return False
    host, guest = joints.ordered_roles(*objects)
    try:
        how = near_gap.propose(host, guest)
    except TypeError as error:  # un objet de la paire n'est pas une pièce (copie liée)
        report_refusal(str(error))
        return False
    if how in (near_gap.CANCEL, near_gap.KEEP):
        return False
    closed = False
    try:
        with refusable_transaction(doc, _CLOSE_TRANSACTION):
            for message in api.close_gap(host, guest, how, joint_choice.choose):
                App.Console.PrintWarning(f"{message}\n")
            closed = True  # un refus interrompt le bloc avant cette ligne
    except DragCancelledError:
        return False  # rapprochement refusé (assemblage défait) : transaction abandonnée
    return closed


def repair(doc: Document, pair: PairKey, _anchor: QtGui.QWidget) -> bool:
    """« Réparer les assemblages » : sélectionne la paire et lance la commande de l'ADR 0074 (son
    panneau montre les actions avant de les écrire). Vrai si la commande est lancée ; sinon (rien
    à réparer pour elle) le refus est expliqué."""
    command = Gui.Command.get(REPAIR_COMMAND)
    select_parts(doc, pair)
    if command is None or not command.isActive():
        report_refusal(translated(_NOTHING_TO_REPAIR))
        return False
    Gui.runCommand(REPAIR_COMMAND)
    return True


ActionHandler = Callable[[Document, PairKey, QtGui.QWidget], bool]  # (document, paire, ancre)
HANDLERS: Final[dict[RowAction, ActionHandler]] = {
    RowAction.ASSEMBLE: assemble,
    RowAction.IMPRINT: imprint,
    RowAction.GLUE: glue,
    RowAction.MOVE_CLOSER: move_closer,
    RowAction.REPAIR: repair,
}
