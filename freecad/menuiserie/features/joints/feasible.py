# SPDX-License-Identifier: LGPL-2.1-or-later
"""Essai d'un assemblage qui vient d'être créé, avant son premier recalcul (ADR 0026), et
assemblages défaits ou en erreur après un recalcul (:func:`joint_problem`,
:func:`joints_in_error`).

Un assemblage impossible (pièces qui ne sont pas d'équerre, qui ne se touchent pas…) est
**défait** au recalcul, sans erreur FreeCAD : sa raison est dans ``Undone`` (ADR 0077). La
commande d'assemblage passe :func:`feasible_joint` à la fabrique de l'api (mot-clé ``check``),
qui l'appelle sans recalcul : le plan est calculé dans un ``try`` et, s'il est impossible, rien
n'est recalculé ni créé (la transaction est abandonnée).

:func:`joint_problem` et :func:`object_problem` sont la seule lecture de l'état « cassé » d'un
objet : raison de ``Undone`` pour un assemblage défait, sinon message d'erreur FreeCAD d'un
objet « Invalid » (vraie erreur de recalcul).
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any, Final, TypeVar

from freecad.menuiserie.core.geometry import PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.text import bounded_text, quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import translated, translated_errors
from freecad.menuiserie.features.joint_names import joint_label
from freecad.menuiserie.features.joints.base import (
    JointFeature,
    is_joint,
    placed_blank,
    plan_for,
)
from freecad.menuiserie.features.joints.plan_cache import cached_plan
from freecad.menuiserie.features.joints.undone import undone_reason

__all__ = [
    "either_way",
    "feasible_joint",
    "joint_problem",
    "joints_in_error",
    "object_problem",
    "plan_error",
    "plan_problem",
    "trial_blocks",
]

T = TypeVar("T")
E = TypeVar("E")

_INVALID: Final = "Invalid"
IN_ERROR: Final = QT_TRANSLATE_NOOP("Menuiserie", "« {label} » est en erreur.")


def plan_error(origin: DocumentObject, host: DocumentObject, guest: DocumentObject) -> str | None:
    """Message traduit si un assemblage du type et des paramètres de ``origin`` entre ``host`` et
    ``guest`` (aux placements et cotes actuels) serait impossible, ``None`` s'il est réalisable.
    Mêmes calculs que le recalcul (:func:`.base.plan_for`), sans créer ni modifier aucun objet ;
    un échec n'est jamais mémorisé par le cache de plans."""
    proxy: JointFeature = origin.Proxy
    return plan_problem(
        partial(cached_plan, strategy_for(proxy.KIND)),
        partial(trial_blocks, proxy.KIND, host, guest),
        partial(proxy.params, origin),
    )


def plan_problem(
    plan: Callable[[PlacedBlock, PlacedBlock, Any], object],
    blocks: Callable[[], tuple[PlacedBlock, PlacedBlock]],
    params: Callable[[], object],
) -> str | None:
    """Message traduit si ``plan`` refuse les brutes ``blocks()`` (hôte, invitée) avec les
    paramètres ``params()``, ``None`` sinon. Les deux sont lus ici : leur refus est aussi un
    message."""
    try:
        with translated_errors():
            plan(*blocks(), params())
    except ValueError as error:
        return str(error)
    return None


def either_way(attempt: Callable[[T, T], E | None], host: T, guest: T) -> E | None:
    """``None`` si ``attempt`` (refus d'un sens, ``None`` si possible) accepte les rôles donnés
    ou inversés, sinon le refus des rôles donnés."""
    problem = attempt(host, guest)
    if problem is None or attempt(guest, host) is None:
        return None
    return problem


def trial_blocks(
    kind: JointKind, host: DocumentObject, guest: DocumentObject
) -> tuple[PlacedBlock, PlacedBlock]:
    """Brutes ``host`` et ``guest`` vues par ``core`` pour l'essai d'un assemblage ``kind`` entre
    elles, sans rien écrire dans le document."""
    host_block = placed_blank(host, kind is JointKind.FOOT)
    return host_block, placed_blank(guest, frame_of=host)


def feasible_joint(joint: DocumentObject) -> DocumentObject:
    """``joint`` s'il est réalisable entre ses pièces, au besoin rôles inversés (rôles mal
    devinés) ; sinon ``ValueError`` traduite qui explique pourquoi, rôles d'origine. Aucun
    recalcul."""
    given = joint.HostPart, joint.GuestPart

    def attempt(host: DocumentObject, guest: DocumentObject) -> ValueError | None:
        if joint.HostPart != host:
            joint.HostPart, joint.GuestPart = host, guest
        try:
            plan_for(joint)
        except ValueError as error:
            return error
        return None

    problem = either_way(attempt, *given)
    if problem is not None:
        joint.HostPart, joint.GuestPart = given
        raise problem
    if joint.HostPart != given[0]:
        joint.Label = joint_label(joint)
    return joint


def object_problem(obj: DocumentObject) -> str:
    """Raison traduite pour laquelle ``obj`` est cassé, vide sinon : assemblage défait
    (``Undone``, ADR 0077), ou objet en erreur de recalcul (son message FreeCAD, à défaut « est
    en erreur »). Texte lu dans le document : borné et échappé (:func:`.bounded_text`)."""
    reason = undone_reason(obj) if is_joint(obj) else ""
    if not reason and _INVALID in obj.State:
        reason = str(obj.getStatusString() or "").strip()
        if not reason:
            return translated(IN_ERROR, {"label": quoted_value(obj.Label)})
    return bounded_text(reason) if reason else ""


def joint_problem(joint: DocumentObject) -> str:
    """Raison traduite pour laquelle l'assemblage ``joint`` ne tient pas (défait ou en erreur),
    vide s'il tient (ou s'il n'est pas encore recalculé)."""
    return object_problem(joint) if is_joint(joint) else ""


def joints_in_error(part: DocumentObject) -> dict[str, DocumentObject]:
    """Assemblages et quincailleries défaits ou en erreur qui citent la brute ``part``, par
    nom."""
    return {joint.Name: joint for joint in part.InList if joint_problem(joint)}
