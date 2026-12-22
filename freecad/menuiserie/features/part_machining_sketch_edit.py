# SPDX-License-Identifier: LGPL-2.1-or-later
"""Esquisse d'une découpe libre : cotes nommées et esquisse neuve posée sur une face de la brute
(spécification § 4.3, ADR 0083, lot U-f).

Les cotes nommées sont les contraintes **pilotantes** de l'esquisse qui portent un nom
(``largeur``, ``rayon``…) : le panneau les montre et les règle par ``setDatum``, comme dans
l'éditeur de l'esquisse. L'esquisse neuve est rattachée (``Support`` et ``MapMode`` « FlatFace »)
à la face de la **brute** : jamais à la pièce usinée (boucle) ; seule une pièce en boîte a des
faces numérotées connues, une pièce en bois de forme libre n'en a pas (reste du lot U-f).
"""

from __future__ import annotations

import math
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import DatumKind, Face, SketchDatum, datum_kind
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.part_machining_frames import placement_in_host
from freecad.menuiserie.features.part_machining_sketch import SKETCH_TYPE, is_sketch
from freecad.menuiserie.features.shaped_part import is_shaped_part

__all__ = ["SKETCH_LABEL", "copy_sketch_to", "datums_of", "new_sketch", "set_datum"]

SKETCH_LABEL: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Esquisse de découpe"
)  # libellé d'un objet neuf

_COPY_LABEL: Final = QT_TRANSLATE_NOOP("Menuiserie", "{label} (copie)")

# Numéro de la face d'une boîte ``Part.makeBox`` (x = 0, x = L, y = 0, y = W, z = 0, z = H) : c'est
# la boîte de la brute (``box_of``), dont la numérotation est celle d'OCC.
_BOX_FACE_NUMBER: Final = {
    Face.X_NEG: 1,
    Face.X_POS: 2,
    Face.Y_NEG: 3,
    Face.Y_POS: 4,
    Face.Z_NEG: 5,
    Face.Z_POS: 6,
}
_NOT_A_SKETCH: Final = QT_TRANSLATE_NOOP("Menuiserie", "« {label} » n'est pas une esquisse.")
_UNKNOWN_DATUM: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'esquisse « {sketch} » n'a pas de cote nommée « {name} »."
)
_REFUSED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'esquisse « {sketch} » refuse la cote « {name} » = {value} ({reason})."
)
_NOT_FINITE: Final = QT_TRANSLATE_NOOP("Menuiserie", "La valeur d'une cote doit être finie.")
_SHAPED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "« {label} » est une pièce en bois de forme libre : posez l'esquisse vous-même sur une de ses "
    "faces (Sketcher, rattachement à une face), puis choisissez-la.",
)
_UNITS: Final = {DatumKind.LENGTH: "mm", DatumKind.ANGLE: "deg"}


def datums_of(sketch: DocumentObject) -> list[SketchDatum]:
    """Cotes nommées de ``sketch`` : contraintes pilotantes (pas de référence) qui ont un nom,
    avec leur valeur en mm ou en degrés, dans l'ordre de l'esquisse. ``TypeError`` traduite si
    ``sketch`` n'est pas une esquisse."""
    if not is_sketch(sketch):
        raise TypeError(translated(_NOT_A_SKETCH, {"label": quoted_value(sketch)}))
    datums: list[SketchDatum] = []
    for constraint in sketch.Constraints:
        kind = datum_kind(str(constraint.Type))
        name = str(constraint.Name)
        if kind is None or not name or not getattr(constraint, "Driving", True):
            continue
        value = float(constraint.Value)
        datums.append(
            SketchDatum(name, kind, math.degrees(value) if kind is DatumKind.ANGLE else value)
        )
    return datums


def set_datum(sketch: DocumentObject, name: str, value: float) -> None:
    """Règle la cote nommée ``name`` de ``sketch`` à ``value`` (mm ou degrés) par ``setDatum``,
    sans recalcul ni transaction. ``ValueError`` traduite si la cote n'existe pas, si ``value``
    n'est pas finie ou si l'esquisse la refuse (conflit)."""
    found = {datum.name: datum for datum in datums_of(sketch)}
    params = {"sketch": quoted_value(sketch.Label), "name": quoted_value(name)}
    if name not in found:
        raise ValueError(translated(_UNKNOWN_DATUM, params))
    if not math.isfinite(value):
        raise ValueError(translated(_NOT_FINITE))
    quantity = App.Units.Quantity(f"{value:.9f} {_UNITS[found[name].kind]}")
    try:
        sketch.setDatum(name, quantity)
    except (ValueError, IndexError, RuntimeError) as error:
        raise ValueError(
            translated(_REFUSED, {**params, "value": f"{value:g}", "reason": str(error)})
        ) from error


def new_sketch(blank: DocumentObject, face: Face) -> DocumentObject:
    """Esquisse neuve rattachée à la face ``face`` de la pièce brute ``blank`` (``Support`` et
    ``MapMode`` « FlatFace »), rangée dans le conteneur de la pièce. Sans transaction ni recalcul.
    ``ValueError`` traduite pour une pièce en bois de forme libre (ses faces ne se numérotent
    pas d'avance)."""
    if is_shaped_part(blank):
        raise ValueError(translated(_SHAPED, {"label": quoted_value(blank.Label)}))
    sketch = blank.Document.addObject(SKETCH_TYPE, "Sketch")
    container = blank.getParentGeoFeatureGroup()
    if container is not None:
        container.addObject(sketch)
    support = "AttachmentSupport" if "AttachmentSupport" in sketch.PropertiesList else "Support"
    setattr(sketch, support, [(blank, f"Face{_BOX_FACE_NUMBER[face]}")])
    sketch.MapMode = "FlatFace"
    sketch.Label = translated(SKETCH_LABEL)
    return sketch


def copy_sketch_to(
    sketch: DocumentObject, host: DocumentObject, part: DocumentObject
) -> DocumentObject:
    """Copie libre de ``sketch`` (« {libellé} (copie) »), placée sur la pièce brute ``part`` comme
    ``sketch`` l'est sur ``host`` et rangée dans le conteneur de ``part`` ; sans rattachement.
    Sans transaction ni recalcul."""
    copy = sketch.Document.copyObject(sketch, False)
    for name in ("AttachmentSupport", "Support"):
        if name in copy.PropertiesList:
            setattr(copy, name, None)
    copy.MapMode = "Deactivated"
    container = part.getParentGeoFeatureGroup()
    if container is not None and copy.getParentGeoFeatureGroup() != container:
        container.addObject(copy)
    # repère du conteneur : ``part.Placement`` vu depuis le repère de ``part``
    copy.Placement = part.Placement.multiply(placement_in_host(sketch, host))
    copy.Label = translated(_COPY_LABEL, {"label": str(sketch.Label)})
    return copy
