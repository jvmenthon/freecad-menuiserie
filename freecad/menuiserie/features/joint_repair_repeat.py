# SPDX-License-Identifier: LGPL-2.1-or-later
"""Écriture de la réparation côté répétitions (ADR 0074, spécification « Réparer les assemblages »,
§ 4.5, 5 et 8) : assemblages recopiés remis à jour, « Suivre le redimensionnement » décoché,
copies dissociées, pas gardés. Ni transaction ni recalcul final : l'appelant les gère.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from freecad.menuiserie.core.geometry import CONTACT_TOLERANCE_MM
from freecad.menuiserie.core.repeat import SpacingMode
from freecad.menuiserie.features import repeat_copies, repeat_stop
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair_model import (
    Cause,
    RepairConflict,
    Spacing,
    conflict_of,
)
from freecad.menuiserie.features.joint_repair_scope import families_of, size_along
from freecad.menuiserie.features.joint_repair_text import overlap_text
from freecad.menuiserie.features.repeat import (
    cell_of,
    copies_of,
    repeat_of,
    sources_of,
    stored_params,
)
from freecad.menuiserie.features.repeat_dissociate import dissociate_repeat
from freecad.menuiserie.features.repeat_joints import skipped_message, update_joints
from freecad.menuiserie.features.thickness_common import is_alive, size_state

__all__ = ["dissociate_copies", "overlaps", "uncheck_follow_of", "update_repeats"]


def update_repeats(
    repeats: Iterable[DocumentObject],
) -> tuple[list[DocumentObject], tuple[str, ...]]:
    """Assemblages recopiés des ``repeats`` remis à jour comme à « Modifier la répétition » :
    impossibles supprimés, possibles créés (``CopyJoints`` vrai seulement). Renvoie les
    assemblages créés et l'avertissement des non recopiés. Les copies doivent être à leur place :
    chaque copie est recalculée avant le jugement."""
    created: list[DocumentObject] = []
    messages: list[str] = []
    for repeat in sorted({r.Name: r for r in repeats if is_alive(r)}.values(), key=_name):
        if not repeat.CopyJoints:
            continue
        cells = {cell_of(copy) for copy in copies_of(repeat)}
        update = update_joints(repeat, enabled=True, cells=cells)
        created.extend(update.created)
        messages.extend(skipped_message(update))
    return created, tuple(messages)


def _name(obj: DocumentObject) -> str:
    return str(obj.Name)


def uncheck_follow(repeat: DocumentObject) -> None:
    """Retire « Suivre le redimensionnement » de ``repeat`` comme le fait le panneau Répéter
    (expressions du pas retirées, copies réécrites, assemblages recopiés mis à jour). Le pas
    reste celui d'avant (entraxe gardé, spécification § 5) : la répétition passe en « nombre et
    pas »."""
    sources = sources_of(repeat)
    params = replace(stored_params(repeat), follow_resize=False, spacing=SpacingMode.COUNT_AND_STEP)
    stops = repeat_stop.kept_stops(repeat, params, None)
    params = repeat_stop.bounded_params(sources, params, stops, repeat)
    repeat_copies.resolve_for(sources, params)
    repeat_copies.apply_repeat(repeat, params, stops)


def uncheck_follow_of(parts: Iterable[DocumentObject]) -> bool:
    """:func:`uncheck_follow` pour chaque répétition sous « Suivre le redimensionnement » dont
    une des ``parts`` est la source ou une copie ; vrai si l'une l'a été."""
    found = {
        family.repeat.Name: family.repeat
        for part in parts
        for family in families_of(part)
        if family.followed
    }
    for name in sorted(found):
        uncheck_follow(found[name])
    return bool(found)


def dissociate_copies(parts: Iterable[DocumentObject]) -> bool:
    """Dissocie (ADR 0067) la répétition de chacune des ``parts`` qui est une copie liée ; vrai si
    l'une l'a été."""
    found = {rep.Name: rep for part in parts if (rep := repeat_of(part)) is not None}
    for name in sorted(found):
        dissociate_repeat(found[name])
    return bool(found)


def overlaps(spacings: Iterable[Spacing]) -> list[RepairConflict]:
    """Conflits des pas gardés : la cote de la source le long de l'axe dépasse maintenant le pas
    alors qu'elle ne le dépassait pas avant la réparation (les copies se chevauchent)."""
    found: dict[str, RepairConflict] = {}
    for item in spacings:
        if not (is_alive(item.source) and is_alive(item.repeat)):
            continue
        extent = size_along(item.source, item.axis, size_state(item.source))
        limit = abs(item.step) + CONTACT_TOLERANCE_MM
        if extent is not None and extent > limit >= item.old_extent:
            text = overlap_text(item.source)
            found.setdefault(
                item.repeat.Name,
                conflict_of(Cause.OVERLAP, item.repeat.Name, text, (item.source.Name,)),
            )
    return list(found.values())
