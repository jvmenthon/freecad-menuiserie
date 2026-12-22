# SPDX-License-Identifier: LGPL-2.1-or-later
"""Nombre d'usinages qu'une répétition peut recopier (ADR 0090), contrôlé avant toute création : à
l'édition de la répétition (:func:`check_repeat`) et à l'ajout d'un usinage à une pièce déjà répétée
(:func:`check_new_machining`). Les deux comptent de la même façon, si bien qu'une répétition
acceptée reste modifiable. Lecture seule.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.part_machining_create import machinings_of
from freecad.menuiserie.features.repeat import sources_of, stored_dims
from freecad.menuiserie.features.repeat_machinings import linked_copies
from freecad.menuiserie.features.repeat_members import descendants_of

__all__ = ["MAX_COPIED_MACHININGS", "check_new_machining", "check_repeat"]

# Chaque usinage recopié est un objet du document (30 ms à la création).
MAX_COPIED_MACHININGS: Final = 1000
_TOO_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Répétition : {count} usinages à recopier, {maximum} au plus ; réduisez le nombre de copies ou "
    "décochez « Recopier les usinages ».",
)


def _count(source: DocumentObject) -> int:
    """Nombre d'usinages de la pièce ``source``, ou des pièces de l'ensemble ``source``."""
    parts = descendants_of(source) if is_furniture(source) else [source]
    return sum(len(machinings_of(part)) for part in parts if not is_furniture(part))


def check_repeat(sources: Sequence[DocumentObject], copies: int, added: int = 0) -> None:
    """``ValueError`` traduite si ``copies`` copies de ``sources``, qui recevraient ``added``
    usinages de plus, en porteraient trop."""
    total = copies * (added + sum(map(_count, sources)))
    if total > MAX_COPIED_MACHININGS:
        params = {"count": str(total), "maximum": str(MAX_COPIED_MACHININGS)}
        raise ValueError(translated(_TOO_MANY, params))


def check_new_machining(part: DocumentObject) -> None:
    """``ValueError`` traduite si un usinage de plus sur la pièce brute ``part`` ferait dépasser le
    nombre permis à une répétition qui le recopierait, répétitions imbriquées comprises."""
    added: Counter[str] = Counter()
    seen, queue = {part.Name}, [part]
    while queue:
        copies = linked_copies(queue.pop())
        added.update({copy.Repeat.Name for copy in copies})
        fresh = [copy for copy in copies if copy.Name not in seen]
        seen.update(copy.Name for copy in fresh)
        queue.extend(fresh)
    for name, count in added.items():
        repeat = part.Document.getObject(name)
        nx, ny, nz = stored_dims(repeat)
        check_repeat(sources_of(repeat), nx * ny * nz - 1, count)
