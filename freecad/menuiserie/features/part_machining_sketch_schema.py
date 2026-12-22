# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie de la découpe par esquisse (lot U-f,
spécification § 4.2 et § 4.3) : ``Version`` 4 de l'usinage.

``Sketch`` est un ``App::PropertyLinkGlobal`` vers une esquisse ``Sketcher::SketchObject`` (portée
globale, comme les références du lot U-b2 : l'esquisse peut être rangée dans un autre Std Part ou
un corps sans « Links go out of the allowed scope »). Le lien se pose sur l'esquisse entière,
jamais sur un de ses éléments (aucun numéro, ADR 0056). Le nom de la propriété ne change jamais
(ADR 0003) ; ajoutée vide à la migration depuis la version 3.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.features.schema import PropertySpec

__all__ = ["SKETCH", "SKETCH_PROPERTIES"]

SKETCH: Final = "Sketch"

SKETCH_PROPERTIES: Final = (
    PropertySpec(
        SKETCH,
        "App::PropertyLinkGlobal",
        "Esquisse",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Esquisse dont le contour fermé est découpé dans la pièce (les contours intérieurs "
            "sont des îlots de matière) ; elle doit être parallèle à une face de la pièce.",
        ),
    ),
)
