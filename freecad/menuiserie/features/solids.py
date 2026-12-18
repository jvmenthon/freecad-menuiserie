# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conversion entre la géométrie pure de ``core`` et les formes et placements de FreeCAD.

``Box``, ``Cylinder`` et ``Prism`` (repère local d'une pièce) deviennent des solides ``Part`` ; un
``Placement`` devient une :class:`RigidTransform`. Les erreurs du noyau géométrique (OCC) sont
converties en ``ValueError`` au message traduit : ``execute()`` ne laisse jamais passer
d'exception OCC (spécification J3, § 4.8).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final, NamedTuple

import FreeCAD as App
import Part

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core._polyhedron import Cone, PlanSolid, Polyhedron, SlantedCylinder
from freecad.menuiserie.core.geometry import Box, Cylinder, Prism, RigidTransform
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.part_model import Dimensions
from freecad.menuiserie.core.vectors import norm
from freecad.menuiserie.features.extrusion_shape import extrusion_shape
from freecad.menuiserie.features.i18n import translated

__all__ = [
    "ExtraTools",
    "MachiningSolid",
    "NativeSolid",
    "box_shape",
    "grown_shape",
    "inserts_shape",
    "machined_shape",
    "offset_solid",
    "rigid_transform",
    "solid_shape",
]

_BOOLEAN_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage impossible : le calcul de la forme a échoué ({reason})."
)
_OFFSET_TOLERANCE: Final = 1e-6
_SHARP_JOIN: Final = 2  # jonction « intersection » de ``makeOffsetShape`` : angles vifs
_INVALID_SHAPE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage impossible : la forme obtenue n'est pas un solide valide."
)
# Étiquettes (``Tag``) des formes d'entrée de l'usinage (ADR 0056) : FreeCAD 1.1 ne tient la carte
# des éléments d'une booléenne que si ses entrées sont étiquetées. Plage au-delà des identifiants
# d'objets d'un document (jamais de collision avec l'historique d'une forme dessinée), sous 2³¹
# (``long`` de 32 bits sous Windows). Étiquettes fixées par la position : deux usinages égaux
# donnent la même forme et les mêmes noms (cache des formes usinées) ; une plage par groupe
# (parties retirées, ajouts, enlèvements, profils d'arête, usinages d'une pièce), pour qu'un ajout
# ne renomme pas les enlèvements ; les usinages sont le dernier groupe (ADR 0083), les étiquettes
# des autres ne changent pas.
_BASE_TAG: Final = 1 << 30
_GROUP_TAGS: Final = 1 << 20  # au plus 2^20 - 1 solides par groupe : 2^30 + 5 * 2^20 < 2^31
_TOO_MANY_TOOLS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Usinage impossible : trop d'usinages d'un même genre sur la pièce ({count})."
)


@dataclass
class NativeSolid:
    """Solide FreeCAD **déjà calculé**, dans le repère local de la pièce usinée : outil d'un usinage
    qui ne se décrit pas en ``PlanSolid`` (empreinte de la forme réelle d'une pièce traversante,
    contour d'une esquisse). Jamais hachable (``eq`` sans ``frozen``) : la forme usinée n'est alors
    pas mise en cache. La forme est copiée à la conversion (:func:`solid_shape`), jamais partagée ;
    l'étiquetage de l'ADR 0056 se fait comme pour les autres outils."""

    shape: Any


MachiningSolid = PlanSolid | NativeSolid


def rigid_transform(placement: Any) -> RigidTransform:
    """Transformation de ``core`` équivalente au ``Placement`` FreeCAD ``placement``."""
    values = placement.toMatrix().A
    return RigidTransform.from_matrix([values[row * 4 : row * 4 + 4] for row in range(4)])


def _vector(x: float, y: float, z: float) -> Any:
    return App.Vector(x, y, z)


def solid_shape(solid: PlanSolid | NativeSolid) -> Any:
    """Solide ``Part`` d'une boîte, d'un cylindre, d'un cône, d'un prisme, d'un polyèdre ou d'un
    contour plan extrudé (segments et arcs), dans le repère où ils sont exprimés."""
    for kind, build in _BUILDERS:
        if isinstance(solid, kind):
            return build(solid)
    raise TypeError(f"solide inconnu : {type(solid).__name__}")


def _matrix(transform: RigidTransform) -> Any:
    """Matrice FreeCAD équivalente à une transformation rigide de ``core``."""
    rows = transform.rotation
    shift = transform.translation
    return App.Matrix(
        rows[0][0], rows[0][1], rows[0][2], shift.x,
        rows[1][0], rows[1][1], rows[1][2], shift.y,
        rows[2][0], rows[2][1], rows[2][2], shift.z,
        0.0, 0.0, 0.0, 1.0,
    )  # fmt: skip


def _polyhedron_shape(polyhedron: Polyhedron) -> Any:
    """Boîte posée dans son repère, puis amputée de chaque demi-espace retiré (booléennes de
    faces planes : robustes et sans couture, spécification AB, § 4.5). Résultat contrôlé comme
    les autres usinages (``ValueError`` traduite si ce n'est pas un solide valide)."""
    box = polyhedron.box
    low = box.min
    shape = Part.makeBox(box.size(0), box.size(1), box.size(2), _vector(low.x, low.y, low.z))
    shape.transformShape(_matrix(polyhedron.frame))
    centre = polyhedron.frame.apply(low + (box.max - low).scaled(0.5))
    radius = norm(box.max - low) / 2
    try:
        for plane in polyhedron.planes:
            size = norm(centre - plane.point) + radius + 1.0
            cutter = Part.makeBox(2 * size, 2 * size, size, _vector(-size, -size, 0.0))
            normal = plane.normal
            rotation = App.Rotation(_vector(0.0, 0.0, 1.0), _vector(normal.x, normal.y, normal.z))
            point = plane.point
            cutter.transformShape(
                App.Placement(_vector(point.x, point.y, point.z), rotation).toMatrix()
            )
            shape = shape.cut(cutter)
    except Part.OCCError as error:
        raise ValueError(translated(_BOOLEAN_FAILED, {"reason": str(error)})) from error
    if shape.isNull() or not shape.Solids or not shape.isValid():
        raise ValueError(translated(_INVALID_SHAPE))
    return shape


def _prism_shape(prism: Prism) -> Any:
    """Polygone fermé → face plane → extrusion."""
    points = [_vector(p.x, p.y, p.z) for p in prism.points]
    face = Part.Face(Part.makePolygon([*points, points[0]]))
    extrusion = prism.extrusion
    return face.extrude(_vector(extrusion.x, extrusion.y, extrusion.z))


def _cylinder_shape(cylinder: Cylinder) -> Any:
    base = cylinder.base
    unit = cylinder.axis.unit()
    return Part.makeCylinder(
        cylinder.radius,
        cylinder.height,
        _vector(base.x, base.y, base.z),
        _vector(unit.x, unit.y, unit.z),
    )


def _cone_shape(cone: Cone) -> Any:
    """Tronc de cône (pointe de foret, fraisure) : ``Part.makeCone`` du rayon de la base à celui
    du sommet, le long de l'axe signé."""
    base = cone.base
    unit = cone.axis.unit()
    return Part.makeCone(
        cone.base_radius,
        cone.top_radius,
        cone.height,
        _vector(base.x, base.y, base.z),
        _vector(unit.x, unit.y, unit.z),
    )


def _box_solid_shape(box: Box) -> Any:
    low = box.min
    return Part.makeBox(box.size(0), box.size(1), box.size(2), _vector(low.x, low.y, low.z))


def _slanted_shape(solid: SlantedCylinder) -> Any:
    return Part.makeCylinder(
        solid.radius,
        solid.height,
        _vector(solid.base.x, solid.base.y, solid.base.z),
        _vector(solid.direction.x, solid.direction.y, solid.direction.z),
    )


def _native_shape(solid: NativeSolid) -> Any:
    return solid.shape.copy()


# Un constructeur par genre de solide.
_BUILDERS: Final[tuple[tuple[type, Callable[[Any], Any]], ...]] = (
    (Polyhedron, _polyhedron_shape),
    (Box, _box_solid_shape),
    (Prism, _prism_shape),
    (SlantedCylinder, _slanted_shape),
    (Cone, _cone_shape),
    (Cylinder, _cylinder_shape),
    (Extrusion, extrusion_shape),
    (NativeSolid, _native_shape),
)


def offset_solid(shape: Any, margin: float) -> Any | None:
    """``shape`` épaissie de ``margin`` mm : jonction « intersection » (angles vifs), puis, si le
    noyau géométrique échoue ou ne rend pas de solide, jonction « arc » ; ``None`` si les deux
    échouent (l'appelant se replie sur la boîte et avertit). ``margin`` nulle : ``shape``."""
    if margin == 0:
        return shape
    for join in (_SHARP_JOIN, 0):
        try:
            grown = shape.makeOffsetShape(margin, _OFFSET_TOLERANCE, False, False, 0, join)
        except Part.OCCError:
            continue
        if not grown.isNull() and grown.Solids and grown.isValid():
            return grown
    return None


def box_shape(dimensions: Dimensions) -> Any:
    """Boîte d'une pièce de bois dans son repère (coin minimal à l'origine)."""
    return Part.makeBox(dimensions.length, dimensions.width, dimensions.thickness)


def grown_shape(shape: Any, margin: float) -> Any:
    """``shape`` épaissie de ``margin`` mm (angles vifs) ; ``shape`` elle-même si le noyau
    géométrique ne sait pas la calculer."""
    try:
        grown = shape.makeOffsetShape(margin, _OFFSET_TOLERANCE, False, False, 0, _SHARP_JOIN)
    except Part.OCCError:
        return shape
    return shape if grown.isNull() else grown


class ExtraTools(NamedTuple):
    """Outils d'une pièce usinée autres que les ajouts et les enlèvements des assemblages : parties
    retirées (``trims``), coupes des profils d'arête (``profiles``) et usinages de la pièce seule
    (``machinings``, ADR 0083), retirés en dernier ; empreintes de pièces traversantes
    (``footprints``), retirées avec les parties retirées, avant les ajouts."""

    trims: Sequence[PlanSolid] = ()
    profiles: Sequence[Extrusion] = ()
    machinings: Sequence[MachiningSolid] = ()
    footprints: Sequence[MachiningSolid] = ()


def machined_shape(
    base: Any,
    additions: Sequence[PlanSolid],
    cuts: Sequence[PlanSolid],
    extra: ExtraTools | None = None,
) -> Any:
    """Forme de base de la pièce (sa boîte pour une pièce de bois, sa forme dessinée pour une
    pièce en bois, dans son repère) moins ``trims`` (pièce raccourcie au contact, ADR 0016) et
    moins les profils d'arête ``edge_cuts`` (ADR 0029), plus ``additions``, moins ``cuts``, puis
    moins ``machinings`` (perçages et découpes de la pièce seule, ADR 0083 : ils traversent aussi
    un tenon rapporté) ; les empreintes ``footprints`` sont retirées avec ``trims``, avant les
    ajouts (un tenon dans la pièce traversante reste), faces coplanaires fusionnées, avec une
    carte des éléments (ADR 0056 ; ``base`` n'est pas modifiée).
    ``ValueError`` traduite si OCC échoue ou si le résultat n'est pas un solide valide (jamais de
    forme partielle)."""
    trims, edge_cuts, machinings, footprints = extra or ExtraTools()
    shape = base
    try:
        if not shape.Tag:  # boîte, ou forme sans étiquette ; une étiquette existante est gardée
            shape = base.copy()  # jamais d'écriture dans la forme reçue
            shape.Tag = _BASE_TAG
        tools = _tagged_tools(  # groupe ajouté à la fin : les étiquettes existantes restent
            (
                [solid_shape(solid) for solid in trims],
                [solid_shape(solid) for solid in additions],
                [solid_shape(solid) for solid in cuts],
                [extrusion_shape(cut) for cut in edge_cuts],
                [solid_shape(solid) for solid in machinings],
                [solid_shape(solid) for solid in footprints],
            )
        )
        trim_tools, addition_tools, cut_tools, edge_tools, machining_tools, footprint_tools = tools
        if trim_tools or edge_tools or footprint_tools:
            shape = shape.cut(trim_tools + edge_tools + footprint_tools)
        if addition_tools:
            shape = shape.fuse(addition_tools)
        if cut_tools or machining_tools:
            shape = shape.cut(cut_tools + machining_tools)
        shape = shape.removeSplitter()
    except Part.OCCError as error:
        raise ValueError(translated(_BOOLEAN_FAILED, {"reason": str(error)})) from error
    oblique = any(isinstance(s, Polyhedron) for s in (*trims, *additions, *cuts))
    if shape.isNull() or not shape.Solids or not shape.isValid():
        raise ValueError(translated(_INVALID_SHAPE))
    if oblique and len(shape.Solids) != 1:  # un enlèvement en biais ne doit pas couper la pièce
        raise ValueError(translated(_INVALID_SHAPE))
    return shape


def _tagged_tools(groups: Sequence[Sequence[Any]]) -> list[list[Any]]:
    """Outils ``Part`` de chaque groupe (étiquetés sur place) selon leur groupe et leur rang, pour
    que la pièce usinée ait une carte des éléments (ADR 0056). ``ValueError`` traduite si un groupe
    dépasse sa plage d'étiquettes (deux outils auraient la même)."""
    tagged: list[list[Any]] = []
    for number, group in enumerate(groups):
        if len(group) >= _GROUP_TAGS:
            raise ValueError(translated(_TOO_MANY_TOOLS, {"count": str(len(group))}))
        shapes = []
        for rank, shape in enumerate(group, start=1):
            shape.Tag = _BASE_TAG + number * _GROUP_TAGS + rank
            shapes.append(shape)
        tagged.append(shapes)
    return tagged


def inserts_shape(inserts: Sequence[PlanSolid]) -> Any:
    """Pièces rapportées (tourillons) réunies en un composé ; forme vide s'il n'y en a pas."""
    if not inserts:
        return Part.Shape()
    return Part.makeCompound([solid_shape(solid) for solid in inserts])
