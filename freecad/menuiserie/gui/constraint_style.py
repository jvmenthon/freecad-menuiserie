# SPDX-License-Identifier: LGPL-2.1-or-later
"""Couleurs de l'état « entièrement contraint » dans la vue 3D (lot C-c de l'issue #317).

La forme prend la couleur « entièrement contraint » du Sketcher quand toutes ses cotes sont
fixées : on lit la préférence de FreeCAD (``User parameter:BaseApp/Preferences/View``, clé
``FullyConstrainedColor``, RGBA sur 32 bits, vert 0, 255, 0 par défaut dans ``ViewProviderSketch``
de FreeCAD 26.3) plutôt que d'en inventer une. Valeur illisible ou hors bornes : le vert.
"""

from __future__ import annotations

from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.selection_veil import rgb_of_packed

__all__ = ["FULLY_CONSTRAINED_DEFAULT", "fully_constrained_color"]

_VIEW_PARAMS: Final = "User parameter:BaseApp/Preferences/View"
_KEY: Final = "FullyConstrainedColor"
FULLY_CONSTRAINED_DEFAULT: Final = 0x00FF00FF  # vert, comme le Sketcher
_MAX_PACKED: Final = 0xFFFFFFFF


def fully_constrained_color() -> tuple[float, float, float]:
    """Couleur « entièrement contraint » choisie dans les préférences de FreeCAD (vert sinon)."""
    try:
        packed = int(App.ParamGet(_VIEW_PARAMS).GetUnsigned(_KEY, FULLY_CONSTRAINED_DEFAULT))
    except (AttributeError, TypeError, ValueError, RuntimeError):
        packed = FULLY_CONSTRAINED_DEFAULT
    if not 0 <= packed <= _MAX_PACKED:  # rgb_of_packed rendrait la couleur de sélection (bleu)
        packed = FULLY_CONSTRAINED_DEFAULT
    return rgb_of_packed(packed)
