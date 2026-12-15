# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblages (J3) : stratégies de calcul pur, une par type, derrière un protocole commun.

Ce module est une façade : il ré-exporte l'API publique des sous-modules et ne contient
aucune logique. Les stratégies s'obtiennent par :func:`strategy_for` ; les paramètres sont
dans les modules publics de chaque type (``core.joints.mortise_tenon``…). Chaque stratégie
renvoie un :class:`JointPlan` (ajouts et enlèvements dans le repère local de chaque pièce)
ou lève :class:`JointError` (gabarit traduisible).
"""

from __future__ import annotations

from freecad.menuiserie.core.geometry import JointError
from freecad.menuiserie.core.joints._base import (
    MAX_ANGLE_DEG,
    MAX_INPUT_SPACING_MM,
    MAX_PLAN_SOLIDS,
    MIN_INPUT_SPACING_MM,
    MIN_WALL_MM,
    Bevel,
    JointKind,
    JointPlan,
    JointStrategy,
    mm_round,
    mm_text,
)
from freecad.menuiserie.core.joints._link_types import LocalLink
from freecad.menuiserie.core.joints._links import coplanar_links
from freecad.menuiserie.core.joints._notes import (
    MIN_NOTE_ANGLE_DEG,
    NOTE_TRANSLATED_KEYS,
    NoteLine,
    NoteSource,
    note_lines_of,
    note_number,
)
from freecad.menuiserie.core.joints._outline import reset_outline_cache
from freecad.menuiserie.core.joints._registry import strategy_for
from freecad.menuiserie.core.joints._roles import guess_roles

__all__ = [
    "MAX_ANGLE_DEG",
    "MAX_INPUT_SPACING_MM",
    "MAX_PLAN_SOLIDS",
    "MIN_INPUT_SPACING_MM",
    "MIN_NOTE_ANGLE_DEG",
    "MIN_WALL_MM",
    "NOTE_TRANSLATED_KEYS",
    "Bevel",
    "JointError",
    "JointKind",
    "JointPlan",
    "JointStrategy",
    "LocalLink",
    "NoteLine",
    "NoteSource",
    "coplanar_links",
    "guess_roles",
    "mm_round",
    "mm_text",
    "note_lines_of",
    "note_number",
    "reset_outline_cache",
    "strategy_for",
]
