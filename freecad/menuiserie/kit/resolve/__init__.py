# SPDX-License-Identifier: LGPL-2.1-or-later
"""Résolveur générique de blocs contre des blocs, en Python pur (ADR 0074).

Réutilisable par tout atelier qui pose des blocs contre des blocs. Plus strict que
``kit.config`` : aucun import de FreeCAD, de Qt ni de ``freecad.menuiserie`` hors de
``freecad.menuiserie.kit.resolve`` (un test le vérifie).

- :mod:`.model` : faces, liens avec écart, soudures, rigidités, blocages, écarts imposés,
  problème, actions (``Move``, ``Resize``), ``Conflict``, ``Solution`` et ``LoopPolicy`` ;
- :mod:`.partition` : union-find à valeurs et écarts relatifs, déterministe ;
- :mod:`.axis` : résolution d'un axe (bouts libres, règle de boucle) ;
- :mod:`.solver` : ``solve``, qui résout les trois axes et applique les bornes des cotes.
"""

from .model import (
    ABOVE_MAX,
    AXIS_COUNT,
    AXIS_NAMES,
    BELOW_MIN,
    BLOCKED,
    NOT_POSITIVE,
    TWO_VALUES,
    Block,
    Conflict,
    Face,
    FaceLink,
    Imposed,
    LoopPolicy,
    Move,
    Piece,
    Problem,
    Resize,
    Rigidity,
    Side,
    Solution,
    Weld,
    family_links,
)
from .solver import solve

__all__ = [
    "ABOVE_MAX",
    "AXIS_COUNT",
    "AXIS_NAMES",
    "BELOW_MIN",
    "BLOCKED",
    "NOT_POSITIVE",
    "TWO_VALUES",
    "Block",
    "Conflict",
    "Face",
    "FaceLink",
    "Imposed",
    "LoopPolicy",
    "Move",
    "Piece",
    "Problem",
    "Resize",
    "Rigidity",
    "Side",
    "Solution",
    "Weld",
    "family_links",
    "solve",
]
