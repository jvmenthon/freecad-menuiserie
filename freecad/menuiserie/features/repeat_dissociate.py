# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dissocier toute une répétition (ADR 0067) : ses copies deviennent des pièces libres et la
répétition est supprimée. Utilisé par ``api.dissociate`` et par la réparation des assemblages
(ADR 0074, solution « Dissocier la répétition »). Ni transaction ni recalcul final : l'appelant
les gère. Aucun import de ``FreeCADGui``.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features import repeat_links
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture_bindings import report
from freecad.menuiserie.features.i18n import translated

__all__ = ["dissociate_repeat"]

_MAX_NAMED: Final = 5  # objets nommés au plus dans un avertissement
_STILL_CITED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » est dissociée et supprimée, mais d'autres objets la citaient (formule, lien) : "
    "{others}. Ces liens sont rompus ; corrigez-les ou annulez (Ctrl+Z).",
)


def dissociate_repeat(repeat: DocumentObject) -> None:
    """Dissocie toutes les copies de ``repeat`` (valeurs gardées, assemblages libérés, ensembles
    reliés) puis supprime la répétition. Un recalcul d'abord : les valeurs gardées sont celles des
    sources à jour. ``ValueError`` traduite si les liaisons forment un cycle avec une formule de
    l'utilisateur."""
    doc = repeat.Document
    doc.recompute()
    repeat_links.unlink_repeat(repeat)
    _warn_still_cited(repeat)
    doc.removeObject(repeat.Name)  # plus aucune copie liée : rien n'est supprimé avec elle


def _warn_still_cited(rep: DocumentObject) -> None:
    """Avertit si d'autres objets que le conteneur de ``rep`` la citent encore (formule d'un
    tableur, lien d'un autre atelier) : sa suppression romprait leurs liens sans le dire. Ces
    objets ne sont jamais modifiés."""
    others = [obj for obj in rep.InList if rep not in (getattr(obj, "Group", None) or ())]
    if not others:
        return
    labels = list(dict.fromkeys(f"« {quoted_value(obj.Label)} »" for obj in others))
    shown = labels[:_MAX_NAMED] + (["…"] if len(labels) > _MAX_NAMED else [])
    report(
        [translated(_STILL_CITED, {"label": quoted_value(rep.Label), "others": ", ".join(shown)})]
    )
