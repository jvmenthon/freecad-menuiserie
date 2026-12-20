# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe libre par esquisse : lecture de l'esquisse, contrôles, solide (spécification § 4.2 et
§ 4.3, ADR 0083, lot U-f).

Le contour fermé de l'esquisse Sketcher liée (``Sketch``) est posé dans le repère local de la pièce,
puis extrudé sur la profondeur ou de part en part : les fils intérieurs sont des îlots de matière
(``FaceMakerBullseye``). Deux poses (``SketchPlacement``, ADR 0089) : « Comme dessinée » (``drawn``)
par les ``Placement`` globaux, projeté sur la face (son plan doit lui être parallèle à 1° près) ;
« Sur cette pièce » (``part``) : contour lu dans le repère propre de l'esquisse, dont l'origine est
posée au point (u, v) de la face choisie (:func:`~freecad.menuiserie.core.machining.sketch_pose`).
Le résultat est un :class:`~freecad.menuiserie.features.solids.NativeSolid`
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
from freecad.menuiserie.core.machining.sketch_pose import (
    SketchFit,
    SketchPlacement,
    fit_to_face,
    sketch_pose,
)
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.part_machining_frames import (
    local_shape,
    part_size,
    placement_in_host,
    shape_in_host_frame,
)
from freecad.menuiserie.features.part_machining_refs import forms_loop
from freecad.menuiserie.features.part_machining_sketch_schema import SKETCH
from freecad.menuiserie.features.solids import NativeSolid

__all__ = [
    "SKETCH_TYPE",
    "SUPPORT_PROPERTIES",
    "check_sketch",
    "check_sketch_usable",
    "deduced_face",
    "drawn_face",
    "drawn_fit",
    "is_attached_to",
    "is_sketch",
    "set_sketch",
    "sketch_label",
    "sketch_of",
    "sketch_solid",
]

SKETCH_TYPE: Final = "Sketcher::SketchObject"
_FACE_MAKER: Final = "Part::FaceMakerBullseye"  # un fil dans un autre : trou ; dans un trou : îlot
_KERNEL_ERRORS: Final = (Part.OCCError, RuntimeError)
SUPPORT_PROPERTIES: Final = ("AttachmentSupport", "Support")  # FreeCAD 1.0 et après, avant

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


def _vec3(vector: Any) -> Vec3:
    return Vec3(vector.x, vector.y, vector.z)


def _plane(sketch: DocumentObject, host: DocumentObject) -> tuple[Vec3, Vec3]:
    """Normale et origine du plan de ``sketch`` dans le repère local de ``host``."""
    placement = placement_in_host(sketch, host)
    normal = placement.Rotation.multVec(App.Vector(0.0, 0.0, 1.0))
    return _vec3(normal), _vec3(placement.Base)


def deduced_face(host: DocumentObject, sketch: DocumentObject) -> Face:
    """Face de la pièce ``host`` (brute) que désigne le plan de ``sketch`` ; ``ValueError``
    traduite si l'esquisse n'est parallèle à aucune face."""
    size = part_size(host)
    normal, origin = _plane(sketch, host)
    with translated_errors():
        return face_of_plane(size, normal, origin)


def drawn_face(host: DocumentObject, sketch: DocumentObject, face: Face) -> Face:
    """Face où « Comme dessinée » pose le contour de ``sketch`` sur la pièce brute ``host`` :
    ``face`` si le plan de l'esquisse lui est parallèle, sinon celle que désigne son plan
    (:func:`deduced_face`, ``ValueError`` traduite si aucune)."""
    normal, _origin = _plane(sketch, host)
    return face if is_parallel_to(normal, face) else deduced_face(host, sketch)


def check_sketch_usable(
    host: DocumentObject, sketch: DocumentObject, machining: DocumentObject | None = None
) -> None:
    """``TypeError`` traduite si ``sketch`` n'est pas une esquisse ; ``ValueError`` traduite si elle
    est dans un autre document ou dépend de la pièce usinée ou de ``machining`` (boucle) : refus des
    deux poses. N'écrit rien."""
    label = quoted_value(getattr(sketch, "Label", sketch))
    if not is_sketch(sketch):
        raise TypeError(translated(_NOT_A_SKETCH, {"label": label}))
    if sketch.Document != host.Document:
        raise ValueError(translated(_OTHER_DOCUMENT, {"label": label}))
    if forms_loop(sketch, host, machining):
        raise ValueError(translated(_CYCLE, {"label": label}))


def check_sketch(
    host: DocumentObject, sketch: DocumentObject, machining: DocumentObject | None = None
) -> Face:
    """Face que ``sketch`` désigne sur la pièce brute ``host`` s'il peut la découper « comme
    dessiné » : mêmes refus que :func:`check_sketch_usable`, et ``ValueError`` traduite si elle
    n'est parallèle à aucune face. N'écrit rien."""
    check_sketch_usable(host, sketch, machining)
    return deduced_face(host, sketch)


def is_attached_to(sketch: DocumentObject, host: DocumentObject) -> bool:
    """Vrai si ``sketch`` est rattachée (``AttachmentSupport``, ``Support`` avant FreeCAD 1.0) à
    ``host``, une face ou une arête de la pièce brute comprises."""
    for name in SUPPORT_PROPERTIES:
        for item in getattr(sketch, name, None) or ():
            target = item[0] if isinstance(item, tuple | list) else item
            if target == host:
                return True
    return False


def drawn_fit(host: DocumentObject, sketch: DocumentObject, face: Face) -> SketchFit:
    """Position (face ``face``, u et v depuis le début, rotation) qui pose le contour de ``sketch``
    sur la pièce brute ``host`` là où « Comme dessinée » le pose : passage sans saut au mode
    « Sur cette pièce ». ``ValueError`` traduite si l'origine sort des bornes."""
    placement = placement_in_host(sketch, host)
    origin = _vec3(placement.Base)
    x_axis = _vec3(placement.Rotation.multVec(App.Vector(1.0, 0.0, 0.0)))
    y_axis = _vec3(placement.Rotation.multVec(App.Vector(0.0, 1.0, 0.0)))
    with translated_errors():
        return fit_to_face(part_size(host), face, origin, x_axis, y_axis)


def set_sketch(machining: DocumentObject, sketch: DocumentObject | None) -> None:
    """Lie ``sketch`` (``None`` : aucune) à ``machining`` (:func:`check_sketch` avant). Sans
    transaction ni recalcul."""
    setattr(machining, SKETCH, sketch)


def _contour(sketch: DocumentObject, shape: Any | None) -> Any:
    """Fils fermés de ``shape`` (forme de ``sketch``) ; ``ValueError`` traduite si elle est vide ou
    si un de ses contours est ouvert."""
    params = {"label": quoted_value(sketch.Label)}
    if shape is None or not shape.Wires:
        raise ValueError(translated(_EMPTY, params))
    if not all(wire.isClosed() for wire in shape.Wires):
        raise ValueError(translated(_OPEN, params))
    return shape


def _drawn_wires(
    host: DocumentObject, sketch: DocumentObject, size: PartSize, cut: SketchCut
) -> tuple[Any, Any]:
    """Fils de ``sketch`` posés par les placements globaux dans le repère de ``host`` et décalage
    qui les amène au plan de départ de l'extrusion ; ``ValueError`` traduite si le plan n'est plus
    parallèle à la face."""
    shape = _contour(sketch, shape_in_host_frame(sketch, host, solid=False))
    normal, origin = _plane(sketch, host)
    if not is_parallel_to(normal, cut.face):
        params = {"label": quoted_value(sketch.Label), "face": cut.face.value}
        raise ValueError(translated(_OFF_FACE, params))
    span = sketch_span(size, cut)
    shift = [0.0, 0.0, 0.0]
    shift[span.axis] = span.plane - origin.component(span.axis)
    return shape, App.Vector(*shift)


def _placed_face(
    host: DocumentObject, sketch: DocumentObject, size: PartSize, cut: SketchCut
) -> Any:
    """Face (OCC) du contour de ``sketch`` posée au plan de départ de l'extrusion, selon
    ``cut.placement`` ; ``ValueError`` traduite si l'esquisse est vide, ouverte ou impossible."""
    if cut.placement is SketchPlacement.PART:  # repère propre de l'esquisse, posé par sketch_pose
        shape = _contour(sketch, local_shape(sketch, solid=False))
        face = Part.makeFace(shape.Wires, _FACE_MAKER)
        face.transformShape(App.Matrix(*sketch_pose(size, cut).rows(), 0, 0, 0, 1))
        return face
    shape, shift = _drawn_wires(host, sketch, size, cut)
    face = Part.makeFace(shape.Wires, _FACE_MAKER)
    face.translate(shift)
    return face


def sketch_solid(machining: DocumentObject, size: PartSize, cut: SketchCut) -> NativeSolid:
    """Solide que la découpe ``cut`` de ``machining`` retire de sa pièce de cotes ``size`` : le
    contour de l'esquisse, extrudé dans le repère local. ``ValueError`` traduite si l'esquisse
    manque, est vide, ouverte, (« comme dessinée ») n'est plus parallèle à la face, compte plus de
    500 géométries ou si le contour est impossible."""
    host, sketch = machining.Part, sketch_of(machining)
    if sketch is None:
        raise ValueError(translated(_NO_SKETCH))
    params = {"label": quoted_value(sketch.Label), "face": cut.face.value}
    with translated_errors():
        check_sketch_geometries(len(getattr(sketch, "Geometry", ())))  # avant la booléenne
    try:
        face = _placed_face(host, sketch, size, cut)
        solid = face.extrude(App.Vector(*sketch_span(size, cut).vector))
    except _KERNEL_ERRORS as error:
        raise ValueError(translated(_FAILED, {**params, "reason": str(error)})) from error
    if solid.isNull() or not solid.Solids or not solid.isValid():
        raise ValueError(translated(_INVALID, params))
    return NativeSolid(solid)
