# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lien entre une face de l'hôte et une face de l'invitée, déclaré par chaque assemblage
(ADR 0074, spécification « Réparer les assemblages », § 4.4). Module privé.

Les faces sont désignées par leur sens dans le repère local de chaque pièce brute (``+X``,
``-Z``…), jamais par un nom d'élément (ADR 0056).
"""

from __future__ import annotations

from dataclasses import dataclass

from freecad.menuiserie.core.geometry import Axis

__all__ = ["LocalLink"]


@dataclass(frozen=True)
class LocalLink:
    """Face de l'hôte et face de l'invitée qui se déplacent ensemble le long de leur normale quand
    l'une d'elles bouge. ``gap`` est leur écart d'origine (mm, 0 au contact ou à fleur), purement
    informatif : le résolveur travaille en déplacements et ne le lit pas.

    Un lien facultatif n'est appliqué que s'il ne crée pas de conflit.
    """

    host_face: Axis
    guest_face: Axis
    gap: float = 0.0
    optional: bool = False
