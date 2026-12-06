# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ouverture automatique du panneau « Structure » (ADR 0046), sans FreeCAD ni Qt."""

from __future__ import annotations

__all__ = ["should_open_by_default", "should_resume"]


def should_open_by_default(*, closed_by_user: bool, exists: bool, enabled: bool = True) -> bool:
    """Vrai si le panneau doit s'ouvrir seul à l'activation de l'atelier : ouverture automatique
    réglée (``enabled``, réglage de l'atelier), ni fermé volontairement par l'utilisateur
    (réglage mémorisé), ni déjà créé (ouvert, ou masqué par lui : pas de doublon)."""
    return enabled and not closed_by_user and not exists


def should_resume(*, suspended: bool, closed_by_user: bool) -> bool:
    """Vrai si le panneau, masqué par l'atelier quittant le premier plan (ADR 0046, « Panneau lié
    à l'atelier actif »), doit se rouvrir au retour dans l'atelier : il était ouvert quand
    l'atelier a été quitté (``suspended``) et l'utilisateur ne l'a pas fermé depuis."""
    return suspended and not closed_by_user
