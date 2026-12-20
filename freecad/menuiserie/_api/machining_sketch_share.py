# SPDX-License-Identifier: LGPL-2.1-or-later
"""Esquisse partagée entre plusieurs découpes (spécification « Esquisse sur chaque pièce », ADR
0089) : quelles découpes utilisent une esquisse, et copie de l'esquisse pour une seule découpe.

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie._api.repeat import undoable
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.part_machining import is_part_machining, is_sketch_cut
from freecad.menuiserie.features.part_machining_sketch import is_sketch, set_sketch, sketch_of
from freecad.menuiserie.features.part_machining_sketch_edit import copy_sketch

__all__ = ["make_sketch_independent", "sketch_users"]

_INDEPENDENT_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Rendre l'esquisse indépendante")
_NOT_A_SKETCH_CUT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » n'est pas une découpe par esquisse : make_sketch_independent ne règle que "
    "celles-là.",
)
_NO_SKETCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Cette découpe n'a pas d'esquisse (supprimée ou pas encore choisie)."
)
_NOT_SHARED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse « {label} » ne sert qu'à cette découpe : il n'y a rien à rendre indépendant.",
)


def sketch_users(sketch: DocumentObject | None) -> list[DocumentObject]:
    """Découpes par esquisse qui utilisent ``sketch``, dans l'ordre du document (stable : celui de
    leur création) ; vide si ``sketch`` n'est pas une esquisse. Sert à nommer les autres pièces
    quand une esquisse est partagée."""
    if sketch is None or not is_sketch(sketch):
        return []
    return [
        obj
        for obj in sketch.Document.Objects
        if is_part_machining(obj) and is_sketch_cut(obj) and sketch_of(obj) == sketch
    ]


def make_sketch_independent(
    machining: DocumentObject, *, transaction: bool = True
) -> DocumentObject:
    """Copie l'esquisse de la découpe ``machining`` (même rattachement, libellé « {libellé}
    (copie) ») et la lie à cette seule découpe : modifier la copie ne change plus les autres
    pièces. Une seule transaction, annulable d'un coup. Renvoie la copie.

    ``TypeError`` si ``machining`` n'est pas une découpe par esquisse ; ``ValueError`` traduite
    si elle n'a pas d'esquisse ou si son esquisse ne sert qu'à elle (rien à rendre indépendant) ;
    rien n'est écrit dans ces cas."""
    if not is_sketch_cut(machining):
        raise TypeError(translated(_NOT_A_SKETCH_CUT, {"label": machining.Label}))
    sketch = sketch_of(machining)
    if sketch is None:
        raise ValueError(translated(_NO_SKETCH))
    if len(sketch_users(sketch)) < 2:
        raise ValueError(translated(_NOT_SHARED, {"label": quoted_value(sketch.Label)}))
    with undoable(machining.Document, _INDEPENDENT_TITLE, own=transaction):
        copy = copy_sketch(sketch)
        set_sketch(machining, copy)
    return copy
