# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages recopiés sans effet : avertissement du panneau « Répéter » (ADR 0090). Lecture seule."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Slot
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import is_furniture
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.part_machining import machining_solids
from freecad.menuiserie.features.part_machining_create import machinings_of
from freecad.menuiserie.features.part_machining_footprint_schema import THROUGH_PARTS
from freecad.menuiserie.features.repeat import copies_of, is_copy
from freecad.menuiserie.features.repeat_machining_link import origin_of

__all__ = ["ineffective_warning"]

_INEFFECTIVE_ONE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "1 usinage recopié est sans effet : la pièce qu'il suit n'est pas répétée et sa copie en est "
    "trop loin.",
)
_INEFFECTIVE_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{count} usinages recopiés sont sans effet : la pièce qu'ils suivent n'est pas répétée et "
    "leur copie en est trop loin.",
)


def _follows_fixed_part(child: DocumentObject) -> bool:
    """Vrai si ``child`` suit une pièce que sa répétition ne copie pas (référence ou empreinte)."""
    targets: list[DocumentObject] = [
        link[0] for slot in Slot if (link := getattr(child, slot.link_property)) and link[0]
    ]
    targets.extend(getattr(child, THROUGH_PARTS))
    repeat = child.Part.Repeat
    return any(not is_copy(item) or item.Repeat != repeat for item in targets)


def _is_ineffective(child: DocumentObject) -> bool:
    try:
        return not machining_solids(child)
    except ValueError:
        return True


def ineffective_warning(repeat: DocumentObject) -> str:
    """Avertissement traduit des usinages recopiés sans effet parce qu'ils suivent une pièce que
    ``repeat`` ne copie pas (référence hors de portée, empreinte qui ne touche plus), vide s'il n'y
    en a pas. Lecture seule, pour le panneau, après le recalcul."""
    count = sum(_is_ineffective(child) for child in _fixed_followers(repeat))
    if not count:
        return ""
    return translated(_INEFFECTIVE_ONE if count == 1 else _INEFFECTIVE_MANY, {"count": str(count)})


def _fixed_followers(repeat: DocumentObject) -> Iterable[DocumentObject]:
    """Usinages recopiés de ``repeat`` qui suivent une pièce fixe (les autres sont possibles
    partout où l'original l'est)."""
    for copy in copies_of(repeat):
        if not is_furniture(copy):
            for item in machinings_of(copy):
                if origin_of(item) is not None and _follows_fixed_part(item):
                    yield item
