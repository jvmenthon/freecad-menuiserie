# SPDX-License-Identifier: LGPL-2.1-or-later
"""Répétition supprimée quand elle n'a plus de copie (jv, 2026-12-04 ; ADR 0078).

Une répétition sans copie liée ne répète plus rien : elle disparaît quand sa dernière copie est
supprimée à la main, ou dissociée parce que sa source (ou le Std Part d'un ensemble source) est
supprimée. Les copies supprimées par l'atelier lui-même (nombre réduit, grille changée,
répétition supprimée) ne comptent pas : pendant :func:`dropping`, la répétition reste, même vide
un instant. Rien pendant une annulation, un rétablissement ou une restauration.

Dans l'interface, FreeCAD supprime une sélection ou le contenu d'un groupe sur une liste lue
d'avance : supprimer un autre objet pendant ce temps laisserait des pointeurs morts (voir
``gui/view_providers/deletion.py``). La suppression est donc reportée après celle de FreeCAD
(ordonnanceur de :mod:`freecad.menuiserie.core.deferred`, posé par l'interface), dans sa propre
transaction « Supprimer la répétition vide ». Sans interface (script), elle est immédiate, dans
la transaction en cours.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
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
    "reset",
]

REMOVE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Supprimer la répétition vide")
_CITED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La répétition « {label} », sans copie, est supprimée ; d'autres objets la citaient : "
    "{objects}.",
)

Key = tuple[str, str]  # (document, nom de l'objet)


@dataclass
class _State:
    """État du module (un seul fil : celui de FreeCAD), remis à zéro par :func:`reset`."""

    quiet: int = 0  # suppressions de copies par l'atelier en cours (imbriquées)
    dying: set[Key] = field(default_factory=set)  # copie qui emporte sa répétition (immédiat)
    pending: dict[Key, None] = field(default_factory=dict)  # répétitions à vérifier (report)


_state = _State()


def reset() -> None:
    """Oublie les suppressions en cours et à venir (tests ; un document fermé est déjà ignoré par
    :func:`remove_pending`)."""
    _state.quiet = 0
    _state.dying.clear()
    _state.pending.clear()


@contextmanager
def dropping() -> Iterator[None]:
    """Copies supprimées par l'atelier : leur répétition n'est pas supprimée, même vide. Ne
    couvre que :func:`copy_removed` (une source supprimée vide toujours ses répétitions)."""
    _state.quiet += 1
    try:
        yield
    finally:
        _state.quiet -= 1


def _key(obj: DocumentObject) -> Key:
    return obj.Document.Name, obj.Name


def is_dying(copy: DocumentObject) -> bool:
    """Vrai pour la copie en cours de suppression qui emporte sa répétition (suppression
    immédiate) : celle-ci ne doit pas la supprimer une seconde fois."""
    return _key(copy) in _state.dying


def _undoing(obj: DocumentObject) -> bool:
    return "Restore" in obj.State or bool(obj.Document.Transacting)


def copy_removed(copy: DocumentObject) -> None:
    """Copie supprimée à la main (``unsetupObject``) : si c'était la dernière de sa répétition,
    la répétition est supprimée aussi."""
    if _state.quiet or not is_copy(copy) or _undoing(copy):
        return
    repeat = copy.Repeat
    if any(other.Name != copy.Name for other in copies_of(repeat)):
        return
    _state.dying.add(_key(copy))
    try:
        _drop_or_defer(repeat)
    finally:
        _state.dying.discard(_key(copy))


def drop_if_empty(repeat: DocumentObject) -> None:
    """Supprime ``repeat`` s'il ne lui reste aucune copie liée (copies dissociées par la
    suppression de leur source)."""
    if is_repeat(repeat) and not _undoing(repeat) and not copies_of(repeat):
        _drop_or_defer(repeat)


def _drop_or_defer(repeat: DocumentObject) -> None:
    """Interface : suppression notée et reportée après celle de FreeCAD ; script : immédiate."""
    schedule = scheduler()
    if schedule is None:
        _remove(repeat)
        return
    first = not _state.pending
    _state.pending[_key(repeat)] = None
    if first:
        schedule(remove_pending)


def remove_pending() -> None:
    """Supprime les répétitions notées et toujours sans copie (documents encore ouverts), une
    transaction par document ; si une transaction est encore ouverte (script, macro), les
    suppressions s'y ajoutent."""
    keys = list(_state.pending)
    _state.pending.clear()
    by_doc: dict[str, list[DocumentObject]] = {}
    for document, name in keys:
        doc = App.listDocuments().get(document)
        found = doc.getObject(name) if doc is not None else None
        if found is not None and is_repeat(found) and not copies_of(found):
            by_doc.setdefault(document, []).append(found)
    for repeats in by_doc.values():
        doc = repeats[0].Document
        own = not doc.HasPendingTransaction  # transaction d'une macro : elle reste à son auteur
        if own:
            doc.openTransaction(translated(REMOVE_TRANSACTION))
        try:
            for repeat in repeats:
                _remove(repeat)
        except Exception:
            if own:  # rien de la suppression ne reste ; l'erreur va dans la vue rapport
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
