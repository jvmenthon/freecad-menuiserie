# SPDX-License-Identifier: LGPL-2.1-or-later
"""Règles de répétition inscrites dans les crochets des proxys de base (ADR 0081).

Les proxys des pièces, de l'ensemble, de la répétition et de l'assemblage ne connaissent pas les
copies d'une répétition : ce module, importé par ``features/__init__.py``, y inscrit les règles de
``repeat_links``, ``repeat_stop``, ``repeat_stop_raw`` et ``repeat_joints``. Elles passent avant
celles de l'ensemble (``priority`` négative) : à la suppression d'une pièce, ses copies sont
dissociées avant que les voisines d'ensemble soient reliées sans elle.
"""

from __future__ import annotations

from freecad.menuiserie.features.hooks import FURNITURE, JOINTS, PARTS, REPEATS
from freecad.menuiserie.features.repeat_joints import joint_removed, restored
from freecad.menuiserie.features.repeat_links import part_removed, release_copies, repeat_removed
from freecad.menuiserie.features.repeat_stop import follow_stops
from freecad.menuiserie.features.repeat_stop_raw import restore_raw_stops

__all__ = ["BEFORE_FURNITURE"]

BEFORE_FURNITURE = -10

PARTS.removed.register(part_removed, priority=BEFORE_FURNITURE)  # dernière copie, copies dissociées
FURNITURE.removed.register(part_removed, priority=BEFORE_FURNITURE)  # idem pour un ensemble
FURNITURE.released.register(release_copies)  # ses copies sont dissociées avant sa suppression
REPEATS.restored.register(restore_raw_stops)  # butée sur une pièce usinée : elle vise la brute
REPEATS.executed.register(follow_stops)  # la longueur d'une ligne suit sa butée (ADR 0047)
REPEATS.removed.register(repeat_removed)  # ses copies sont supprimées avec elle
JOINTS.restored.register(restored)  # assemblage enfant d'une répétition : lecture seule (R-b2)
JOINTS.removed.register(joint_removed)  # ses enfants de répétition sont dissociés
