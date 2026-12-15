# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets valeur de la réparation des assemblages : causes de conflit, solutions proposées,
actions, plan (ADR 0074, spécification « Réparer les assemblages », § 4.7). Aucune lecture du
document ici.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from freecad.menuiserie.core.drawn_bounds import BoundsDeltas
from freecad.menuiserie.core.repair_model import (
    SOLUTION_LABELS,
    SOLUTIONS,
    ActionKind,
    Cause,
    Permutation,
    SolutionKind,
)
from freecad.menuiserie.core.repeat import RepeatAxis
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.kit.resolve import LoopPolicy, Move, Resize

__all__ = [
    "SOLUTIONS",
    "SOLUTION_LABELS",
    "ActionKind",
    "Cause",
    "Compensation",
    "GroupPlan",
    "Modified",
    "Permutation",
    "RepairAction",
    "RepairConflict",
    "RepairOutcome",
    "RepairPlan",
    "SolutionKind",
    "Spacing",
    "conflict_of",
]


@dataclass(frozen=True)
class Modified:
    """Pièce en bois dont le dessin a changé : écarts de ses faces à la référence et cotes
    d'avant (repère de la pièce, mm)."""

    part: DocumentObject
    deltas: BoundsDeltas
    old_size: tuple[float, float, float]
    compensable: bool  # son ``Placement`` peut être déplacé (sinon : coin bas fixe)


@dataclass(frozen=True)
class Spacing:
    """Pas fixe d'une répétition sur un axe, gardé par la réparation : cote de la source le long
    de cet axe avant (mm) ; des copies qui se chevaucheraient après sont un conflit."""

    repeat: DocumentObject
    source: DocumentObject
    axis: RepeatAxis
    step: float
    old_extent: float


@dataclass(frozen=True)
class Compensation:
    """Déplacement du ``Placement`` d'une pièce modifiée de ``Δ⁻`` (repère de la pièce) ; ``turn``
    range ses axes dans le repère de résolution (une pièce compensée est d'équerre avec lui)."""

    part: DocumentObject
    vector: tuple[float, float, float]
    turn: Permutation


@dataclass(frozen=True)
class RepairAction:
    """Action proposée, pour l'API et l'aperçu : pièce (``Name``), nature, axe du repère de
    résolution (0, 1, 2), écart signé (mm) et phrase traduite."""

    kind: ActionKind
    part: str
    axis: int
    amount: float
    text: str


@dataclass(frozen=True)
class RepairConflict:
    """Ce qui n'est pas réparé : raison, objet fautif, pièces et assemblages concernés (``Name``),
    phrase traduite et solutions proposées (``LEAVE`` d'abord)."""

    cause: Cause
    subject: str
    parts: tuple[str, ...]
    joints: tuple[str, ...]
    text: str
    solutions: tuple[SolutionKind, ...]


def conflict_of(
    cause: Cause, subject: str, text: str, parts: tuple[str, ...] = (), joints: tuple[str, ...] = ()
) -> RepairConflict:
    """Conflit de raison ``cause`` avec les solutions que la spécification propose pour elle."""
    return RepairConflict(cause, subject, parts, joints, text, SOLUTIONS[cause])


@dataclass(frozen=True)
class GroupPlan:
    """Réparation d'un groupe : composante connexe de pièces assemblées autour de pièces modifiées.

    ``steps`` sont les actions du résolveur à écrire (déplacements et allongements des pièces non
    modifiées) ; ``compensations`` celles des pièces modifiées. ``frame`` est la première pièce
    modifiée, dont les axes sont ceux du repère de résolution. ``furnitures`` sont les ensembles
    libérés (leurs liaisons sont mises de côté pendant l'écriture), ``repeats`` les répétitions
    dont une pièce est dans le groupe, ``spacing`` les pas gardés.
    """

    frame: DocumentObject
    modified: tuple[Modified, ...]
    parts: tuple[DocumentObject, ...]
    joints: tuple[DocumentObject, ...]
    steps: tuple[Move | Resize, ...]
    compensations: tuple[Compensation, ...]
    actions: tuple[RepairAction, ...]
    conflicts: tuple[RepairConflict, ...]
    notes: tuple[str, ...]
    choice_required: bool
    permutations: Mapping[str, Permutation | None]  # par ``Name`` ; ``None`` : pièce soudée
    furnitures: tuple[DocumentObject, ...] = ()
    repeats: tuple[DocumentObject, ...] = ()
    spacing: tuple[Spacing, ...] = ()


@dataclass(frozen=True)
class RepairOutcome:
    """Résultat vu de l'API : actions proposées, conflits restants, remarques, besoin de choisir
    une règle de boucle, et vrai si les actions ont été écrites dans le document."""

    actions: tuple[RepairAction, ...]
    conflicts: tuple[RepairConflict, ...]
    notes: tuple[str, ...]
    choice_required: bool
    applied: bool
    created: tuple[DocumentObject, ...] = ()  # assemblages recopiés créés (répétitions)


@dataclass(frozen=True)
class RepairPlan:
    """Réparation de plusieurs groupes, sans rien d'écrit dans le document."""

    groups: tuple[GroupPlan, ...]
    policy: LoopPolicy | None
    pending: tuple[DocumentObject, ...] = ()  # pièces à référence absente, à initialiser
    released: frozenset[str] = frozenset()  # ensembles que l'utilisateur a choisi de libérer

    @property
    def actions(self) -> tuple[RepairAction, ...]:
        """Toutes les actions proposées."""
        return tuple(action for group in self.groups for action in group.actions)

    @property
    def conflicts(self) -> tuple[RepairConflict, ...]:
        """Tous les conflits."""
        return tuple(item for group in self.groups for item in group.conflicts)

    @property
    def notes(self) -> tuple[str, ...]:
        """Messages d'information (pièces sans assemblage, pièces qui ne peuvent pas bouger)."""
        return tuple(note for group in self.groups for note in group.notes)

    @property
    def choice_required(self) -> bool:
        """Vrai si une règle de boucle doit être choisie avant d'écrire."""
        return any(group.choice_required for group in self.groups)

    @property
    def modified(self) -> tuple[DocumentObject, ...]:
        """Pièces en bois modifiées de tous les groupes."""
        return tuple(item.part for group in self.groups for item in group.modified)

    @property
    def furnitures(self) -> tuple[DocumentObject, ...]:
        """Ensembles libérés de tous les groupes."""
        return tuple(item for group in self.groups for item in group.furnitures)

    @property
    def repeats(self) -> tuple[DocumentObject, ...]:
        """Répétitions dont une pièce est dans un groupe."""
        return tuple(item for group in self.groups for item in group.repeats)

    @property
    def is_empty(self) -> bool:
        """Vrai si rien n'est à réparer ni à accepter."""
        return not self.groups and not self.pending
