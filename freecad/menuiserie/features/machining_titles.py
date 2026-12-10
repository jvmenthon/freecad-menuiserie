# SPDX-License-Identifier: LGPL-2.1-or-later
"""Titres des usinages (ADR 0083) : transactions de l'API et des panneaux de tâche, titre des
panneaux, libellé d'une empreinte neuve. Une seule source, pour que la façade publique et
l'interface restent d'accord et que la traduction ne soit écrite qu'une fois."""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP

__all__ = ["CUT_TITLE", "DRILL_TITLE", "FOOTPRINT_TITLE", "MODIFY_TITLE"]

DRILL_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Percer")
CUT_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Découper")
MODIFY_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Modifier l'usinage")
FOOTPRINT_TITLE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Empreinte")
