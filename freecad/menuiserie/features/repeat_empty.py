# SPDX-License-Identifier: LGPL-2.1-or-later
"""Répétition supprimée quand elle n'a plus de copie (jv, 2026-12-04).

Une répétition sans copie liée ne répète plus rien : elle disparaît quand sa dernière copie est
supprimée à la main, ou dissociée parce que sa source (ou le Std Part d'un ensemble source) est
supprimée. Les copies supprimées par l'atelier lui-même (nombre réduit, grille changée,
répétition supprimée) ne comptent pas : pendant :func:`dropping`, la répétition reste, même vide
un instant. Rien pendant une annulation, un rétablissement ou une restauration.

Dans l'interface, FreeCAD supprime une sélection ou le contenu d'un groupe sur une liste lue
d'avance : supprimer un autre objet pendant ce temps laisserait des pointeurs morts (voir
``gui/view_providers/deletion.py``). La suppression est donc différée après celle de FreeCAD
(ordonnanceur de :mod:`freecad.menuiserie.core.deferred`, posé par l'interface, comme ADR
0061), dans sa propre transaction « Supprimer la répétition vide ». Sans interface (script),
elle est immédiate, dans la transaction en cours.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.deferred import scheduler
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.features.repeat import copies_of, is_copy, is_repeat

__all__ = [
    "REMOVE_TRANSACTION",
    "copy_removed",
    "drop_if_empty",
    "dropping",
    "is_dying",
    "remove_pending",
]

REMOVE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Supprimer la répétition vide")
_CITED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La répétition « {label} », sans copie, est supprimée ; d'autres objets la citaient : "
    "{objects}.",
)

_quiet: list[int] = [0]  # copies supprimées par l'atelier en cours (imbriquées)
_dying: set[tuple[str, str]] = set()  # copie dont la suppression emporte sa répétition
_pending: dict[tuple[str, str], None] = {}  # répétitions à vérifier (document, nom)


@contextmanager
def dropping() -> Iterator[None]:
    """Copies supprimées par l'atelier : leur répétition n'est pas supprimée, même vide. Ne
    couvre que :func:`copy_removed` (une source supprimée vide toujours ses répétitions)."""
    _quiet[0] += 1
    try:
        yield
    finally:
        _quiet[0] -= 1


def _key(obj: DocumentObject) -> tuple[str, str]:
    return obj.Document.Name, obj.Name


def is_dying(copy: DocumentObject) -> bool:
    """Vrai pour la copie en cours de suppression qui emporte sa répétition (suppression
    immédiate) : celle-ci ne doit pas la supprimer une seconde fois."""
    return _key(copy) in _dying


def _undoing(obj: DocumentObject) -> bool:
    return "Restore" in obj.State or bool(obj.Document.Transacting)


def copy_removed(copy: DocumentObject) -> None:
    """Copie supprimée à la main (``unsetupObject``) : si c'était la dernière de sa répétition,
    la répétition est supprimée aussi."""
    if _quiet[0] or not is_copy(copy) or _undoing(copy):
        return
    repeat = copy.Repeat
    if any(other.Name != copy.Name for other in copies_of(repeat)):
        return
    if scheduler() is not None:
        _request(repeat)
        return
    _dying.add(_key(copy))
    try:
        _remove(repeat)
    finally:
        _dying.discard(_key(copy))


def drop_if_empty(repeat: DocumentObject) -> None:
    """Supprime ``repeat`` s'il ne lui reste aucune copie liée (copies dissociées par la
    suppression de leur source)."""
    if not is_repeat(repeat) or _undoing(repeat) or copies_of(repeat):
        return
    if scheduler() is not None:
        _request(repeat)
    else:
        _remove(repeat)


def _request(repeat: DocumentObject) -> None:
    first = not _pending
    _pending[_key(repeat)] = None
    schedule = scheduler()
    if first and schedule is not None:
        schedule(remove_pending)


def remove_pending() -> None:
    """Supprime les répétitions demandées et toujours sans copie (documents encore ouverts),
    une transaction par document ; si une transaction est encore ouverte (script, macro), les
    suppressions s'y ajoutent."""
    keys = list(_pending)
    by_doc: dict[str, list[DocumentObject]] = {}
    _pending.clear()
    for document, name in keys:
        doc = App.listDocuments().get(document)
        found = doc.getObject(name) if doc is not None else None
        if found is not None and is_repeat(found) and not copies_of(found):
            by_doc.setdefault(document, []).append(found)
    for repeats in by_doc.values():
        doc = repeats[0].Document
        own = not doc.HasPendingTransaction
        if own:
            doc.openTransaction(translated(REMOVE_TRANSACTION))
        try:
            for repeat in repeats:
                _remove(repeat)
        except Exception:
            if own:
                doc.abortTransaction()
            raise
        if own:
            doc.commitTransaction()


def _remove(repeat: DocumentObject) -> None:
    """Supprime ``repeat`` ; avertit si d'autres objets que son conteneur la citent (formule d'un
    tableur, lien) : leurs liens se rompent, ils ne sont jamais modifiés."""
    others = [
        obj
        for obj in repeat.InList
        if repeat not in (getattr(obj, "Group", None) or ()) and not is_copy(obj)
    ]
    if others:
        labels = ", ".join(dict.fromkeys(f"« {quoted_value(o.Label)} »" for o in others))
        report_warning(translated(_CITED, {"label": quoted_value(repeat.Label), "objects": labels}))
    repeat.Document.removeObject(repeat.Name)
