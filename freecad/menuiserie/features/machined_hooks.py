# SPDX-License-Identifier: LGPL-2.1-or-later
"""Libellé de la pièce usinée inscrit dans le crochet des libellés de pièce (ADR 0081).

``part_labels`` (utilisé par les proxys de base) ne connaît pas la pièce usinée, dont le module
importe lui-même ``part_labels`` : ce module, importé par ``features/__init__.py``, y inscrit
``sync_machined_label``.
"""

from __future__ import annotations

from freecad.menuiserie.features.machined_part import sync_machined_label
from freecad.menuiserie.features.part_labels import LABEL_DEPENDENTS

LABEL_DEPENDENTS.register(sync_machined_label)  # avant les assemblages (``sync_joint_labels``)
