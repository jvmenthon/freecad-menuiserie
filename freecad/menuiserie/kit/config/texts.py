# SPDX-License-Identifier: LGPL-2.1-or-later
"""Marquage des textes du paquet ``kit`` pour l'extraction des traductions (ADR 0069).

``lupdate`` ne lit que les appels littéraux ``QT_TRANSLATE_NOOP("contexte", "texte")`` : le
paquet marque donc lui-même ses textes (``PAGE_TEXTS``, ``IMPORT_TEXTS``), l'atelier hôte n'a
plus à les recopier. Le contexte est celui de la fonction de traduction que l'hôte injecte
(« Menuiserie » ici) ; un autre atelier le remplace dans ce seul fichier.
"""

from __future__ import annotations

from typing import Final

__all__ = ["CONTEXT", "QT_TRANSLATE_NOOP"]

CONTEXT: Final = "Menuiserie"


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:
    """Marque ``text`` pour ``lupdate`` sans le traduire : la page le traduit à l'affichage."""
    del context
    return text
