# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie du contour modifiable (lot U-g, spécification
§ 5 ter) : ``Version`` 5 de l'usinage.

Le contour réutilise ``ShapePoints`` (décalage sur u, décalage sur v, rayon d'arrondi de chaque
sommet) et ``Face`` ; ``ContourAnchors`` y ajoute la référence de chaque point sur chaque axe, une
chaîne ``début:fin`` par point (« start:end » : u depuis le début, v depuis la fin ; ``start``,
``center`` ou ``end``). Le nom de la propriété ne change jamais (ADR 0003) ; ajoutée vide à la
migration depuis la version 4 (un point sans référence est ancré sur le début de l'axe).
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["CONTOUR_ANCHORS", "CONTOUR_PROPERTIES"]

CONTOUR_ANCHORS: Final = "ContourAnchors"

CONTOUR_PROPERTIES: Final = (
    PropertySpec(
        CONTOUR_ANCHORS,
        "App::PropertyStringList",
        "Contour",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Références des points du contour, un « u:v » par point de « Sommets » : début "
            "(start), milieu (center) ou fin (end) de chaque axe de la face ; le décalage du "
            "point se mesure depuis cette référence.",
        ),
    ),
)
