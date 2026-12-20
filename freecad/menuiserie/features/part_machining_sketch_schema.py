# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie de la découpe par esquisse (lot U-f,
spécification § 4.2 et § 4.3) : ``Version`` 4 de l'usinage.

``Sketch`` est un ``App::PropertyLinkGlobal`` vers une esquisse ``Sketcher::SketchObject`` (portée
globale, comme les références du lot U-b2 : l'esquisse peut être rangée dans un autre Std Part ou
un corps sans « Links go out of the allowed scope »). Le lien se pose sur l'esquisse entière,
jamais sur un de ses éléments (aucun numéro, ADR 0056). Le nom de la propriété ne change jamais
(ADR 0003) ; ajoutée vide à la migration depuis la version 3.

``SketchPlacement`` (``Version`` 7, ADR 0089) est la pose du contour : ``drawn`` (« Comme
dessinée », le contour est posé par les ``Placement`` globaux) ou ``part`` (« Sur cette pièce » :
l'origine de l'esquisse est posée au point (u, v) de la face, par les cotes ancrées et
``ShapeRotation`` de l'usinage). Valeurs persistées, jamais renommées ; ajoutée à la migration
depuis la version 6 avec ``drawn`` : aucun document existant ne change.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.part_machining_cutout_schema import ENUM, default_spec
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["PLACEMENT", "SKETCH", "SKETCH_PROPERTIES"]

SKETCH: Final = "Sketch"
PLACEMENT: Final = "SketchPlacement"

SKETCH_PROPERTIES: Final = (
    PropertySpec(
        SKETCH,
        "App::PropertyLinkGlobal",
        "Esquisse",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Esquisse dont le contour fermé est découpé dans la pièce (les contours intérieurs "
            "sont des îlots de matière) ; comme dessinée, elle doit être parallèle à une face de "
            "la pièce.",
        ),
    ),
    default_spec(
        PLACEMENT,
        ENUM,
        "Esquisse",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pose du contour de l'esquisse : « drawn » (comme dessinée) le pose à sa place dans "
            "l'espace, parallèle à une face ; « part » (sur cette pièce) pose l'origine de "
            "l'esquisse au point de la face donné par la position et la rotation de l'usinage.",
        ),
    ),
)
