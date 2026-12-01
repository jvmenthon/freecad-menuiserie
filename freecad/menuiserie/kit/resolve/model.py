# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objets valeur du résolveur : faces, liens, rigidités, blocages, actions (ADR 0074).

Les pièces sont désignées par des identifiants opaques (``str``) : ce paquet ne connaît rien de
FreeCAD. Toutes les cotes sont dans la même unité (le millimètre pour l'atelier Menuiserie).
Un « déplacement » est l'écart, le long de l'axe, d'une face par rapport à sa position d'origine.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum, IntEnum

AXIS_COUNT = 3
AXIS_NAMES = "XYZ"

# Codes de raison des conflits.
TWO_VALUES = "two_values"
BLOCKED = "blocked"
NOT_POSITIVE = "not_positive"
BELOW_MIN = "below_min"
ABOVE_MAX = "above_max"


class Side(IntEnum):
    """Côté d'une pièce sur un axe : face basse ou face haute."""

    LOW = 0
    HIGH = 1


class LoopPolicy(Enum):
    """Règle appliquée aux faces que rien ne retient (boucle)."""

    KEEP_OUTSIDE = "keep_outside"
    KEEP_INSIDE = "keep_inside"


def check_axis(axis: int) -> None:
    """Refuse un axe hors de 0, 1, 2."""
    if axis not in range(AXIS_COUNT):
        raise ValueError(f"Axe invalide : {axis} (attendu 0, 1 ou 2).")


def check_piece(piece: str) -> None:
    """Refuse un identifiant de pièce vide."""
    if not piece:
        raise ValueError("L'identifiant d'une pièce ne peut pas être vide.")


@dataclass(frozen=True, order=True)
class Face:
    """Face d'une pièce : identifiant, axe (0, 1, 2) du repère de résolution et côté."""

    piece: str
    axis: int
    side: Side

    def __post_init__(self) -> None:
        check_piece(self.piece)
        check_axis(self.axis)

    @property
    def label(self) -> str:
        """Nom lisible et trié de la face, par exemple ``T:X+``."""
        sign = "+" if self.side is Side.HIGH else "-"
        return f"{self.piece}:{AXIS_NAMES[self.axis]}{sign}"


@dataclass(frozen=True)
class FaceLink:
    """Deux faces qui bougent ensemble (même déplacement). ``gap`` est l'écart d'origine (0 au
    contact), purement informatif : le résolveur travaille en déplacements et ne le lit pas.

    Un lien facultatif (par exemple « à fleur ») n'est appliqué que s'il ne crée pas de conflit.
    Un lien ``homologous`` relie une face d'une copie liée à la même face de sa source
    (:func:`family_links`) : il ne compte pas comme un appui pour reconnaître un bout libre.
    """

    first: Face
    second: Face
    gap: float = 0.0
    optional: bool = False
    homologous: bool = False

    def __post_init__(self) -> None:
        if self.first.axis != self.second.axis:
            raise ValueError("Un lien relie deux faces du même axe.")
        if not math.isfinite(self.gap):
            raise ValueError("L'écart gardé d'un lien doit être fini.")

    @property
    def label(self) -> str:
        """Nom lisible et trié du lien."""
        return f"{self.first.label}~{self.second.label}"


@dataclass(frozen=True)
class Weld:
    """Deux pièces soudées : mêmes écarts sur leurs six faces, aucune déformation."""

    first: str
    second: str

    def __post_init__(self) -> None:
        check_piece(self.first)
        check_piece(self.second)

    def label(self, axis: int) -> str:
        """Nom lisible et trié de la soudure sur un axe."""
        return f"{self.first}={self.second}@{AXIS_NAMES[axis]}"


@dataclass(frozen=True)
class Rigidity:
    """Pièce rigide sur un axe : ses deux faces ont le même écart.

    Facultative : pièce libre qu'on peut allonger, rigide seulement si la règle de boucle
    ``KEEP_INSIDE`` le décide.
    """

    piece: str
    axis: int
    optional: bool = False

    def __post_init__(self) -> None:
        check_piece(self.piece)
        check_axis(self.axis)

    @property
    def label(self) -> str:
        """Nom lisible et trié de la rigidité."""
        return f"{self.piece}@{AXIS_NAMES[self.axis]}"


@dataclass(frozen=True)
class Block:
    """Blocage : une face fixée à 0, ou toutes les faces de la pièce si ``face`` est ``None``."""

    piece: str
    face: Face | None = None

    def __post_init__(self) -> None:
        check_piece(self.piece)
        if self.face is not None and self.face.piece != self.piece:
            raise ValueError("La face bloquée n'appartient pas à la pièce.")


@dataclass(frozen=True, order=True)
class Imposed:
    """Écart imposé à une face (face d'une pièce modifiée)."""

    face: Face
    value: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.value):
            raise ValueError("L'écart imposé doit être fini.")


@dataclass(frozen=True)
class Piece:
    """Pièce : identifiant et taille d'origine sur chacun des trois axes."""

    id: str
    size: tuple[float, float, float]

    def __post_init__(self) -> None:
        check_piece(self.id)
        if len(self.size) != 3 or not all(math.isfinite(v) and v > 0 for v in self.size):
            raise ValueError("Les trois cotes d'une pièce doivent être finies et positives.")


@dataclass(frozen=True)
class Move:
    """Déplacement d'une pièce (écart de sa face basse sur chaque axe)."""

    piece: str
    vector: tuple[float, float, float]


@dataclass(frozen=True)
class Resize:
    """Allongement (ou raccourcissement si négatif) d'une pièce sur un axe.

    Appliqué après le déplacement, au bout haut (le déplacement porte l'écart de la face basse).
    """

    piece: str
    axis: int
    delta: float


@dataclass(frozen=True)
class Conflict:
    """Ce qui ne peut pas être appliqué : le sujet (libellé d'affichage et clé), le code de
    raison, et ce que le sujet désigne, sans avoir à relire le libellé : ``piece`` (la première
    pièce en cause), ``axis`` (0, 1, 2) et ``link`` (le lien fautif, s'il y en a un). Ces trois
    champs ne comptent pas dans l'égalité : le sujet identifie le conflit."""

    subject: str
    reason_code: str
    piece: str | None = field(default=None, compare=False)
    axis: int | None = field(default=None, compare=False)
    link: FaceLink | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Problem:
    """Problème à résoudre : pièces, liens, soudures, rigidités, blocages, écarts imposés."""

    pieces: tuple[Piece, ...]
    links: tuple[FaceLink, ...] = ()
    welds: tuple[Weld, ...] = ()
    rigidities: tuple[Rigidity, ...] = ()
    blocks: tuple[Block, ...] = ()
    imposed: tuple[Imposed, ...] = ()

    def __post_init__(self) -> None:
        ids = [piece.id for piece in self.pieces]
        if len(set(ids)) != len(ids):
            raise ValueError("Deux pièces ont le même identifiant.")
        known = set(ids)
        unknown = sorted(self._referenced() - known)
        if unknown:
            raise ValueError(f"Pièces inconnues : {', '.join(unknown)}.")

    def _referenced(self) -> set[str]:
        names = {face.piece for link in self.links for face in (link.first, link.second)}
        for weld in self.welds:
            names.update((weld.first, weld.second))
        names.update(rigidity.piece for rigidity in self.rigidities)
        names.update(block.piece for block in self.blocks)
        names.update(item.face.piece for item in self.imposed)
        return names


@dataclass(frozen=True)
class Solution:
    """Résultat : actions triées, conflits et drapeau « choix de la règle de boucle requis »."""

    actions: tuple[Move | Resize, ...] = ()
    conflicts: tuple[Conflict, ...] = ()
    choice_required: bool = False


def family_links(source: str, copy: str) -> tuple[FaceLink, ...]:
    """Liens d'une copie liée à sa source : mêmes écarts sur les six faces (pas fixe)."""
    return tuple(
        FaceLink(Face(source, axis, side), Face(copy, axis, side), homologous=True)
        for axis in range(AXIS_COUNT)
        for side in Side
    )
