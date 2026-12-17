# SPDX-License-Identifier: LGPL-2.1-or-later
"""Valeurs échangées par la vérification : natures, mesures d'une paire, lignes du rapport.

Tout est immuable. Les pièces sont désignées par un identifiant texte (le nom de l'objet du
document côté ``features/``) ; ce paquet ne connaît rien d'autre d'elles que leur boîte englobante.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Final

from freecad.menuiserie.core.geometry import Box

__all__ = [
    "NATURE_ORDER",
    "GroupFinding",
    "InterferenceInput",
    "Nature",
    "NearestPart",
    "PairFinding",
    "PairKey",
    "PairMeasures",
    "pair_key",
]

PairKey = tuple[str, str]


def pair_key(first: str, second: str) -> PairKey:
    """Paire non ordonnée sous forme canonique (identifiants triés)."""
    return (first, second) if first <= second else (second, first)


class Nature(Enum):
    """Nature d'une ligne du rapport, dans l'ordre d'affichage."""

    COLLISION = "collision"
    COLLISION_DESPITE_JOINT = "collision_despite_joint"
    UNJOINED_CONTACT = "unjoined_contact"
    NOT_HELD = "not_held"
    FLOATING = "floating"


NATURE_ORDER: Final = {nature: index for index, nature in enumerate(Nature)}  # ordre du rapport


def _require_non_negative(name: str, *values: float) -> None:
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError(f"{name} doit être un nombre fini positif ou nul.")


@dataclass(frozen=True)
class PairMeasures:
    """Mesures géométriques d'une paire de pièces, fournies par l'appelant (OCC ou calcul exact).

    ``common_volume_mm3`` et ``common_dimensions_mm`` (boîte du volume commun) valent 0 sans
    volume commun ; ``distance_mm`` est la distance minimale entre les formes ;
    ``contact_area_mm2`` la surface de contact ; ``joined`` : un assemblage, une liaison ou une
    Empreinte déclare la paire ; ``undone`` : cet assemblage est défait (ADR 0077).
    """

    common_volume_mm3: float = 0.0
    common_dimensions_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)
    distance_mm: float = 0.0
    contact_area_mm2: float = 0.0
    joined: bool = False
    undone: bool = False

    def __post_init__(self) -> None:
        _require_non_negative("Le volume commun", self.common_volume_mm3)
        _require_non_negative("Les dimensions du volume commun", *self.common_dimensions_mm)
        _require_non_negative("La distance", self.distance_mm)
        _require_non_negative("La surface de contact", self.contact_area_mm2)
        if self.undone and not self.joined:
            raise ValueError("Un assemblage défait est d'abord un assemblage déclaré.")


@dataclass(frozen=True)
class NearestPart:
    """Pièce la plus proche d'une pièce dans le vide, et distance minimale (mm)."""

    part: str
    distance_mm: float

    def __post_init__(self) -> None:
        _require_non_negative("La distance", self.distance_mm)


@dataclass(frozen=True)
class PairFinding:
    """Ligne « paire » : collision, collision malgré un assemblage ou contact sans assemblage.

    ``repair`` : l'assemblage est défait, « Réparer les assemblages » est proposé. ``copies`` :
    nombre d'autres copies de répétition identiques (« et N copies »), dont les paires sont
    listées dans ``copy_keys``.
    """

    part_a: str
    part_b: str
    nature: Nature
    measures: PairMeasures
    repair: bool = False
    copies: int = 0
    copy_keys: tuple[tuple[str, ...], ...] = ()

    def __post_init__(self) -> None:
        if self.nature not in (
            Nature.COLLISION,
            Nature.COLLISION_DESPITE_JOINT,
            Nature.UNJOINED_CONTACT,
        ):
            raise ValueError(f"Nature {self.nature.name} invalide pour une paire.")
        if self.copies < 0:
            raise ValueError("Le nombre de copies est positif ou nul.")

    @property
    def key(self) -> PairKey:
        """Paire canonique."""
        return pair_key(self.part_a, self.part_b)


@dataclass(frozen=True)
class GroupFinding:
    """Ligne « pièce ou groupe » : non tenue (``NOT_HELD``) ou dans le vide (``FLOATING``).

    ``parts`` : pièces du groupe (triées) ; ``main_parts`` : pièces du groupe principal du meuble
    (non tenu seulement) ; ``contacts`` : contacts sans assemblage rattachés à cette ligne (non
    tenu) ; ``broken`` : paires que relie un assemblage défait (non tenu) : « Réparer les
    assemblages » est proposé ; ``nearest`` et ``nearable`` : pièce la plus proche, et
    « rapprochable » si elle est à ``near_gap_mm`` ou moins (dans le vide) ; ``copies`` : nombre
    d'autres groupes identiques sur des copies de répétition (« et N copies »), dont les pièces
    sont listées dans ``copy_keys``.
    """

    nature: Nature
    parts: tuple[str, ...]
    main_parts: tuple[str, ...] = ()
    contacts: tuple[PairFinding, ...] = ()
    broken: tuple[PairKey, ...] = ()
    nearest: NearestPart | None = None
    nearable: bool = False
    copies: int = 0
    copy_keys: tuple[tuple[str, ...], ...] = ()

    def __post_init__(self) -> None:
        if self.nature not in (Nature.NOT_HELD, Nature.FLOATING):
            raise ValueError(f"Nature {self.nature.name} invalide pour un groupe.")
        if not self.parts:
            raise ValueError("Un groupe compte au moins une pièce.")
        if self.copies < 0:
            raise ValueError("Le nombre de copies est positif ou nul.")

    @property
    def key(self) -> tuple[str, ...]:
        """Identité du groupe : ses pièces."""
        return self.parts

    @property
    def repair(self) -> bool:
        """Vrai si un assemblage défait touche ce groupe."""
        return bool(self.broken)


@dataclass(frozen=True)
class InterferenceInput:
    """Tout ce que l'appelant fournit au cœur pour bâtir le rapport.

    ``boxes`` : boîte englobante globale de chaque pièce vérifiée ; ``findings`` : lignes de
    paires classées (:func:`classify_pair`) avant regroupement ; ``touching`` : toutes les paires
    en contact ou en collision, déclarées ou non ; ``links`` : paires reliées par une liaison qui
    tient ; ``depths`` : profondeur de chaque pièce dans Structure (0 si absente) ; ``nearest`` :
    pièce la plus proche de chaque pièce (utile pour celles dans le vide) ; ``origins`` : clé
    d'origine de chaque copie de répétition (la pièce elle-même si absente) ; ``undone`` : paires
    dont tous les assemblages sont défaits (ADR 0077).
    """

    boxes: Mapping[str, Box]
    findings: Collection[PairFinding] = ()
    touching: Collection[PairKey] = ()
    links: Collection[PairKey] = ()
    depths: Mapping[str, int] = field(default_factory=dict)
    nearest: Mapping[str, NearestPart] = field(default_factory=dict)
    origins: Mapping[str, str] = field(default_factory=dict)
    undone: Collection[PairKey] = ()
