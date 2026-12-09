# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages de la pièce seule (perçages, découpes) pour le tableau des usinages du plan de pièce.

Un usinage de l'objet « Usinage » (ADR 0083) n'est pas un assemblage : il n'a ni plan de formes
à mesurer ni autre pièce, sa description (:class:`Drilling` ou :class:`Cutout`) dit tout. La
ligne est donc écrite d'après elle, en mots de menuisier, sur sa face nommée : un trou lamé ou
fraisé (plusieurs formes) et une série font une seule ligne.
"""

from __future__ import annotations

from collections.abc import Callable

from freecad.menuiserie.core.drawing._joint_notes import NoteLine
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import Cutout, Drilling, PartSize, machining_text

__all__ = ["tooling_line"]

_NAMED = QT_TRANSLATE_NOOP("Menuiserie", "{label} : {text}")
_PLAIN = QT_TRANSLATE_NOOP("Menuiserie", "{text}")


def tooling_line(
    label: str,
    description: Drilling | Cutout,
    size: PartSize,
    translate: Callable[[str], str] = str,
) -> NoteLine:
    """Ligne du tableau des usinages pour ``description`` sur la pièce de cotes ``size`` :
    (gabarit à traduire, valeurs). ``label`` : nom donné à l'usinage par l'utilisateur, vide
    pour n'écrire que l'usinage. ``translate`` traduit les mots du texte (déjà traduit dans
    ``values["text"]``)."""
    text = machining_text(description, translate, size)
    if label:
        return _NAMED, {"label": label, "text": text}
    return _PLAIN, {"text": text}
