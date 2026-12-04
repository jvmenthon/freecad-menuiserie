# SPDX-License-Identifier: LGPL-2.1-or-later
"""Répétition supprimée quand elle n'a plus de copie (jv, 2026-12-04).

Une répétition sans copie liée ne répète plus rien : elle disparaît dans la même transaction
que la dernière copie supprimée à la main, ou que la source dont les copies ont été dissociées.
Les copies supprimées par l'atelier lui-même (nombre réduit, grille changée, répétition
supprimée) ne comptent pas : pendant :func:`dropping`, la répétition reste, même vide un
instant. Rien pendant une annulation, un rétablissement ou une restauration.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.repeat import copies_of, is_copy, is_repeat

__all__ = ["copy_removed", "drop_if_empty", "dropping", "is_dying"]

_quiet: list[int] = [0]  # copies supprimées par l'atelier en cours (imbriquées)
_dying: set[str] = set()  # copie dont la suppression emporte sa répétition


@contextmanager
def dropping() -> Iterator[None]:
    """Copies supprimées par l'atelier : leur répétition n'est pas supprimée, même vide."""
    _quiet[0] += 1
    try:
        yield
    finally:
        _quiet[0] -= 1


def is_dying(copy: DocumentObject) -> bool:
    """Vrai pour la copie en cours de suppression qui emporte sa répétition : celle-ci ne doit
    pas la supprimer une seconde fois."""
    return copy.Name in _dying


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
    _dying.add(copy.Name)
    try:
        repeat.Document.removeObject(repeat.Name)
    finally:
        _dying.discard(copy.Name)


def drop_if_empty(repeat: DocumentObject) -> None:
    """Supprime ``repeat`` s'il ne lui reste aucune copie liée (sources supprimées, copies
    dissociées)."""
    if is_repeat(repeat) and not _undoing(repeat) and not copies_of(repeat):
        repeat.Document.removeObject(repeat.Name)
