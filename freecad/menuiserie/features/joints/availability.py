# SPDX-License-Identifier: LGPL-2.1-or-later
"""Types d'assemblage réalisables entre deux pièces, sans rien créer (menu « Assembler… »).

L'essai reproduit celui d'une commande d'assemblage : contrôles de la fabrique
(:func:`.factories.checked_blanks`), paramètres d'un assemblage neuf
(:func:`.factories.creation_params`, puis les valeurs dérivées de l'atelier), plan de la
stratégie (sans le mémoriser), rôles dans un sens ou dans l'autre
(:func:`.feasible.feasible_joint`). Pour des pièces proches, le même essai est fait sur les blocs
tels qu'après le rapprochement (:func:`..near_gap.closing_reshape`). Aucun objet du document n'est
créé ni modifié, aucune transaction n'est ouverte.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

from freecad.menuiserie.core.geometry import PlacedBlock
from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.text import bounded_text
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.joints.base import JointFeature
from freecad.menuiserie.features.joints.dovetail import DovetailJoint
from freecad.menuiserie.features.joints.dowels import DowelJoint
from freecad.menuiserie.features.joints.factories import checked_blanks, creation_params
from freecad.menuiserie.features.joints.feasible import trial_blocks
from freecad.menuiserie.features.joints.glue import GlueJoint
from freecad.menuiserie.features.joints.half_lap import HalfLapJoint
from freecad.menuiserie.features.joints.miter import MiterJoint
from freecad.menuiserie.features.joints.mortise_tenon import MortiseTenonJoint
from freecad.menuiserie.features.joints.rabbet import RabbetJoint
from freecad.menuiserie.features.joints.slots import BiscuitJoint, LooseTenonJoint
from freecad.menuiserie.features.joints.tongue_groove import TongueGrooveJoint
from freecad.menuiserie.features.machined_part import blank_of
from freecad.menuiserie.features.near_gap import Reshape, closing_options, closing_reshape

__all__ = ["closing_ways", "fits_once_closed", "kind_problem"]

# Types à deux pièces proposés par « Assembler… ».
_CLASSES: Final[Mapping[JointKind, type[JointFeature]]] = {
    joint_class.KIND: joint_class
    for joint_class in (
        MortiseTenonJoint,
        TongueGrooveJoint,
        RabbetJoint,
        DowelJoint,
        HalfLapJoint,
        DovetailJoint,
        MiterJoint,
        LooseTenonJoint,
        BiscuitJoint,
        GlueJoint,
    )
}
_UNKNOWN: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Impossible de vérifier cet assemblage entre ces deux pièces."
)
_CLOSING_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Vérification d'un rapprochement impossible : {error}"
)
_TRIAL_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Vérification de l'assemblage « {kind} » impossible : {error}"
)


def kind_problem(kind: JointKind, host: DocumentObject, guest: DocumentObject) -> str | None:
    """``None`` si un assemblage ``kind`` aux paramètres par défaut est réalisable entre ``host``
    et ``guest`` (pièces de bois ou usinées), dans un sens ou dans l'autre ; sinon la raison
    traduite, celle des rôles donnés. Ne lève pas : un échec inattendu (pièce disparue…) donne
    un message général et un avertissement dans la vue rapport."""
    try:
        return _either_way(kind, host, guest, _default_params(kind), None)
    except (TypeError, ValueError) as error:
        return str(error)
    except Exception as error:  # le menu doit s'ouvrir quoi qu'il arrive
        _warn(kind.value, error)
        return translated(_UNKNOWN)


def closing_ways(host: DocumentObject, guest: DocumentObject) -> tuple[str, ...]:
    """Façons de rapprocher ``host`` et ``guest`` avant de les assembler (ADR 0039), vide s'il
    n'y en a pas (pièces en contact, éloignées, objet qui n'est pas une pièce). Ne lève pas."""
    try:
        closing = closing_options(host, guest)
    except (TypeError, ValueError):
        return ()
    except Exception as error:  # le menu doit s'ouvrir quoi qu'il arrive
        report_warning(translated(_CLOSING_FAILED, {"error": bounded_text(repr(error))}))
        return ()
    return () if closing is None else tuple(closing.options)


def fits_once_closed(
    kind: JointKind, host: DocumentObject, guest: DocumentObject, ways: Iterable[str]
) -> bool:
    """Vrai si un assemblage ``kind`` est réalisable après l'un des rapprochements ``ways``
    (:func:`closing_ways`). Ne lève pas."""
    try:
        params = _default_params(kind)
        return any(
            _either_way(kind, host, guest, params, closing_reshape(host, guest, how)) is None
            for how in ways
        )
    except (TypeError, ValueError):
        return False
    except Exception as error:  # le menu doit s'ouvrir quoi qu'il arrive
        _warn(kind.value, error)
        return False


def _warn(kind: str, error: Exception) -> None:
    params = {"kind": kind, "error": bounded_text(repr(error))}
    report_warning(translated(_TRIAL_FAILED, params))


def _default_params(kind: JointKind) -> Any:
    joint_class = _CLASSES[kind]
    with translated_errors():
        return joint_class.completed(creation_params(joint_class, {}))


def _either_way(
    kind: JointKind,
    host: DocumentObject,
    guest: DocumentObject,
    params: Any,
    reshape: Reshape | None,
) -> str | None:
    """``None`` si un des deux sens est possible, sinon la raison des rôles donnés."""
    problem = _oriented_problem(kind, host, guest, params, reshape)
    if problem is None or _oriented_problem(kind, guest, host, params, reshape) is None:
        return None
    return problem


def _oriented_problem(
    kind: JointKind,
    host: DocumentObject,
    guest: DocumentObject,
    params: Any,
    reshape: Reshape | None,
) -> str | None:
    """Raison du refus avec ``host`` pour hôte et ``guest`` pour invitée, ``None`` si possible."""
    try:
        blanks = checked_blanks(blank_of(host).Document, host, guest)
        with translated_errors():
            blocks = trial_blocks(kind, *blanks)
            if reshape is not None:
                blocks = _reshaped(reshape, blanks, blocks)
            strategy_for(kind).plan(*blocks, params)
    except (TypeError, ValueError) as error:
        return str(error)
    return None


def _reshaped(
    reshape: Reshape,
    blanks: tuple[DocumentObject, DocumentObject],
    blocks: tuple[PlacedBlock, PlacedBlock],
) -> tuple[PlacedBlock, PlacedBlock]:
    """``blocks`` après le rapprochement de celle des ``blanks`` qu'il change."""
    host, guest = (
        reshape.applied(block) if blank == reshape.piece else block
        for blank, block in zip(blanks, blocks, strict=True)
    )
    return host, guest
