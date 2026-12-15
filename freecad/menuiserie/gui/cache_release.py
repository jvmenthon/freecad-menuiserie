# SPDX-License-Identifier: LGPL-2.1-or-later
"""Libère les caches de formes à la fermeture du dernier document (audit du 2026-12-06, F7).

Le cache des pièces usinées (formes OCC) et celui des plans d'assemblage sont bornés mais ne se
vidaient que dans les tests : fermer un document ne libérait rien. Un observateur, posé à
l'activation de l'atelier et retiré à sa désactivation (ADR 0007), les vide quand le dernier
document se ferme (ou quand l'atelier est quitté sans document ouvert : un document fermé depuis
un autre atelier n'est pas vu). Tant qu'un autre document est ouvert, les caches restent (leurs clés
portent la forme, pas le document : la copie d'un document reste valable dans un autre).
"""

from __future__ import annotations

import traceback
from collections.abc import Collection
from typing import Any

import FreeCAD as App

from freecad.menuiserie.features.joint_material import reset_material_warnings
from freecad.menuiserie.features.joints.plan_cache import reset_plan_cache
from freecad.menuiserie.features.machined_cache import reset_machined_cache

__all__ = ["CacheRelease", "install", "is_last_document", "release_caches", "uninstall"]


def is_last_document(closing: str, open_names: Collection[str]) -> bool:
    """Vrai si le document ``closing`` est le seul ouvert (qu'il figure encore dans
    ``open_names`` ou non : FreeCAD notifie avant ou après le retrait)."""
    return all(name == closing for name in open_names)


def release_caches() -> None:
    """Vide le cache des pièces usinées, celui des plans d'assemblage et la mémoire des
    avertissements de matière manquante."""
    reset_machined_cache()
    reset_plan_cache()
    reset_material_warnings()


class CacheRelease:
    """Observateur de documents : vide les caches à la fermeture du dernier document. Une erreur
    est écrite dans la vue rapport, jamais relancée dans la notification de FreeCAD."""

    def __init__(self) -> None:
        self._installed = False

    @property
    def installed(self) -> bool:
        """Vrai si l'observateur est posé."""
        return self._installed

    def install(self) -> None:
        """Pose l'observateur (sans effet s'il l'est déjà)."""
        if not self._installed:
            App.addDocumentObserver(self)
            self._installed = True

    def uninstall(self) -> None:
        """Retire l'observateur (sans effet s'il ne l'est pas). Si aucun document n'est ouvert à
        cet instant, les caches sont vidés : un dernier document fermé depuis un autre atelier
        n'a pas été vu (revue de la PR #303, sécurité m6)."""
        if self._installed:
            self._installed = False
            App.removeDocumentObserver(self)
            if not App.listDocuments():
                release_caches()

    def slotDeletedDocument(self, doc: Any) -> None:
        """Document fermé : si c'était le dernier, les caches sont vidés."""
        try:
            if is_last_document(doc.Name, list(App.listDocuments())):
                release_caches()
        except Exception:  # pylint: disable=broad-exception-caught
            App.Console.PrintError(traceback.format_exc())


_RELEASE = CacheRelease()


def install() -> None:
    """Pose l'observateur (atelier activé)."""
    _RELEASE.install()


def uninstall() -> None:
    """Retire l'observateur (atelier désactivé)."""
    _RELEASE.uninstall()
