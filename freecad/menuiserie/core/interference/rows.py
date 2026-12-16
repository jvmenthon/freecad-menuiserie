# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lignes du tableau de la vérification : texte de chaque colonne, pièces visées et actions
proposées selon la nature (ADR 0085, maquette B).

Pur Python : le tableau Qt (``gui/interference_dock.py``) ne fait qu'afficher ces lignes. Un
groupe « non tenu » est suivi, en retrait, des contacts sans assemblage qui lui sont rattachés
(chacun avec ses propres actions).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Final

from freecad.menuiserie.core.interference.model import (
    GroupFinding,
    Nature,
    PairFinding,
    PairKey,
    pair_key,
)
from freecad.menuiserie.core.interference.report import InterferenceReport, ReportLine
from freecad.menuiserie.core.interference.text import (
    Translate,
    describe_line,
    detail_text,
    nature_text,
)

__all__ = ["ReportRow", "RowAction", "actions_for", "build_rows"]

_TIMES: Final = " \N{MULTIPLICATION SIGN} "


class RowAction(Enum):
    """Action proposée en bout de ligne."""

    ASSEMBLE = "assemble"  # « Assembler… » : choix du type d'assemblage
    IMPRINT = "imprint"  # « Empreinte… » (ADR 0083)
    GLUE = "glue"  # « Coller » : assemblage Collage sur la paire
    MOVE_CLOSER = "move_closer"  # « Rapprocher… » : fenêtre Déplacer / Agrandir (ADR 0039)
    REPAIR = "repair"  # « Réparer les assemblages » (ADR 0074) : assemblage défait


@dataclass(frozen=True)
class ReportRow:
    """Une ligne du tableau.

    ``line`` : la ligne du rapport ; ``parts`` : pièces à sélectionner ; ``pair`` : paire que
    visent les actions (``None`` : aucune action possible) ; ``contacts`` : paires dont le volume
    commun et la face de contact sont mis en évidence ; ``nested`` : contact rangé sous une ligne
    « non tenue ».
    """

    line: ReportLine
    nature: Nature
    nature_text: str
    parts: tuple[str, ...]
    parts_text: str
    detail: str
    description: str
    actions: tuple[RowAction, ...]
    pair: PairKey | None
    contacts: tuple[PairKey, ...]
    nested: bool = False


def actions_for(
    line: ReportLine, *, has_pair: bool = True, imprint_available: bool = False
) -> tuple[RowAction, ...]:
    """Actions proposées pour ``line`` selon sa nature ; ``has_pair`` : une paire de pièces est
    connue pour agir ; ``imprint_available`` : la commande Empreinte existe. « Réparer les
    assemblages » est proposé dès qu'un assemblage défait est en cause."""
    if not has_pair:
        return ()
    repair = (RowAction.REPAIR,) if line.repair else ()
    if line.nature is Nature.COLLISION:
        return (RowAction.ASSEMBLE, *((RowAction.IMPRINT,) if imprint_available else ()))
    if line.nature is Nature.UNJOINED_CONTACT:
        return (RowAction.GLUE, RowAction.ASSEMBLE)
    if line.nature is Nature.NOT_HELD:
        # Seul un assemblage défait relie la pièce : le réparer, pas en poser un autre.
        only_broken = isinstance(line, GroupFinding) and line.repair and not line.contacts
        return repair if only_broken else (RowAction.ASSEMBLE, *repair)
    if line.nature is Nature.FLOATING:
        nearable = isinstance(line, GroupFinding) and line.nearable
        return (RowAction.ASSEMBLE, *((RowAction.MOVE_CLOSER,) if nearable else ()))
    return repair  # collision malgré un assemblage : le réparer s'il est défait, sinon rien


def _group_pair(line: GroupFinding) -> PairKey | None:
    """Paire visée par un groupe : le contact qui le relie au groupe principal, sinon le premier
    contact, sinon sa première liaison défaite ; pour une pièce dans le vide, elle et sa voisine la
    plus proche."""
    if line.nature is Nature.FLOATING:
        return None if line.nearest is None else pair_key(line.parts[0], line.nearest.part)
    main = set(line.main_parts)
    keys = [contact.key for contact in line.contacts]
    toward_main = [key for key in keys if (key[0] in main) != (key[1] in main)]
    found = toward_main or keys or list(line.broken)
    return found[0] if found else None


def _labelled(names: tuple[str, ...], labels: Mapping[str, str], joiner: str) -> str:
    return joiner.join(labels.get(name, name) for name in names)


def _row(
    line: ReportLine,
    translate: Translate | None,
    labels: Mapping[str, str],
    imprint_available: bool,
    *,
    nested: bool = False,
) -> ReportRow:
    parts: tuple[str, ...]
    contacts: tuple[PairKey, ...]
    if isinstance(line, PairFinding):
        parts = (line.part_a, line.part_b)
        pair: PairKey | None = line.key
        contacts = (line.key,)
        text = _labelled(parts, labels, _TIMES)
    else:
        parts = line.parts
        pair = _group_pair(line)
        contacts = tuple(contact.key for contact in line.contacts)
        text = _labelled(parts, labels, ", ")
    return ReportRow(
        line=line,
        nature=line.nature,
        nature_text=nature_text(line.nature, translate),
        parts=parts,
        parts_text=text,
        detail=detail_text(line, translate, labels),
        description=describe_line(line, translate, labels),
        actions=actions_for(line, has_pair=pair is not None, imprint_available=imprint_available),
        pair=pair,
        contacts=contacts,
        nested=nested,
    )


def build_rows(
    report: InterferenceReport,
    translate: Translate | None = None,
    labels: Mapping[str, str] | None = None,
    *,
    imprint_available: bool = False,
) -> tuple[ReportRow, ...]:
    """Lignes du tableau, dans l'ordre du rapport ; sous un groupe « non tenu », ses contacts
    sans assemblage en retrait. ``labels`` : nom affiché de chaque pièce (l'identifiant sinon)."""
    names = labels if labels is not None else {}
    rows: list[ReportRow] = []
    for line in report.lines:
        rows.append(_row(line, translate, names, imprint_available))
        if isinstance(line, GroupFinding) and line.nature is Nature.NOT_HELD:
            rows.extend(
                _row(contact, translate, names, imprint_available, nested=True)
                for contact in line.contacts
            )
    return tuple(rows)
