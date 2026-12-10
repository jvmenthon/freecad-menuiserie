# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinages de la pièce seule dans le tableau des usinages du plan de pièce (ADR 0083, lot U-e).

Chaque objet « Usinage » (perçage ou découpe, série comprise) de la pièce donne une ligne en mots
de menuisier, sur sa face nommée (Parement, Contre-parement, Chant 1 et 2, Bout 1 et 2). Les
solides sont déjà dans la forme de la pièce usinée : les vues les montrent sans autre dessin.
"""

from __future__ import annotations

from freecad.menuiserie.core.drawing import NoteLine, tooling_line
from freecad.menuiserie.core.machining import MachiningError, PartSize
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translate_text, translated
from freecad.menuiserie.features.part_machining import LABEL
from freecad.menuiserie.features.part_machining_create import described_machinings
from freecad.menuiserie.features.part_machining_footprint import FOOTPRINT_LABEL

__all__ = ["tooling_notes"]


def _named(label: str) -> str:
    """Libellé d'un usinage s'il a été changé, vide pour le nom par défaut (« Usinage »,
    « Empreinte », « Usinage001 ») qui n'apprend rien."""
    defaults = (LABEL, translated(LABEL), FOOTPRINT_LABEL, translated(FOOTPRINT_LABEL))
    return "" if label.rstrip("0123456789") in defaults else label


def tooling_notes(blank: DocumentObject, size: tuple[float, float, float]) -> list[NoteLine]:
    """Une ligne par usinage possible de la pièce ``blank`` de cotes ``size`` (longueur,
    largeur, épaisseur), dans l'ordre de la liste des usinages."""
    try:
        part_size = PartSize(*size)
    except MachiningError:
        return []
    return [
        tooling_line(_named(str(item.Label)), description, part_size, translate_text)
        for item, description in described_machinings(blank)
    ]
