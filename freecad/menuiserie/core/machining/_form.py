# SPDX-License-Identifier: LGPL-2.1-or-later
"""Champs du panneau « Percer » et « Découper » : quels réglages montrer, avec quels libellés et
quelles bornes (spécification § 7, maquette A de jv).

Module privé, pur (aucun Qt) : le panneau (``gui/task_panels/machining*``) n'a plus qu'à bâtir un
widget par champ. Chaque champ désigne une propriété de l'objet « Usinage » (mêmes noms que
:data:`~._properties.PROPERTY_DEFAULTS`) ; les valeurs du formulaire sont ce même
dictionnaire à plat (:mod:`._form_values`). Les libellés sont des gabarits français marqués pour
la traduction. Position, profondeur et série : :mod:`._form_layout`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining._anchor import Anchor
from freecad.menuiserie.core.machining._cutout_params import (
    CornerKind,
    CutoutFamily,
    NotchSide,
)
from freecad.menuiserie.core.machining._faces import Face
from freecad.menuiserie.core.machining._holes import (
    MAX_COUNTERSINK_DEG,
    MAX_DIAMETER_MM,
    MIN_COUNTERSINK_DEG,
    MIN_DIAMETER_MM,
    HoleFamily,
)
from freecad.menuiserie.core.machining._reference import SIZE_SLOTS
from freecad.menuiserie.core.machining._shapes import (
    MAX_ANGLE_DEG,
    MAX_SIDES,
    MAX_SIZE_MM,
    MIN_ANGLE_DEG,
    MIN_SIDES,
    MIN_SIZE_MM,
    ArcMode,
    ShapeKind,
)
from freecad.menuiserie.core.machining._sketch_cut import SKETCH_FAMILY, SketchPlacement

__all__ = [
    "ANCHOR_CHOICES",
    "AXIS_CHOICES",
    "FACE_ORDER",
    "FAMILY_CHOICES",
    "SHAPE_CHOICES",
    "Choices",
    "Field",
    "FieldKind",
    "Mode",
    "choice_field",
    "dimension_fields",
    "free_field",
    "shape_family",
]

Choices = tuple[tuple[str, str], ...]  # (valeur persistée, libellé à traduire)


class Mode(str, Enum):
    """Commande qui ouvre le panneau : « Percer » (perçages) ou « Découper » (découpes)."""

    DRILL = "drill"
    CUT = "cut"


class FieldKind(str, Enum):
    """Nature d'un champ : cote en mm, angle en degrés, nombre entier, case, liste, liste de points
    (un par ligne), coins cochés."""

    LENGTH = "length"
    ANGLE = "angle"
    COUNT = "count"
    FLAG = "flag"
    CHOICE = "choice"
    POINTS = "points"
    CORNERS = "corners"


@dataclass(frozen=True)
class Field:
    """Un champ du panneau : la propriété qu'il règle, son libellé (gabarit à traduire), sa nature,
    ses bornes, une précision affichée à côté (« 0 = isocèle ») et, pour une liste, ses choix.
    ``referable`` : la taille de la cote peut être celle d'une autre pièce (bouton ⌖, § 5 bis)."""

    prop: str
    label: str
    kind: FieldKind
    minimum: float = 0.0
    maximum: float = MAX_SIZE_MM
    hint: str = ""
    choices: Choices = ()
    referable: bool = False
    caption: str = ""  # précision ajoutée au libellé traduit (« (u) » d'une grille)


FAMILY_CHOICES: Final[dict[Mode, Choices]] = {
    Mode.DRILL: (
        (HoleFamily.HOLE.value, QT_TRANSLATE_NOOP("Menuiserie", "Trou")),
        (HoleFamily.COUNTERBORE.value, QT_TRANSLATE_NOOP("Menuiserie", "Trou lamé")),
        (HoleFamily.COUNTERSINK.value, QT_TRANSLATE_NOOP("Menuiserie", "Trou fraisé")),
    ),
    Mode.CUT: (
        (CutoutFamily.OPENING.value, QT_TRANSLATE_NOOP("Menuiserie", "Lumière")),
        (CutoutFamily.NOTCH.value, QT_TRANSLATE_NOOP("Menuiserie", "Encoche")),
        (CutoutFamily.EDGE_CUT.value, QT_TRANSLATE_NOOP("Menuiserie", "Découpe de bord")),
        (CutoutFamily.GROOVE.value, QT_TRANSLATE_NOOP("Menuiserie", "Rainure arrêtée")),
        (CutoutFamily.CORNER.value, QT_TRANSLATE_NOOP("Menuiserie", "Coin")),
        (SKETCH_FAMILY, QT_TRANSLATE_NOOP("Menuiserie", "Esquisse")),
    ),
}
# Familles dont la forme se choisit sur les vignettes.
_SHAPED: Final = frozenset({CutoutFamily.OPENING.value, CutoutFamily.EDGE_CUT.value})
# Vignettes de forme, dans l'ordre de la maquette A (l'Esquisse est la dernière, voir le panneau).
SHAPE_CHOICES: Final[Choices] = (
    (ShapeKind.RECTANGLE.value, QT_TRANSLATE_NOOP("Menuiserie", "Rectangle")),
    (ShapeKind.ROUND.value, QT_TRANSLATE_NOOP("Menuiserie", "Rond")),
    (ShapeKind.OBLONG.value, QT_TRANSLATE_NOOP("Menuiserie", "Oblong")),
    (ShapeKind.TRIANGLE.value, QT_TRANSLATE_NOOP("Menuiserie", "Triangle")),
)
# Retirés des vignettes (jv, 2026-12-10) : polygone, arc, secteur, points. Ils restent lus dans un
# document existant (la vignette n'est alors pas cochée) ; le contour libre est « Contour ».
# Faces dans l'ordre d'affichage ; leurs noms sont ``FACE_NAMES`` (``_text``).
FACE_ORDER: Final = (Face.Z_POS, Face.Z_NEG, Face.Y_POS, Face.Y_NEG, Face.X_POS, Face.X_NEG)
ANCHOR_CHOICES: Final[Choices] = (
    (Anchor.START.value, QT_TRANSLATE_NOOP("Menuiserie", "Du début")),
    (Anchor.CENTER.value, QT_TRANSLATE_NOOP("Menuiserie", "Centre")),
    (Anchor.END.value, QT_TRANSLATE_NOOP("Menuiserie", "De la fin")),
)
AXIS_CHOICES: Final[Choices] = (
    ("u", QT_TRANSLATE_NOOP("Menuiserie", "En {u}")),
    ("v", QT_TRANSLATE_NOOP("Menuiserie", "En {v}")),
)
_NOTCH_CHOICES: Final[Choices] = (
    (NotchSide.START_START.value, QT_TRANSLATE_NOOP("Menuiserie", "Coin : {u} début, {v} début")),
    (NotchSide.END_START.value, QT_TRANSLATE_NOOP("Menuiserie", "Coin : {u} fin, {v} début")),
    (NotchSide.START_END.value, QT_TRANSLATE_NOOP("Menuiserie", "Coin : {u} début, {v} fin")),
    (NotchSide.END_END.value, QT_TRANSLATE_NOOP("Menuiserie", "Coin : {u} fin, {v} fin")),
    (NotchSide.U_START.value, QT_TRANSLATE_NOOP("Menuiserie", "Bord : {u} début")),
    (NotchSide.U_END.value, QT_TRANSLATE_NOOP("Menuiserie", "Bord : {u} fin")),
    (NotchSide.V_START.value, QT_TRANSLATE_NOOP("Menuiserie", "Bord : {v} début")),
    (NotchSide.V_END.value, QT_TRANSLATE_NOOP("Menuiserie", "Bord : {v} fin")),
)
_CORNER_KINDS: Final[Choices] = (
    (CornerKind.ROUND.value, QT_TRANSLATE_NOOP("Menuiserie", "Arrondi")),
    (CornerKind.CHAMFER.value, QT_TRANSLATE_NOOP("Menuiserie", "Pan coupé")),
)
_ARC_MODES: Final[Choices] = (
    (ArcMode.CHORD.value, QT_TRANSLATE_NOOP("Menuiserie", "Corde et flèche")),
    (ArcMode.RADIUS.value, QT_TRANSLATE_NOOP("Menuiserie", "Rayon et angle")),
)


def _size(prop: str, label: str, *, hint: str = "") -> Field:
    """Cote d'une forme : de 1 mm à la borne des formes ; la longueur et la largeur d'une forme
    peuvent prendre la taille d'une autre pièce (:data:`SIZE_SLOTS`)."""
    return Field(
        prop, label, FieldKind.LENGTH, MIN_SIZE_MM, MAX_SIZE_MM, hint, referable=prop in SIZE_SLOTS
    )


def free_field(prop: str, label: str, hint: str = "") -> Field:
    """Cote qui peut être nulle (rayon d'angle, distance, marge)."""
    return Field(prop, label, FieldKind.LENGTH, 0.0, MAX_SIZE_MM, hint)


def _flag(prop: str, label: str) -> Field:
    return Field(prop, label, FieldKind.FLAG)


def choice_field(prop: str, label: str, choices: Choices) -> Field:
    return Field(prop, label, FieldKind.CHOICE, choices=choices)


_ROTATION: Final = Field(
    "ShapeRotation", QT_TRANSLATE_NOOP("Menuiserie", "Rotation"), FieldKind.ANGLE, -360.0, 360.0
)
_RADIUS_LENGTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Longueur")
_WIDTH: Final = QT_TRANSLATE_NOOP("Menuiserie", "Largeur")
_HOLE_DIAMETER: Final = Field(
    "Diameter",
    QT_TRANSLATE_NOOP("Menuiserie", "Diamètre"),
    FieldKind.LENGTH,
    MIN_DIAMETER_MM,
    MAX_DIAMETER_MM,
)


def _hole_fields(family: str) -> tuple[Field, ...]:
    """Réglages d'un perçage : diamètre, fond, lamage ou fraisure."""
    fields = [
        _HOLE_DIAMETER,
        _flag("Pointed", QT_TRANSLATE_NOOP("Menuiserie", "Fond en pointe (118°)")),
    ]
    if family == HoleFamily.COUNTERBORE.value:
        fields += [
            Field(
                "CounterboreDiameter",
                QT_TRANSLATE_NOOP("Menuiserie", "Diamètre du lamage"),
                FieldKind.LENGTH,
                0.0,
                MAX_DIAMETER_MM,
                QT_TRANSLATE_NOOP("Menuiserie", "0 = double du trou"),
            ),
            free_field(
                "CounterboreDepth",
                QT_TRANSLATE_NOOP("Menuiserie", "Profondeur du lamage"),
                QT_TRANSLATE_NOOP("Menuiserie", "0 = 3 mm"),
            ),
        ]
    if family == HoleFamily.COUNTERSINK.value:
        fields += [
            Field(
                "CountersinkDiameter",
                QT_TRANSLATE_NOOP("Menuiserie", "Diamètre de la fraisure"),
                FieldKind.LENGTH,
                0.0,
                MAX_DIAMETER_MM,
                QT_TRANSLATE_NOOP("Menuiserie", "0 = double du trou"),
            ),
            Field(
                "CountersinkAngle",
                QT_TRANSLATE_NOOP("Menuiserie", "Angle de la fraisure"),
                FieldKind.ANGLE,
                MIN_COUNTERSINK_DEG,
                MAX_COUNTERSINK_DEG,
            ),
        ]
    return tuple(fields)


def _arc_fields(values: dict[str, Any]) -> tuple[Field, ...]:
    mode = choice_field(
        "ShapeArcMode", QT_TRANSLATE_NOOP("Menuiserie", "Cotes de l'arc"), _ARC_MODES
    )
    if values["ShapeArcMode"] == ArcMode.RADIUS.value:
        return (mode, *_radius_angle())
    return (
        mode,
        _size("ShapeChord", QT_TRANSLATE_NOOP("Menuiserie", "Corde")),
        _size("ShapeSagitta", QT_TRANSLATE_NOOP("Menuiserie", "Flèche")),
    )


def _radius_angle() -> tuple[Field, ...]:
    return (
        _size("ShapeRadius", QT_TRANSLATE_NOOP("Menuiserie", "Rayon")),
        Field(
            "ShapeAngle",
            QT_TRANSLATE_NOOP("Menuiserie", "Angle"),
            FieldKind.ANGLE,
            MIN_ANGLE_DEG,
            MAX_ANGLE_DEG,
        ),
    )


def _shape_fields(values: dict[str, Any]) -> tuple[Field, ...]:
    """Cotes de la forme choisie, puis sa rotation."""
    kind = values["ShapeKind"]
    if kind == ShapeKind.RECTANGLE.value:
        shape: tuple[Field, ...] = (
            _size("ShapeLength", _RADIUS_LENGTH),
            _size("ShapeWidth", _WIDTH),
            free_field(
                "ShapeCornerRadius",
                QT_TRANSLATE_NOOP("Menuiserie", "Rayon d'angle"),
                QT_TRANSLATE_NOOP("Menuiserie", "0 = angle vif"),
            ),
        )
    elif kind == ShapeKind.ROUND.value:
        shape = (_size("ShapeDiameter", QT_TRANSLATE_NOOP("Menuiserie", "Diamètre")),)
    elif kind == ShapeKind.OBLONG.value:
        shape = (_size("ShapeLength", _RADIUS_LENGTH), _size("ShapeWidth", _WIDTH))
    elif kind == ShapeKind.TRIANGLE.value:
        shape = (
            _size("ShapeLength", QT_TRANSLATE_NOOP("Menuiserie", "Base")),
            _size("ShapeWidth", QT_TRANSLATE_NOOP("Menuiserie", "Hauteur")),
            Field(
                "ShapeApexOffset",
                QT_TRANSLATE_NOOP("Menuiserie", "Sommet"),
                FieldKind.LENGTH,
                -MAX_SIZE_MM,
                MAX_SIZE_MM,
                QT_TRANSLATE_NOOP("Menuiserie", "0 = isocèle"),
            ),
            _flag("ShapeRightAngle", QT_TRANSLATE_NOOP("Menuiserie", "Triangle rectangle")),
        )
    elif kind == ShapeKind.POLYGON.value:
        shape = (
            Field(
                "ShapeSides",
                QT_TRANSLATE_NOOP("Menuiserie", "Côtés"),
                FieldKind.COUNT,
                MIN_SIDES,
                MAX_SIDES,
            ),
            _size("ShapeDiameter", QT_TRANSLATE_NOOP("Menuiserie", "Diamètre")),
            _flag("ShapeAcrossFlats", QT_TRANSLATE_NOOP("Menuiserie", "Cote sur plats")),
        )
    elif kind == ShapeKind.ARC.value:
        shape = _arc_fields(values)
    elif kind == ShapeKind.SECTOR.value:
        shape = _radius_angle()
    else:
        shape = (
            Field(
                "ShapePoints",
                QT_TRANSLATE_NOOP("Menuiserie", "Points (x ; y ; rayon)"),
                FieldKind.POINTS,
            ),
        )
    return (*shape, _ROTATION)


def _notch_fields() -> tuple[Field, ...]:
    return (
        choice_field("NotchSide", QT_TRANSLATE_NOOP("Menuiserie", "Emplacement"), _NOTCH_CHOICES),
        _size("NotchLength", _RADIUS_LENGTH),
        _size("NotchWidth", _WIDTH),
        free_field(
            "NotchInnerRadius",
            QT_TRANSLATE_NOOP("Menuiserie", "Rayon intérieur"),
            QT_TRANSLATE_NOOP("Menuiserie", "0 = à la scie"),
        ),
    )


def _groove_fields() -> tuple[Field, ...]:
    return (
        choice_field("GrooveAlong", QT_TRANSLATE_NOOP("Menuiserie", "Sens"), AXIS_CHOICES),
        _size("GrooveWidth", _WIDTH),
        free_field(
            "GrooveStartDistance",
            QT_TRANSLATE_NOOP("Menuiserie", "Arrêt au début"),
            QT_TRANSLATE_NOOP("Menuiserie", "0 = ouverte"),
        ),
        free_field(
            "GrooveEndDistance",
            QT_TRANSLATE_NOOP("Menuiserie", "Arrêt à la fin"),
            QT_TRANSLATE_NOOP("Menuiserie", "0 = ouverte"),
        ),
        _flag("GrooveRoundEnds", QT_TRANSLATE_NOOP("Menuiserie", "Bouts ronds")),
    )


def _corner_fields(values: dict[str, Any]) -> tuple[Field, ...]:
    kind = choice_field("CornerKind", QT_TRANSLATE_NOOP("Menuiserie", "Façon"), _CORNER_KINDS)
    sizes: tuple[Field, ...]
    if values["CornerKind"] == CornerKind.ROUND.value:
        sizes = (_size("CornerRadius", QT_TRANSLATE_NOOP("Menuiserie", "Rayon")),)
    else:
        sizes = (
            _size("CornerDistanceU", QT_TRANSLATE_NOOP("Menuiserie", "Distance en {u}")),
            _size("CornerDistanceV", QT_TRANSLATE_NOOP("Menuiserie", "Distance en {v}")),
        )
    return (
        kind,
        *sizes,
        Field("Corners", QT_TRANSLATE_NOOP("Menuiserie", "Coins"), FieldKind.CORNERS),
    )


def shape_family(values: dict[str, Any]) -> bool:
    """Vrai si la famille de ``values`` se règle par une forme (vignettes de forme)."""
    return str(values["Family"]) in _SHAPED


def dimension_fields(values: dict[str, Any]) -> tuple[Field, ...]:
    """Champs de la rubrique « Cotes » pour la famille (et la forme) de ``values``, dans l'ordre
    d'affichage."""
    family = str(values["Family"])
    if family in {member.value for member in HoleFamily}:
        return _hole_fields(family)
    if family in _SHAPED:
        return _shape_fields(values)
    if family == SKETCH_FAMILY:
        # les cotes sont celles de l'esquisse (cotes nommées, panneau) ; « Sur cette pièce » la
        # tourne autour de son origine
        return (_ROTATION,) if values.get("SketchPlacement") == SketchPlacement.PART.value else ()
    if family == CutoutFamily.NOTCH.value:
        return _notch_fields()
    if family == CutoutFamily.GROOVE.value:
        return _groove_fields()
    return _corner_fields(values)
