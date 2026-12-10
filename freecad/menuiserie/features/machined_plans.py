# SPDX-License-Identifier: LGPL-2.1-or-later
"""Plans d'usinage d'une pièce usinée : assemblages, profils d'arête et usinages de la pièce
seule (ADR 0006, ADR 0029, ADR 0083).

Lecture seule : calcule, pour la brute d'une pièce usinée, les ajouts, enlèvements, parties
retirées, coupes de profil et solides d'usinage que
:func:`~freecad.menuiserie.features.solids.machined_shape` applique. Module privé de
:mod:`freecad.menuiserie.features.machined_part`.
"""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core._polyhedron import PlanSolid
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.edge_profile import edge_cuts, is_edge_profile
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joints.base import is_joint, parts_mismatch, plan_for
from freecad.menuiserie.features.part_machining import (
    is_footprint,
    is_part_machining,
    machining_solids,
)
from freecad.menuiserie.features.solids import MachiningSolid

__all__ = [
    "MAX_FINISHES",
    "MAX_MACHININGS",
    "JointFailedError",
    "Machining",
    "finishes_of",
    "machining_of",
    "part_machinings_of",
    "split_machinings_of",
]

Machining = tuple[list[PlanSolid], list[PlanSolid], list[PlanSolid]]  # ajouts, coupes, retraits

MAX_FINISHES: Final = 12  # une arête, un profil : au plus douze profils par pièce
_TOO_MANY_FINISHES: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La pièce usinée « {label} » porte plus de douze profils d'arête."
)

MAX_MACHININGS: Final = (
    500  # usinages de la pièce seule : au plus cinq cents par pièce (spéc. § 10)
)
_TOO_MANY_MACHININGS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "La pièce usinée « {label} » porte plus de 500 usinages."
)
_NOT_A_MACHINING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas un usinage de l'atelier Menuiserie."
)
_MACHINING_MISMATCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'usinage « {label} » ne correspond plus à la brute de sa pièce usinée : supprimez-le "
    "puis recréez-le.",
)

_NOT_A_JOINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas un assemblage de l'atelier Menuiserie."
)
_NOT_A_FINISH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "« {label} » n'est pas une finition de l'atelier Menuiserie."
)
_FINISH_MISMATCH: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "La finition « {label} » ne correspond plus à la brute de sa pièce usinée : supprimez-la "
    "puis recréez-la.",
)


class JointFailedError(Exception):
    """Un assemblage de la pièce usinée est impossible : il le signale lui-même."""


def machining_of(
    obj: DocumentObject, blank: DocumentObject, *, holding_only: bool = False
) -> Machining:
    """Ajouts, enlèvements et parties retirées de ``blank`` d'après les plans de chacun de ses
    assemblages ; ``ValueError`` traduite si un assemblage ne relie plus ``blank`` (pièce
    modifiée par un script), :class:`JointFailedError` si l'un d'eux est impossible (ignoré si
    ``holding_only`` : aperçu d'un geste, ADR 0060)."""
    additions: list[PlanSolid] = []
    cuts: list[PlanSolid] = []
    trims: list[PlanSolid] = []
    for joint in obj.Joints:
        if not is_joint(joint):
            raise ValueError(translated(_NOT_A_JOINT, {"label": quoted_value(joint.Label)}))
        if blank not in (joint.HostPart, joint.GuestPart):
            raise parts_mismatch(joint)
        try:
            plan = plan_for(joint)
        except ValueError:
            if holding_only:  # aperçu : l'assemblage est repris au relâchement
                continue
            raise JointFailedError from None  # défait, l'assemblage le signale (ADR 0077)
        if joint.HostPart == blank:
            additions.extend(plan.host_additions)
            cuts.extend(plan.host_cuts)
        if joint.GuestPart == blank:
            additions.extend(plan.guest_additions)
            cuts.extend(plan.guest_cuts)
            trims.extend(plan.guest_trims)
    return additions, cuts, trims


def finishes_of(obj: DocumentObject, blank: DocumentObject) -> list[Extrusion]:
    """Coupes des profils d'arête de ``blank`` ; ``ValueError`` traduite si une finition n'est
    pas un profil de la brute, :class:`JointFailedError` si l'un d'eux est impossible (il
    signale lui-même son erreur). Une arête native perdue après une modification de la pièce
    est ignorée : son profil la signale lui-même et le reste de la pièce suit (ADR 0063, Q3)."""
    profiles: list[Extrusion] = []
    if len(obj.Finishes) > MAX_FINISHES:
        raise ValueError(translated(_TOO_MANY_FINISHES, {"label": quoted_value(obj.Label)}))
    for finish in obj.Finishes:
        if not is_edge_profile(finish):
            raise ValueError(translated(_NOT_A_FINISH, {"label": quoted_value(finish.Label)}))
        if finish.Part != blank:
            raise ValueError(translated(_FINISH_MISMATCH, {"label": quoted_value(finish.Label)}))
        try:
            profiles.extend(edge_cuts(finish, skip_lost=True))
        except ValueError:
            raise JointFailedError from None
    return profiles


def part_machinings_of(
    obj: DocumentObject, blank: DocumentObject, *, footprints: bool = False
) -> list[MachiningSolid]:
    """Solides retirés de ``blank`` par ses usinages (``Machinings`` de ``obj``), dans l'ordre de
    la liste : les empreintes seules si ``footprints`` (retirées avant les ajouts des assemblages,
    pour qu'un tenon dans la pièce traversante reste, jv 2026-12-10), les autres usinages sinon.
    Un usinage impossible (valeur refusée, entièrement hors de la pièce) est ignoré : il
    se signale lui-même dans la vue rapport et la pièce est calculée sans lui. ``ValueError``
    traduite s'il y a plus de :data:`MAX_MACHININGS` usinages, si l'un n'est pas un usinage de
    l'atelier ou ne porte pas sur ``blank`` (pièce modifiée par un script)."""
    tools, found = split_machinings_of(obj, blank)
    return found if footprints else tools


def split_machinings_of(
    obj: DocumentObject, blank: DocumentObject
) -> tuple[list[MachiningSolid], list[MachiningSolid]]:
    """Solides des usinages de ``obj`` en un seul parcours : ceux des usinages, puis ceux des
    empreintes (voir :func:`part_machinings_of`, mêmes refus)."""
    items = list(obj.Machinings)
    if len(items) > MAX_MACHININGS:
        raise ValueError(translated(_TOO_MANY_MACHININGS, {"label": quoted_value(obj.Label)}))
    tools: list[MachiningSolid] = []
    footprints: list[MachiningSolid] = []
    for item in items:
        if not is_part_machining(item):
            raise ValueError(translated(_NOT_A_MACHINING, {"label": quoted_value(item.Label)}))
        if item.Part != blank:
            raise ValueError(translated(_MACHINING_MISMATCH, {"label": quoted_value(item.Label)}))
        try:
            (footprints if is_footprint(item) else tools).extend(machining_solids(item))
        except ValueError:
            continue
    return tools, footprints
