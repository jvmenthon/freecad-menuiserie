# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinage d'une pièce : perçage ou découpe (spécification « Découpes et perçages », ADR 0083).

Un :class:`PartMachining` décrit un usinage (série comprise) d'une pièce de bois **brute** :
famille, face du repère local, cotes ancrées, profondeur, forme et paramètres de famille, série.
Sa forme est vide : il ne fait que décrire ses solides, que la pièce usinée
(:mod:`freecad.menuiserie.features.machined_part`) soustrait de la brute, après les assemblages.
``execute()`` ne vérifie que les bornes : un usinage impossible est signalé dans la vue rapport et
la pièce usinée est calculée sans lui (comme une arête perdue, ADR 0063), jamais en erreur.
Contrat de persistance (ADR 0003) : le chemin de ce module, le nom de la classe et les noms des
propriétés sont écrits dans les documents ; ils ne changent jamais.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, ClassVar, Final

import FreeCAD as App
import Part

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    PROPERTY_CHOICES,
    PROPERTY_DEFAULTS,
    ContourCut,
    Description,
    Footprint,
    PartSize,
    SketchCut,
    description_from_values,
    description_solids,
    is_contour_family,
    is_drilling_family,
    is_footprint_family,
    is_sketch_family,
    values_from_description,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features import schema
from freecad.menuiserie.features.freecad_types import (
    DocumentObject,
    StatelessProxy,
    has_expression,
    proxy_is,
)
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.part_machining_contour import contour_solid
from freecad.menuiserie.features.part_machining_footprint import (
    read_footprint,
    report_footprint,
    through_labels,
)
from freecad.menuiserie.features.part_machining_frames import part_size
from freecad.menuiserie.features.part_machining_refs import (
    apply_references,
    has_references,
    remember_references,
    report_lost_references,
    resolve_references,
)
from freecad.menuiserie.features.part_machining_schema import (
    MODEL_VERSION,
    PROPERTIES,
    PROPERTY_NAMES,
)
from freecad.menuiserie.features.part_machining_sketch import sketch_label, sketch_solid
from freecad.menuiserie.features.solids import MachiningSolid

__all__ = [
    "LABEL",
    "MODEL_VERSION",
    "OBJECT_NAME",
    "PartMachining",
    "description_of_machining",
    "effective_values",
    "is_contour",
    "is_drilling",
    "is_footprint",
    "is_part_machining",
    "is_sketch_cut",
    "machining_solids",
    "read_values",
    "referenced_description",
    "write_values",
]

OBJECT_NAME: Final = "PartMachining"
NOUN: Final = QT_TRANSLATE_NOOP("Menuiserie", "Usinage")
LABEL: Final = NOUN  # libellé par défaut d'un usinage neuf

_NO_PART: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage sans pièce : la pièce de bois a été supprimée."
)
_IGNORED: Final = QT_TRANSLATE_NOOP("Menuiserie", "L'usinage « {label} » est ignoré : {message}")
_POINTS: Final = "ShapePoints"
_SAME_VALUE: Final = 1e-6


class PartMachining(StatelessProxy):
    """Proxy du FeaturePython « usinage ». Chemin de module figé (ADR 0003), sans état."""

    TYPE: ClassVar[str] = "Menuiserie::PartMachining"
    VERSION: ClassVar[int] = MODEL_VERSION

    def __init__(self, obj: DocumentObject) -> None:
        """Ajoute les propriétés de l'usinage, à leurs valeurs par défaut."""
        obj.Proxy = self
        schema.add_missing_properties(obj, PROPERTIES, choices=PROPERTY_CHOICES)
        schema.apply_editor_modes(obj, PROPERTIES)

    def onDocumentRestored(self, obj: DocumentObject) -> None:
        """Version et types des propriétés contrôlés, migration, énumérations et modes
        d'édition (ADR 0003)."""
        schema.restore_schema(obj, PROPERTIES, self.VERSION, NOUN, PROPERTY_CHOICES)
        schema.restore_choices(obj, PROPERTY_CHOICES)

    def execute(self, obj: DocumentObject) -> None:
        """Forme vide ; contrôle seulement que l'usinage est possible. Un usinage impossible
        (hors bornes, entièrement hors de la pièce, pièce supprimée) est signalé dans la vue
        rapport sans lever d'erreur : FreeCAD ne recalculerait plus la pièce usinée, qui est
        calculée sans cet usinage. Les références à d'autres pièces sont lues ici : une référence
        perdue avertit (elle garde sa dernière valeur) et la valeur lue est gardée."""
        resolution = resolve_references(obj)
        report_lost_references(obj, resolution)
        remember_references(obj, resolution)
        try:
            machining_solids(obj)
            _report_footprint(obj)
        except ValueError as error:
            label = quoted_value(obj.Label)
            report_warning(translated(_IGNORED, {"label": label, "message": str(error)}))
        obj.Shape = Part.Shape()


def is_part_machining(obj: object) -> bool:
    """Vrai si ``obj`` est un usinage de l'atelier (faux pour un objet supprimé)."""
    return proxy_is(obj, PartMachining)


def is_drilling(obj: DocumentObject) -> bool:
    """Vrai si l'usinage ``obj`` est un perçage, faux si c'est une découpe, une découpe par
    esquisse ou une empreinte."""
    return is_drilling_family(obj.Family)


def is_footprint(obj: DocumentObject) -> bool:
    """Vrai si l'usinage ``obj`` est l'empreinte de pièces traversantes."""
    return is_footprint_family(obj.Family)


def is_contour(obj: DocumentObject) -> bool:
    """Vrai si l'usinage ``obj`` est le contour modifiable de la pièce (lot U-g)."""
    return is_contour_family(obj.Family)


def is_sketch_cut(obj: DocumentObject) -> bool:
    """Vrai si l'usinage ``obj`` est une découpe d'après une esquisse (lot U-f)."""
    return is_sketch_family(obj.Family)


def _plain(value: Any) -> Any:
    """Valeur simple d'une propriété : quantité → nombre (mm ou degrés), vecteur → (x, y, z),
    liste → liste de valeurs simples."""
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if hasattr(value, "Value"):
        return float(value.Value)
    if hasattr(value, "z") and hasattr(value, "x"):
        return (value.x, value.y, value.z)
    return value


def read_values(obj: DocumentObject) -> dict[str, Any]:
    """Valeurs des propriétés de l'usinage ``obj`` (:func:`description_of_machining` en tire la
    description) ; une propriété absente garde sa valeur par défaut."""
    present = obj.PropertiesList
    return {
        name: _plain(getattr(obj, name)) if name in present else PROPERTY_DEFAULTS[name]
        for name in PROPERTY_NAMES
    }


def _clearly_different(current: Any, value: Any) -> bool:
    """Vrai si ``value`` n'est pas celle de la propriété : un écart de nombres inférieur à 1e-6
    (arrondi du champ du panneau) n'en est pas un."""
    if isinstance(current, float) and isinstance(value, int | float):
        return abs(current - float(value)) > _SAME_VALUE
    return bool(current != value)


def write_values(obj: DocumentObject, values: Mapping[str, Any]) -> None:
    """Écrit ``values`` (:func:`values_from_description`) dans l'usinage ``obj``, seulement celles
    qui changent (une propriété pilotée par une expression n'est pas touchée si sa valeur
    du moment est déjà la bonne). Une valeur qui change fixe la cote : l'expression de la
    propriété est retirée (un nombre tapé ou tiré à la souris remplace l'expression, comme dans
    les champs de FreeCAD)."""
    for name, value in values.items():
        current = _plain(getattr(obj, name))
        if current == value:
            continue
        if _clearly_different(current, value) and has_expression(obj, name):
            obj.setExpression(name, None)
        setattr(obj, name, [App.Vector(*point) for point in value] if name == _POINTS else value)


def effective_values(obj: DocumentObject, size: PartSize | None = None) -> dict[str, Any]:
    """Valeurs de l'usinage ``obj`` où chaque cote référencée vaut sa référence (lue, ou gardée si
    elle est perdue), dans le repère de la face usinée (spécification § 5 bis). ``size`` : cotes de
    la pièce (celles de ``obj.Part`` par défaut) ; sans pièce, les valeurs saisies. ``ValueError``
    traduite si la position référencée dépasse les bornes."""
    values = read_values(obj)
    if size is None:
        part = obj.Part
        if part is None:
            return values
        size = part_size(part)
    with translated_errors():
        return apply_references(obj, values, size)


def description_of_machining(obj: DocumentObject) -> Description:
    """Description du calcul de l'usinage ``obj`` (références comprises) ; ``ValueError`` traduite
    si une valeur est refusée."""
    values = effective_values(obj)
    with translated_errors():
        description = description_from_values(values)
    if isinstance(description, Footprint):
        return replace(description, through=through_labels(obj))
    if isinstance(description, SketchCut):
        return replace(description, sketch=sketch_label(obj))
    return description


def referenced_description(obj: DocumentObject, description: Description) -> Description:
    """``description`` (qui remplacerait celle de ``obj``) telle que ``obj`` la calculerait avec ses
    références : pour contrôler un usinage avant de l'écrire. ``ValueError`` traduite si la
    position référencée dépasse les bornes."""
    part = obj.Part
    if part is None or not has_references(obj):
        return description
    size = part_size(part)
    with translated_errors():
        values = {**read_values(obj), **values_from_description(description)}
        return description_from_values(apply_references(obj, values, size))


def _report_footprint(obj: DocumentObject) -> None:
    """Empreinte : une pièce traversante perdue, en boucle ou qui ne touche plus la pièce
    avertit (jamais une erreur)."""
    description = description_of_machining(obj)
    if isinstance(description, Footprint):
        report_footprint(obj, read_footprint(obj, part_size(obj.Part), description))


def machining_solids(obj: DocumentObject) -> tuple[MachiningSolid, ...]:
    """Solides que l'usinage ``obj`` retire de sa pièce, dans le repère local de celle-ci.
    ``ValueError`` traduite si la pièce manque ou si l'usinage est impossible (valeur refusée,
    entièrement hors de la pièce). Une empreinte dont aucune pièce traversante ne touche plus la
    pièce n'a aucun solide : ce n'est pas une impossibilité (avertissement de ``execute``)."""
    part = obj.Part
    if part is None:
        raise ValueError(translated(_NO_PART))
    size = part_size(part)
    values = effective_values(obj, size)
    with translated_errors():
        description = description_from_values(values)
        if isinstance(description, Footprint):
            return read_footprint(obj, size, description).solids
        if isinstance(description, SketchCut):
            return (sketch_solid(obj, size, description),)
        if isinstance(description, ContourCut):
            solid = contour_solid(size, description)
            return () if solid is None else (solid,)
        return description_solids(size, description)
