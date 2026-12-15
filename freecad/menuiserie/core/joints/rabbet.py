# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feuillure ou logement : la place occupée par l'invitée est enlevée de l'hôte."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import ClassVar, Final

from freecad.menuiserie.core._polyhedron import PlanSolid, Polyhedron
from freecad.menuiserie.core.contact import Contact, Overlap
from freecad.menuiserie.core.geometry import (
    CONTACT_TOLERANCE_MM,
    CUT_OVERRUN_MM,
    Box,
    JointError,
    PlacedBlock,
    RigidTransform,
    is_square,
    relative_transform,
)
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints._base import (
    SEPARATED,
    JointKind,
    JointPlan,
    flag_param,
    length_param,
    mm_round,
    mm_text,
    require_overlap,
    square_relation,
    validate_params,
)
from freecad.menuiserie.core.joints._bridge import Bridge, bridged
from freecad.menuiserie.core.joints._links import ContactLinks
from freecad.menuiserie.core.joints._outline import (
    Piece,
    clipped_to_outline,
    convex_pieces,
    widened,
)
from freecad.menuiserie.core.joints._overlap import oblique_overlap

__all__ = ["RabbetParams", "RabbetStrategy", "RabbetValues"]

AXES: Final = (0, 1, 2)
NO_MATERIAL_LEFT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Feuillure : la pièce logée traverse l'autre de part en part et la couperait en deux (ou "
    "l'enlèverait entièrement) ; décalez-la ou réduisez ses cotes.",
)
TOO_DEEP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Feuillure : profondeur de {depth} mm dans une pièce de {available} mm ; elle doit être "
    "moins profonde.",
)


@dataclass(frozen=True)
class RabbetParams:
    """Paramètres de la feuillure : filante (d'un bout à l'autre de l'hôte, dans le sens où la
    pièce logée l'occupe, ADR 0027) par défaut ; ``depth`` (mm) ne sert qu'aux pièces posées
    au contact, 0 = moitié de l'épaisseur de l'hôte (épaisseur de la pièce logée contre un
    chant ou un bout)."""

    through: bool = flag_param(True)
    depth: float = length_param(0.0)

    def __post_init__(self) -> None:
        validate_params(self)


@dataclass(frozen=True)
class RabbetValues:
    """Valeurs effectives : enlèvement dans le repère de l'hôte, prolongement de la pièce
    logée posée au contact (0 si elle occupe déjà la place de la feuillure)."""

    cut: Box | Polyhedron
    depth: float = 0.0

    @property
    def length(self) -> float:
        """Longueur de la feuillure : la plus grande de ses étendues sur les axes X et Y de
        l'hôte (axe où elle file)."""
        box = self.cut.bounds() if isinstance(self.cut, Polyhedron) else self.cut
        return box.size(_run_axis(box))


class RabbetStrategy(ContactLinks):
    """Enlèvement = boîte commune aux deux pièces, prolongée d'un bout à l'autre de l'hôte, dans
    le sens où la pièce logée l'occupe, si la feuillure est filante (ADR 0027)."""

    kind: ClassVar[JointKind] = JointKind.RABBET

    def resolve(self, host: PlacedBlock, guest: PlacedBlock, params: RabbetParams) -> RabbetValues:
        """Enlèvement effectif dans l'hôte, tiré du même calcul que :meth:`plan` (pour une pièce
        logée non rectangulaire : encombrement de la feuillure taillée sur son contour)."""
        plan, depth = _planned(host, guest, params)
        return RabbetValues(_enclosing(plan.host_cuts), depth)

    def plan(self, host: PlacedBlock, guest: PlacedBlock, params: RabbetParams) -> JointPlan:
        """Feuillure enlevée à l'hôte ; invitée inchangée, ou prolongée dans la feuillure si
        elle est posée au contact. Pièce logée non rectangulaire : feuillure et prolongement
        suivent son contour réel, jamais filants (ADR 0087)."""
        return _planned(host, guest, params)[0]


def _planned(
    host: PlacedBlock, guest: PlacedBlock, params: RabbetParams
) -> tuple[JointPlan, float]:
    """Plan de la feuillure et prolongement de la pièce logée posée au contact (0 sinon)."""
    if not is_square(host, guest):
        return JointPlan(host_cuts=_oblique_cuts(host, guest)), 0.0
    pieces = _outline(host, guest)
    if pieces is None:
        bridge = _bridge(host, guest, params)
        cut = _square_cut(host, bridge, params)
        return bridge.plan(JointPlan(host_cuts=(cut,))), bridge.extension
    bridge = _bridge(host, guest, replace(params, through=False))
    cut = _square_cut(host, bridge, replace(params, through=False))
    host_cuts = clipped_to_outline(cut, pieces, relative_transform(host, guest))
    if not host_cuts:
        raise JointError(SEPARATED, {})
    identity = RigidTransform.identity()
    additions = tuple(
        solid
        for addition in bridge.additions
        for solid in clipped_to_outline(addition, pieces, identity)
    )
    return JointPlan(host_cuts=host_cuts, guest_additions=additions), bridge.extension


def _enclosing(cuts: tuple[PlanSolid, ...]) -> Box | Polyhedron:
    """Enlèvement résumé pour l'affichage : le solide lui-même s'il est seul, sinon la boîte qui
    contient tous les morceaux (feuillure taillée sur un contour). La feuillure n'enlève que
    des boîtes et des polyèdres."""
    solids = [cut for cut in cuts if isinstance(cut, Box | Polyhedron)]
    if len(solids) == 1:
        return solids[0]
    boxes = [solid.bounds() if isinstance(solid, Polyhedron) else solid for solid in solids]
    ranges = [
        (min(box.lo(axis) for box in boxes), max(box.hi(axis) for box in boxes)) for axis in AXES
    ]
    return Box.from_ranges(ranges)


def _square_cut(host: PlacedBlock, bridge: Bridge, params: RabbetParams) -> Box:
    """Enlèvement entre pièces d'équerre : partie commune, prolongée d'un bout à l'autre de
    l'hôte si la feuillure est filante ; ``JointError`` si elle couperait l'hôte."""
    cut = require_overlap(host, bridge.guest).common
    if params.through:
        axis = _run_axis(cut)
        cut = cut.with_range(axis, host.local_box().lo(axis), host.local_box().hi(axis))
    if _splits(cut, host.local_box()):
        raise JointError(NO_MATERIAL_LEFT, {})
    return cut


def _pieces_of(guest: PlacedBlock) -> tuple[Piece, ...] | None:
    """Morceaux convexes du contour réel de la pièce logée (boucle extérieure ; les trous ne
    sont pas suivis), ``None`` pour une pièce rectangulaire ou un contour inexploitable."""
    return (
        None
        if guest.footprint is None
        else convex_pieces(tuple((float(x), float(y)) for x, y in guest.footprint[0]))
    )


def _outline(host: PlacedBlock, guest: PlacedBlock) -> tuple[Piece, ...] | None:
    """Morceaux du contour réel de la pièce logée d'équerre quand il faut le suivre (ADR 0087) :
    pièce non rectangulaire qui chevauche l'hôte, ou posée à plat contre lui (prolongée selon
    son épaisseur). ``None`` : la pièce logée est vue comme son encombrement (pièce
    rectangulaire, posée par un chant, contour inexploitable)."""
    if guest.footprint is None:
        return None
    relation = square_relation(host, guest)
    if not isinstance(relation, Overlap | Contact):
        return None
    if isinstance(relation, Contact) and relation.guest_face.index != 2:
        return None
    return _pieces_of(guest)


def _oblique_cuts(host: PlacedBlock, guest: PlacedBlock) -> tuple[Box | Polyhedron, ...]:
    """Feuillure entre pièces en biais : :func:`_oblique_values`, limitée au contour réel d'une
    pièce logée non rectangulaire (ADR 0087) ; ses bouts dépassent comme la boîte prolongée.
    Les refus de :func:`_oblique_values` portent sur la boîte (refus prudent, ADR 0087)."""
    cut = _oblique_values(host, guest).cut
    pieces = _pieces_of(guest)
    if pieces is None:
        return (cut,)
    overlap = oblique_overlap(host, guest)
    box = overlap.guest_box
    axis = max(range(3), key=box.size)
    if axis == 2:  # pièce plus épaisse que large : contour inexploitable
        return (cut,)
    extended = box.with_range(axis, box.lo(axis) - CUT_OVERRUN_MM, box.hi(axis) + CUT_OVERRUN_MM)
    solids = clipped_to_outline(
        extended,
        widened(pieces, box, axis, CUT_OVERRUN_MM),
        overlap.to_host,
        box_frame=overlap.to_host,
    )
    if not solids:
        raise JointError(SEPARATED, {})
    return solids


def _oblique_values(host: PlacedBlock, guest: PlacedBlock) -> RabbetValues:
    """Feuillure entre pièces en biais (ADR 0034) : la boîte de l'invitée, prolongée de
    ``CUT_OVERRUN_MM`` à chaque bout de son axe le plus long ; l'option « filante » est sans
    effet. Refus si elle enlèverait tout l'hôte."""
    overlap = oblique_overlap(host, guest)
    box = host.local_box()
    if overlap.common.volume() >= box.size(0) * box.size(1) * box.size(2) - CONTACT_TOLERANCE_MM:
        raise JointError(NO_MATERIAL_LEFT, {})
    if overlap.splits_host(CUT_OVERRUN_MM):
        raise JointError(NO_MATERIAL_LEFT, {})
    return RabbetValues(overlap.guest_solid(CUT_OVERRUN_MM))


def _run_axis(cut: Box) -> int:
    """Axe de l'hôte où file la feuillure : X ou Y, celui où la pièce logée occupe le plus de
    longueur dans l'hôte (X à égalité). Un logement d'étagère en travers d'une joue file
    ainsi sur sa largeur, un fond le long de la joue (ADR 0027)."""
    return 0 if cut.size(0) >= cut.size(1) else 1


def _bridge(host: PlacedBlock, guest: PlacedBlock, params: RabbetParams) -> Bridge:
    """Pièce logée prolongée de ``depth`` quand elle est posée au contact ; ``JointError`` si
    la feuillure traverserait l'hôte. Par défaut : moitié de l'épaisseur de l'hôte contre sa
    face, épaisseur de la pièce logée contre un chant ou un bout (ADR 0027)."""

    def extension(contact: Contact) -> float:
        default = contact.host_depth / 2 if contact.host_face.index == 2 else guest_thickness
        depth = params.depth or mm_round(default)
        if depth >= contact.host_depth:
            values = {"depth": mm_text(depth), "available": mm_text(contact.host_depth)}
            raise JointError(TOO_DEEP, values)
        return depth

    guest_thickness = guest.dimensions.thickness
    return bridged(host, guest, extension)


def _splits(cut: Box, host: Box) -> bool:
    """Vrai si enlever ``cut`` coupe ``host`` en deux ou l'enlève entièrement (forme invalide,
    recette de jv) : ``cut`` occupe toute l'étendue de ``host`` sur deux axes et, sur le
    troisième, ne touche aucune de ses faces (ou l'occupe aussi en entier). Une feuillure qui
    amincit ou rétrécit la pièce sur toute sa longueur reste permise."""
    spans = [_spans(cut, host, axis) for axis in AXES]
    if sum(spans) < len(AXES) - 1:
        return False
    if all(spans):
        return True
    free = spans.index(False)
    return (
        cut.lo(free) > host.lo(free) + CONTACT_TOLERANCE_MM
        and cut.hi(free) < host.hi(free) - CONTACT_TOLERANCE_MM
    )


def _spans(cut: Box, host: Box, axis: int) -> bool:
    """Vrai si ``cut`` occupe toute l'étendue de ``host`` sur l'axe ``axis``."""
    return (
        cut.lo(axis) <= host.lo(axis) + CONTACT_TOLERANCE_MM
        and cut.hi(axis) >= host.hi(axis) - CONTACT_TOLERANCE_MM
    )
