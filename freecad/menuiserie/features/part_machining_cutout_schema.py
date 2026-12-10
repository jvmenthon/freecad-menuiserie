# SPDX-License-Identifier: LGPL-2.1-or-later
"""Schéma de l'objet « Usinage » (ADR 0083), partie des découpes : forme, encoche, rainure et coin.

Suite de :mod:`~.part_machining_schema` (propriétés communes, trou et série). Mêmes règles de
persistance (ADR 0003) : les noms et les valeurs des énumérations ne changent jamais.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import PROPERTY_DEFAULTS
from freecad.menuiserie.features.schema import ANGLE, DISTANCE, LENGTH, PropertySpec

__all__ = ["BOOL", "CUTOUT_PROPERTIES", "ENUM", "INT", "default_spec"]

ENUM: Final = "App::PropertyEnumeration"
BOOL: Final = "App::PropertyBool"
INT: Final = "App::PropertyInteger"


def default_spec(name: str, type_id: str, group: str, tooltip: str) -> PropertySpec:
    """Propriété ``name`` d'un usinage, à sa valeur par défaut (:data:`PROPERTY_DEFAULTS`)."""
    return PropertySpec(name, type_id, group, tooltip, default=PROPERTY_DEFAULTS[name])


CUTOUT_PROPERTIES: Final = (
    default_spec(
        "ShapeKind",
        ENUM,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Forme d'une lumière ou d'une découpe de bord : rectangle, rond, oblong, triangle, "
            "polygone, arc, secteur ou points.",
        ),
    ),
    default_spec(
        "ShapeAnchor",
        ENUM,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Point de la forme posé sur la position de l'usinage : centre, origine, milieu d'un "
            "côté ou coin.",
        ),
    ),
    default_spec(
        "ShapeRotation",
        ANGLE,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Rotation de la forme dans la face, autour de son point d'ancrage."
        ),
    ),
    default_spec(
        "ShapeLength",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Longueur du rectangle ou de l'oblong, base du triangle."
        ),
    ),
    default_spec(
        "ShapeWidth",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Largeur du rectangle ou de l'oblong, hauteur du triangle."
        ),
    ),
    default_spec(
        "ShapeCornerRadius",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Rayon des angles du rectangle (0 : angles vifs)."),
    ),
    default_spec(
        "ShapeDiameter",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Diamètre du rond, ou du cercle circonscrit d'un polygone régulier (cote sur plats "
            "si demandée).",
        ),
    ),
    default_spec(
        "ShapeApexOffset",
        DISTANCE,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Décalage du sommet du triangle par rapport au milieu de sa base (0 : isocèle).",
        ),
    ),
    default_spec(
        "ShapeRightAngle",
        BOOL,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Triangle rectangle : sommet au bout de la base."),
    ),
    default_spec(
        "ShapeSides",
        INT,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Nombre de côtés du polygone régulier (3 à 12)."),
    ),
    default_spec(
        "ShapeAcrossFlats",
        BOOL,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Polygone régulier coté sur plats au lieu du cercle circonscrit."
        ),
    ),
    default_spec(
        "ShapeArcMode",
        ENUM,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Cotes du segment de disque : corde et flèche, ou rayon et angle."
        ),
    ),
    default_spec(
        "ShapeChord",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Corde du segment de disque."),
    ),
    default_spec(
        "ShapeSagitta",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Flèche du segment de disque."),
    ),
    default_spec(
        "ShapeRadius",
        LENGTH,
        "Forme",
        QT_TRANSLATE_NOOP("App::Property", "Rayon du segment de disque ou du secteur."),
    ),
    default_spec(
        "ShapeAngle",
        ANGLE,
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property", "Angle du segment de disque ou du secteur (180° : demi-rond)."
        ),
    ),
    default_spec(
        "ShapePoints",
        "App::PropertyVectorList",
        "Forme",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Sommets du polygone par points : u et v dans le repère de la forme, rayon d'arrondi "
            "du sommet en z (0 : angle vif).",
        ),
    ),
    default_spec(
        "NotchLength",
        LENGTH,
        "Encoche",
        QT_TRANSLATE_NOOP("App::Property", "Longueur de l'encoche, sur le premier axe de la face."),
    ),
    default_spec(
        "NotchWidth",
        LENGTH,
        "Encoche",
        QT_TRANSLATE_NOOP("App::Property", "Largeur de l'encoche, sur le second axe de la face."),
    ),
    default_spec(
        "NotchInnerRadius",
        LENGTH,
        "Encoche",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Rayon des angles intérieurs de l'encoche, celui de la fraise (0 : à la scie).",
        ),
    ),
    default_spec(
        "NotchSide",
        ENUM,
        "Encoche",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Où s'ouvre l'encoche : un coin (ouverte sur deux bords) ou le milieu d'un bord.",
        ),
    ),
    default_spec(
        "GrooveWidth",
        LENGTH,
        "Rainure",
        QT_TRANSLATE_NOOP("App::Property", "Largeur de la rainure arrêtée."),
    ),
    default_spec(
        "GrooveStartDistance",
        LENGTH,
        "Rainure",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Distance du début de la rainure au bord de la pièce (0 : filante, bout ouvert).",
        ),
    ),
    default_spec(
        "GrooveEndDistance",
        LENGTH,
        "Rainure",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Distance de la fin de la rainure au bord de la pièce (0 : filante, bout ouvert).",
        ),
    ),
    default_spec(
        "GrooveRoundEnds",
        BOOL,
        "Rainure",
        QT_TRANSLATE_NOOP("App::Property", "Bouts ronds (demi-cercle) au lieu de bouts droits."),
    ),
    default_spec(
        "GrooveAlong",
        ENUM,
        "Rainure",
        QT_TRANSLATE_NOOP("App::Property", "Axe de la face le long duquel court la rainure."),
    ),
    default_spec(
        "CornerKind",
        ENUM,
        "Coin",
        QT_TRANSLATE_NOOP("App::Property", "Traitement des coins : pan coupé ou arrondi."),
    ),
    default_spec(
        "CornerRadius",
        LENGTH,
        "Coin",
        QT_TRANSLATE_NOOP("App::Property", "Rayon de l'arrondi des coins."),
    ),
    default_spec(
        "CornerDistanceU",
        LENGTH,
        "Coin",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Distance du pan coupé le long du premier axe de la face, depuis le coin.",
        ),
    ),
    default_spec(
        "CornerDistanceV",
        LENGTH,
        "Coin",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Distance du pan coupé le long du second axe de la face, depuis le coin.",
        ),
    ),
    default_spec(
        "Corners",
        "App::PropertyStringList",
        "Coin",
        QT_TRANSLATE_NOOP(
            "App::Property",
            "Coins traités : début ou fin du premier axe, puis du second (par exemple « u-v+ »).",
        ),
    ),
)
