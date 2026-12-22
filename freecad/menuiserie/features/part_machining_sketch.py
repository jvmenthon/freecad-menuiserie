# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse : lecture de l'esquisse, contrôles, solide (spécification § 4.2 et
§ 4.3, ADR 0083, lot U-f).

Le contour fermé de l'esquisse Sketcher liée (``Sketch``) est posé dans le repère local de la pièce
par les ``Placement`` globaux, projeté sur la face (son plan doit lui être parallèle à 1° près),
puis extrudé sur la profondeur ou de part en part : les fils intérieurs sont des îlots de matière
(``FaceMakerBullseye``). Le résultat est un :class:`~freecad.menuiserie.features.solids.NativeSolid`
que la pièce usinée retire, étiqueté comme les autres usinages (ADR 0056). L'esquisse est seulement
lue ; une esquisse perdue, vide, ouverte ou qui n'est plus parallèle à la face est signalée dans la
vue rapport et l'usinage est ignoré (jamais une erreur de recalcul).
"""

from __future__ import annotations

from typing import Any, Final

import FreeCAD as App
import Part

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.machining import (
    Face,
    PartSize,
    SketchCut,
    check_sketch_geometries,
    face_of_plane,
    is_parallel_to,
    sketch_span,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.part_machining_frames import (
    part_size,
    placement_in_host,
    shape_in_host_frame,
)
from freecad.menuiserie.features.part_machining_refs import forms_loop
from freecad.menuiserie.features.part_machining_sketch_schema import SKETCH
from freecad.menuiserie.features.repeat_machining_link import sketch_host
from freecad.menuiserie.features.solids import NativeSolid

__all__ = [
    "SKETCH_TYPE",
    "check_sketch",
    "deduced_face",
    "is_sketch",
    "set_sketch",
    "sketch_label",
    "sketch_of",
    "sketch_solid",
]

SKETCH_TYPE: Final = "Sketcher::SketchObject"
_FACE_MAKER: Final = "Part::FaceMakerBullseye"  # un fil dans un autre : trou ; dans un trou : îlot
_KERNEL_ERRORS: Final = (Part.OCCError, RuntimeError)

_NOT_A_SKETCH: Final = QT_TRANSLATE_NOOP("Menuiserie", "« {label} » n'est pas une esquisse.")
_OTHER_DOCUMENT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » est dans un autre document : une découpe reste dans le sien."
)
_CYCLE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'esquisse « {label} » dépend de la pièce usinée ou de l'usinage : elle ne peut pas le "
    "découper sans faire une boucle (posez-la sur la pièce brute).",
)
_NO_SKETCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "l'esquisse est perdue (supprimée) ou n'est pas choisie."
)
_EMPTY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "l'esquisse « {label} » est vide (dessinez un contour fermé)."
)
_OPEN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "l'esquisse « {label} » n'est pas fermée (tous ses contours doivent l'être)."
)
_OFF_FACE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "l'esquisse « {label} » n'est plus parallèle à la face {face} : choisissez-la de nouveau.",
)
_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "le contour de l'esquisse « {label} » est impossible à découper ({reason}) : ses contours "
    "ne doivent ni se croiser ni se chevaucher.",
)
_INVALID: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "le contour de l'esquisse « {label} » ne donne pas un solide valide."
)


def is_sketch(obj: object) -> bool:
    """Vrai si ``obj`` est une esquisse Sketcher (faux pour un objet supprimé ou ``None``)."""
    return obj is not None and getattr(obj, "TypeId", "") == SKETCH_TYPE


def sketch_of(machining: DocumentObject) -> DocumentObject | None:
    """Esquisse liée à l'usinage ``machining``, ``None`` s'il n'en a pas ou si elle est
    supprimée (ou si la propriété manque : usinage d'une version ancienne)."""
    sketch = getattr(machining, SKETCH, None)
    return sketch if is_sketch(sketch) else None


def sketch_label(machining: DocumentObject) -> str:
    """Libellé de l'esquisse de ``machining`` (vide sans esquisse)."""
    sketch = sketch_of(machining)
    return "" if sketch is None else str(sketch.Label)


def _plane(sketch: DocumentObject, host: DocumentObject) -> tuple[Vec3, Vec3]:
    """Normale et origine du plan de ``sketch`` dans le repère local de ``host``."""
    placement = placement_in_host(sketch, host)
    normal, origin = placement.Rotation.multVec(App.Vector(0.0, 0.0, 1.0)), placement.Base
    return Vec3(normal.x, normal.y, normal.z), Vec3(origin.x, origin.y, origin.z)


def deduced_face(host: DocumentObject, sketch: DocumentObject) -> Face:
    """Face de la pièce ``host`` (brute) que désigne le plan de ``sketch`` ; ``ValueError``
    traduite si l'esquisse n'est parallèle à aucune face."""
    size = part_size(host)
    normal, origin = _plane(sketch, host)
    with translated_errors():
        return face_of_plane(size, normal, origin)


def check_sketch(
    host: DocumentObject, sketch: DocumentObject, machining: DocumentObject | None = None
) -> Face:
    """Face que ``sketch`` désigne sur la pièce brute ``host`` s'il peut la découper. ``TypeError``
    traduite si ``sketch`` n'est pas une esquisse ; ``ValueError`` traduite si elle est dans un
    autre document, dépend de la pièce usinée ou de ``machining`` (boucle) ou n'est parallèle à
    aucune face. N'écrit rien."""
    label = quoted_value(getattr(sketch, "Label", sketch))
    if not is_sketch(sketch):
        raise TypeError(translated(_NOT_A_SKETCH, {"label": label}))
    if sketch.Document != host.Document:
        raise ValueError(translated(_OTHER_DOCUMENT, {"label": label}))
    if forms_loop(sketch, host, machining):
        raise ValueError(translated(_CYCLE, {"label": label}))
    return deduced_face(host, sketch)


def set_sketch(machining: DocumentObject, sketch: DocumentObject | None) -> None:
    """Lie ``sketch`` (``None`` : aucune) à ``machining`` (:func:`check_sketch` avant). Sans
    transaction ni recalcul."""
    setattr(machining, SKETCH, sketch)


def _contour(sketch: DocumentObject, host: DocumentObject) -> Any:
    """Fils fermés de l'esquisse posés dans le repère de ``host`` ; ``ValueError`` traduite si
    elle est vide ou si un de ses contours est ouvert."""
    params = {"label": quoted_value(sketch.Label)}
    shape = shape_in_host_frame(sketch, host, solid=False)
    if shape is None or not shape.Wires:
        raise ValueError(translated(_EMPTY, params))
    if not all(wire.isClosed() for wire in shape.Wires):
        raise ValueError(translated(_OPEN, params))
    return shape


def sketch_solid(machining: DocumentObject, size: PartSize, cut: SketchCut) -> NativeSolid:
    """Solide que la découpe ``cut`` de ``machining`` retire de sa pièce de cotes ``size`` : le
    contour de l'esquisse, extrudé dans le repère local. ``ValueError`` traduite si l'esquisse
    manque, est vide, ouverte, n'est plus parallèle à la face, compte plus de 500 géométries ou si
    le contour est impossible. Usinage recopié par une répétition : l'esquisse est lue dans le
    repère de la pièce d'origine, la copie est découpée au même endroit."""
    host, sketch = sketch_host(machining), sketch_of(machining)
    if sketch is None or host is None:
        raise ValueError(translated(_NO_SKETCH))
    params = {"label": quoted_value(sketch.Label), "face": cut.face.value}
    with translated_errors():
        check_sketch_geometries(len(getattr(sketch, "Geometry", ())))  # avant la booléenne
    shape = _contour(sketch, host)
    normal, origin = _plane(sketch, host)
    if not is_parallel_to(normal, cut.face):
        raise ValueError(translated(_OFF_FACE, params))
    span = sketch_span(size, cut)
    shift = [0.0, 0.0, 0.0]
    shift[span.axis] = span.plane - origin.component(span.axis)
    try:
        face = Part.makeFace(shape.Wires, _FACE_MAKER)
        face.translate(App.Vector(*shift))
        solid = face.extrude(App.Vector(*span.vector))
    except _KERNEL_ERRORS as error:
        raise ValueError(translated(_FAILED, {**params, "reason": str(error)})) from error
    if solid.isNull() or not solid.Solids or not solid.isValid():
        raise ValueError(translated(_INVALID, params))
    return NativeSolid(solid)
