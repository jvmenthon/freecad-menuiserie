# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinage d'origine, ou copie de sa pièce, supprimé par FreeCAD (arbre, touche Suppr) : que
deviennent les usinages recopiés par une répétition (ADR 0090).

FreeCAD supprime une sélection sur une liste lue d'avance : supprimer les copies pendant ce temps
laisserait des pointeurs morts. Comme pour la répétition vide (:mod:`.repeat_empty`, ADR 0078),
elles sont donc supprimées juste après, dans leur propre transaction.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.deferred import scheduler
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject, restoring_or_undoing
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.machined_part import (
    has_tools,
    is_machined_part,
    remove_machined_part,
)
from freecad.menuiserie.features.part_machining import is_part_machining
from freecad.menuiserie.features.repeat import is_copy
from freecad.menuiserie.features.repeat_machining_link import origin_of
from freecad.menuiserie.features.repeat_machinings import (
    children_of,
    remove_with_children,
    unlink_machining,
)
from freecad.menuiserie.features.transactions import in_transaction

__all__ = ["machining_removed", "part_removed", "remove_pending", "reset"]

_REMOVE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Supprimer les usinages recopiés")

# Usinages (et esquisses recopiées) à supprimer après la suppression en cours de FreeCAD :
# (document, usinage enfant) → nom de son esquisse, ou vide.
_pending: dict[tuple[str, str], str] = {}


def reset() -> None:
    """Oublie les suppressions à venir (tests)."""
    _pending.clear()


def machining_removed(origin: DocumentObject) -> None:
    """Usinage supprimé par ``removeObject`` (``unsetupObject``) : ses enfants sont dissociés tout
    de suite (aucune expression ne vise un objet absent). Dans l'interface, ils sont supprimés
    après l'opération de FreeCAD (jamais pendant : sa liste est lue d'avance, ADR 0078), sauf si
    leur pièce n'est plus une copie liée (pièce d'origine supprimée avec ses usinages : les copies
    gardent les leurs). Sans interface, ils restent, libres : un script passe par
    ``api.remove_machining``. Rien pendant une annulation ou une restauration."""
    if restoring_or_undoing(origin):
        return
    schedule = scheduler()
    for child in children_of(origin):
        sketch = unlink_machining(child)
        if schedule is None:
            continue
        if not _pending:
            schedule(remove_pending)
        name = "" if sketch is None else sketch.Name
        _pending[(child.Document.Name, child.Name)] = name


def part_removed(part: DocumentObject) -> None:
    """Pièce supprimée par ``removeObject`` : les usinages recopiés sur elle partent aussi, après
    l'opération de FreeCAD dans l'interface, tout de suite sans interface. Rien pendant une
    annulation ou une restauration."""
    if restoring_or_undoing(part):
        return
    schedule = scheduler()
    doomed = {
        obj.Name: obj
        for obj in part.InList
        if is_part_machining(obj) and obj.Part == part and origin_of(obj) is not None
    }
    for name in sorted(doomed):
        if schedule is None:
            remove_with_children(doomed[name])
            continue
        if not _pending:
            schedule(remove_pending)
        _pending[(part.Document.Name, name)] = ""


def _remove(child: DocumentObject) -> None:
    """Supprime ``child`` et ses copies ; sa pièce usinée aussi si elle n'a plus ni brute (copie
    supprimée) ni usinage : ``remove_machining`` la cherche par la brute."""
    machined = [obj for obj in child.InList if is_machined_part(obj)]
    lost = child.Part is None
    remove_with_children(child)
    for obj in machined if lost else ():
        if not has_tools(obj):
            remove_machined_part(obj)


def remove_pending() -> None:
    """Supprime les usinages notés dont la pièce est supprimée ou toujours une copie liée
    (documents encore ouverts), une transaction et un recalcul par document."""
    noted = dict(_pending)
    _pending.clear()
    documents = App.listDocuments()
    for name in dict.fromkeys(document for document, _child in noted):
        doc = documents.get(name)
        if doc is None:
            continue
        doomed = [
            (child, sketch)
            for (document, key), sketch in noted.items()
            if document == name
            and is_part_machining(child := doc.getObject(key))
            and (child.Part is None or is_copy(child.Part))
        ]
        if not doomed:
            continue
        with in_transaction(doc, translated(_REMOVE_TRANSACTION)):
            for child, sketch in doomed:
                _remove(child)
                if sketch and doc.getObject(sketch) is not None:
                    doc.removeObject(sketch)
            doc.recompute()
