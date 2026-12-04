# SPDX-License-Identifier: LGPL-2.1-or-later
"""Textes visibles de la réparation des assemblages, traduisibles (ADR 0074, spécification
« Réparer les assemblages », § 8) : actions, conflits, remarques et titres de transaction."""

from __future__ import annotations

from typing import Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated
from freecad.menuiserie.features.joint_repair_model import ActionKind, Cause
from freecad.menuiserie.features.thickness_common import length_text, quoted
from freecad.menuiserie.kit.resolve import AXIS_NAMES

__all__ = [
    "ACCEPT_TRANSACTION",
    "INITIALIZE_TRANSACTION",
    "REPAIR_TRANSACTION",
    "SEVERAL_DOCUMENTS",
    "action_text",
    "cause_text",
    "choice_text",
    "fixed_text",
    "joint_text",
    "no_joint_note",
    "not_square_text",
    "overlap_text",
    "stale_text",
    "stays_note",
    "stuck_text",
]

REPAIR_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Réparer les assemblages")
ACCEPT_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Accepter le dessin")
SEVERAL_DOCUMENTS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Réparer les assemblages : choisissez des pièces d'un seul document."
)
INITIALIZE_TRANSACTION: Final = QT_TRANSLATE_NOOP("Menuiserie", "Initialiser les références")

_STALE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Le document a changé depuis la proposition : relancez « Réparer les assemblages ».",
)
_COMPENSATE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Recaler {label} sur son dessin : {amount} ({axis}).",
)
_MOVE: Final = QT_TRANSLATE_NOOP("Menuiserie", "Déplacer {label} de {amount} ({axis}).")
_LONGER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Allonger {label} de {amount}.")
_SHORTER: Final = QT_TRANSLATE_NOOP("Menuiserie", "Raccourcir {label} de {amount}.")
_NO_JOINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{label} a changé et n'a pas d'assemblage : elle suit son dessin.",
)
_STAYS_EXPRESSION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} ne peut pas bouger : sa position suit une expression."
)
_STAYS_COPY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} ne peut pas bouger : c'est une copie de répétition."
)
_STAYS_MEMBER: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} ne peut pas bouger : elle est membre d'un ensemble."
)
_EXPRESSION: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} ne peut pas bouger : sa position ou ses cotes suivent une expression."
)
_COPY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} est une copie de répétition : elle suit sa source."
)
_MEMBER: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} est membre d'un ensemble : l'ensemble la place et fixe ses cotes."
)
_OTHER_SHAPED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} est une pièce en bois : il faudrait modifier son dessin."
)
_BOUNDS: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} sortirait des cotes permises (axe {axis}) : elle n'est pas allongée."
)
_NOT_SQUARE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{label} a changé mais n'est pas d'équerre avec {frame} : elle n'est pas réparée avec elle.",
)
_JOINT: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'assemblage « {joint} » reste impossible : {reason}"
)
_STUCK: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les pièces de l'assemblage « {joint} » ne peuvent pas suivre ensemble."
)
_FIXED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "{label} garde ses cotes : elle ne peut pas suivre."
)
_CHOICE: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "Des pièces sont retenues de part et d'autre : choisissez de garder les cotes extérieures ou "
    "l'intérieur.",
)
_FOLLOW: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "{label} est répétée avec « Suivre le redimensionnement » : son pas suit la cote de "
    "l'ensemble, elle ne peut pas changer de cote sur cet axe.",
)
_OVERLAP: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les copies de {label} se chevauchent : le pas de la répétition est gardé."
)

_BY_CAUSE: Final = {
    Cause.EXPRESSION: _EXPRESSION,
    Cause.COPY: _COPY,
    Cause.MEMBER: _MEMBER,
    Cause.OTHER_SHAPED: _OTHER_SHAPED,
    Cause.FOLLOW: _FOLLOW,
    Cause.OVERLAP: _OVERLAP,
}
_STAYS_BY_CAUSE: Final = {
    Cause.EXPRESSION: _STAYS_EXPRESSION,
    Cause.COPY: _STAYS_COPY,
    Cause.MEMBER: _STAYS_MEMBER,
}


def _axis_text(axis: int, amount: float) -> str:
    return ("+" if amount >= 0 else "-") + AXIS_NAMES[axis]


def action_text(kind: ActionKind, part: DocumentObject, axis: int, amount: float) -> str:
    """Phrase d'une action : déplacer (axe du repère de résolution) ou allonger / raccourcir."""
    params = {"label": quoted(part), "amount": length_text(amount)}
    if kind is ActionKind.RESIZE:
        return translated(_LONGER if amount > 0 else _SHORTER, params)
    params["axis"] = _axis_text(axis, amount)
    return translated(_COMPENSATE if kind is ActionKind.COMPENSATE else _MOVE, params)


def no_joint_note(part: DocumentObject) -> str:
    """Pièce modifiée sans assemblage : compensation seule."""
    return translated(_NO_JOINT, {"label": quoted(part)})


def stays_note(part: DocumentObject, cause: Cause) -> str:
    """Pièce modifiée qui ne peut pas bouger pour la raison ``cause`` : son coin bas reste fixe."""
    return translated(_STAYS_BY_CAUSE[cause], {"label": quoted(part)})


def cause_text(cause: Cause, part: DocumentObject, axis: int | None = None) -> str:
    """Phrase d'un conflit dû à ``part`` (``axis`` : pour une cote hors bornes)."""
    if cause is Cause.BOUNDS:
        names = AXIS_NAMES[axis or 0]
        return translated(_BOUNDS, {"label": quoted(part), "axis": names})
    return translated(_BY_CAUSE[cause], {"label": quoted(part)})


def not_square_text(part: DocumentObject, frame: DocumentObject) -> str:
    """Pièce modifiée qui n'est pas d'équerre avec le repère de résolution."""
    return translated(_NOT_SQUARE, {"label": quoted(part), "frame": quoted(frame)})


def joint_text(joint: DocumentObject, reason: str) -> str:
    """Assemblage encore impossible après la réparation."""
    return translated(_JOINT, {"joint": quoted_value(joint.Label), "reason": reason})


def stuck_text(joint: DocumentObject) -> str:
    """Les pièces d'un assemblage ne peuvent pas suivre ensemble (cause sans solution propre)."""
    return translated(_STUCK, {"joint": quoted_value(joint.Label)})


def fixed_text(part: DocumentObject) -> str:
    """Pièce qui garde ses cotes et ne peut pas suivre."""
    return translated(_FIXED, {"label": quoted(part)})


def choice_text() -> str:
    """Une règle de boucle est à choisir."""
    return translated(_CHOICE)


def stale_text() -> str:
    """Une pièce du plan a été supprimée depuis la proposition."""
    return translated(_STALE)


def overlap_text(part: DocumentObject) -> str:
    """Les copies de la répétition de ``part`` se chevaucheraient après la réparation."""
    return cause_text(Cause.OVERLAP, part)
