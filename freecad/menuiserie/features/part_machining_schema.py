# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (``PartMachining``, ADR 0083) : propriétés, groupes, infobulles.

Un objet par usinage (série comprise) ; les noms des propriétés et les valeurs de leurs
énumérations (``PROPERTY_CHOICES`` de ``core/machining``) sont écrits dans les documents
(ADR 0003) :
ils ne changent jamais. Les valeurs par défaut sont celles de ``PROPERTY_DEFAULTS`` (trou Ø 8
débouchant, centré sur la face ``Z+``). Convention figée : « 0 = valeur par défaut ou débouchant »
pour ``Depth``, ``CounterboreDiameter``, ``CounterboreDepth``, ``CountersinkDiameter`` et
``StepU`` / ``StepV`` (0 : série répartie entre les marges). ``Version`` 2 ajoute les références à
une autre pièce (``PositionLinkU``, ``PositionLinkV``, ``LengthLink``, ``WidthLink``,
``LengthGap``, ``WidthGap``, ``ReferenceCache``) ; ``Version`` 3 ajoute l'empreinte de pièces
traversantes (``ThroughParts``, ``FootprintGap``, ``ThroughCount``, famille ``footprint``) ;
``Version`` 4 ajoute la découpe par esquisse (``Sketch``, famille ``sketch``) ; ``Version`` 5
ajoute le contour de la pièce (``ContourAnchors``, famille ``contour``) ; ``Version`` 6 ajoute
``FixedDimensions``, les noms des cotes fixées (ADR 0088) ; ``Version`` 7 ajoute
``SketchPlacement``, la pose du contour d'une découpe par esquisse (ADR 0089). Un usinage d'une
version plus ancienne reçoit les propriétés manquantes à leur valeur d'origine (aucune cote fixée :
toutes libres, les usinages déjà faits restent déplaçables à la souris ; esquisse « drawn » : posée
comme dessinée).
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import PROPERTY_DEFAULTS
from freecad.menuiserie.features.freecad_types import READ_ONLY
from freecad.menuiserie.features.part_machining_contour_schema import CONTOUR_PROPERTIES
from freecad.menuiserie.features.part_machining_cutout_schema import (
    BOOL,
    CUTOUT_PROPERTIES,
    ENUM,
    INT,
    default_spec,
)
from freecad.menuiserie.features.part_machining_footprint_schema import FOOTPRINT_PROPERTIES
from freecad.menuiserie.features.part_machining_reference_schema import REFERENCE_PROPERTIES
from freecad.menuiserie.features.part_machining_sketch_schema import SKETCH_PROPERTIES
from freecad.menuiserie.features.schema import (
    ANGLE,
    DISTANCE,
    LENGTH,
    PropertySpec,
    version_spec,
)

__all__ = ["MODEL_VERSION", "PROPERTIES", "PROPERTY_NAMES"]

MODEL_VERSION: Final = 7

PROPERTIES: Final = (
    PropertySpec(
        "Part",
        "App::PropertyLink",
        "Usinage",
        QT_TRANSLATE_NOOP("App::Property", "Pièce de bois brute que cet usinage perce ou découpe."),
        mode=READ_ONLY,
    ),
    default_spec(
        "Family",
        ENUM,
        "Usinage",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Famille de l'usinage : perçage (trou, trou lamé, trou fraisé) ou découpe (lumière, "
            "encoche, découpe de bord, rainure arrêtée, coin).",
        ),
    ),
    default_spec(
        "Face",
        ENUM,
        "Usinage",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Face usinée, dans le repère de la pièce (X : longueur, Y : largeur, Z : épaisseur). "
            "« Z+ » : parement, « Z- » : contre-parement, « Y± » : chants, « X± » : bouts.",
        ),
    ),
    default_spec(
        "Depth",
        LENGTH,
        "Usinage",
        QT_TRANSLATE_NOOP(
            "App::Property", "Profondeur de l'usinage depuis la face (0 : débouchant)."
        ),
    ),
    default_spec(
        "UReference",
        ENUM,
        "Position",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Référence de la position sur le premier axe de la face : début, centre ou fin.",
        ),
    ),
    default_spec(
        "UOffset",
        DISTANCE,
        "Position",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Décalage depuis la référence sur le premier axe de la face (vers l'intérieur de la "
            "pièce pour le début et la fin).",
        ),
    ),
    default_spec(
        "VReference",
        ENUM,
        "Position",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Référence de la position sur le second axe de la face : début, centre ou fin.",
        ),
    ),
    default_spec(
        "VOffset",
        DISTANCE,
        "Position",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Décalage depuis la référence sur le second axe de la face (vers l'intérieur de la "
            "pièce pour le début et la fin).",
        ),
    ),
    default_spec(
        "Diameter",
        LENGTH,
        "Trou",
        QT_TRANSLATE_NOOP("App::Property", "Diamètre du trou."),
    ),
    default_spec(
        "Pointed",
        BOOL,
        "Trou",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Fond du trou en pointe de foret (118°) au lieu d'un fond plat ; sans effet si le "
            "trou débouche.",
        ),
    ),
    default_spec(
        "CounterboreDiameter",
        LENGTH,
        "Trou",
        QT_TRANSLATE_NOOP(
            "App::Property", "Diamètre du lamage d'un trou lamé (0 : le double du trou)."
        ),
    ),
    default_spec(
        "CounterboreDepth",
        LENGTH,
        "Trou",
        QT_TRANSLATE_NOOP("App::Property", "Profondeur du lamage d'un trou lamé (0 : 3 mm)."),
    ),
    default_spec(
        "CountersinkDiameter",
        LENGTH,
        "Trou",
        QT_TRANSLATE_NOOP(
            "App::Property", "Diamètre de la fraisure d'un trou fraisé (0 : le double du trou)."
        ),
    ),
    default_spec(
        "CountersinkAngle",
        ANGLE,
        "Trou",
        QT_TRANSLATE_NOOP("App::Property", "Angle d'ouverture de la fraisure d'un trou fraisé."),
    ),
    *CUTOUT_PROPERTIES,
    default_spec(
        "SeriesKind",
        ENUM,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Répétition de l'usinage dans le même objet : un seul élément, une ligne ou une "
            "grille.",
        ),
    ),
    default_spec(
        "SeriesDirection",
        ENUM,
        "Série",
        QT_TRANSLATE_NOOP("App::Property", "Axe de la face le long duquel court une ligne."),
    ),
    default_spec(
        "CountU",
        INT,
        "Série",
        QT_TRANSLATE_NOOP("App::Property", "Nombre d'éléments sur le premier axe de la face."),
    ),
    default_spec(
        "StepU",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pas entre deux éléments sur le premier axe (0 : répartis entre les marges).",
        ),
    ),
    default_spec(
        "MarginStartU",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Centre du premier élément depuis le début du premier axe, si les éléments sont "
            "répartis (0 : même matière au bord qu'entre deux éléments).",
        ),
    ),
    default_spec(
        "MarginEndU",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Centre du dernier élément depuis la fin du premier axe, si les éléments sont "
            "répartis (0 : même matière au bord qu'entre deux éléments).",
        ),
    ),
    default_spec(
        "CountV",
        INT,
        "Série",
        QT_TRANSLATE_NOOP("App::Property", "Nombre d'éléments sur le second axe de la face."),
    ),
    default_spec(
        "StepV",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Pas entre deux éléments sur le second axe (0 : répartis entre les marges).",
        ),
    ),
    default_spec(
        "MarginStartV",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Centre du premier élément depuis le début du second axe, si les éléments sont "
            "répartis (0 : même matière au bord qu'entre deux éléments).",
        ),
    ),
    default_spec(
        "MarginEndV",
        LENGTH,
        "Série",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Centre du dernier élément depuis la fin du second axe, si les éléments sont "
            "répartis (0 : même matière au bord qu'entre deux éléments).",
        ),
    ),
    *REFERENCE_PROPERTIES,
    *FOOTPRINT_PROPERTIES,
    *SKETCH_PROPERTIES,
    *CONTOUR_PROPERTIES,
    PropertySpec(
        "FixedDimensions",
        "App::PropertyStringList",
        "Usinage",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Cotes fixées : tapées, en expression, référencées ou d'un préréglage (UOffset, "
            "VOffset, ShapeLength, ShapeRotation, ShapePoints[3].u…). Une cote fixée ne change "
            "pas à la souris ; les autres (liste vide : toutes) sont libres. Information seule : "
            "le calcul de la pièce n'en dépend pas.",
        ),
        mode=READ_ONLY,
    ),
    version_spec(
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Version du modèle de données de l'usinage, utilisée pour migrer les anciens fichiers.",
        ),
        MODEL_VERSION,
    ),
)
# Propriétés qui décrivent l'usinage (lues par ``description_from_values``).
PROPERTY_NAMES: Final = tuple(PROPERTY_DEFAULTS)
