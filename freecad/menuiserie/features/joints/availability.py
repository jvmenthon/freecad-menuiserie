# SPDX-License-Identifier: LGPL-2.1-or-later
"""Types d'assemblage réalisables entre deux pièces, sans rien créer (menu « Assembler… »).

L'essai reproduit celui d'une commande d'assemblage : contrôles de la fabrique
(:func:`.factories.checked_blanks`), paramètres d'un assemblage neuf
(:func:`.factories.creation_params`, puis les valeurs dérivées de l'atelier), plan de la
stratégie, rôles dans un sens ou dans l'autre (:func:`.feasible.feasible_joint`). Aucun objet du
document n'est créé ni modifié, aucune transaction n'est ouverte.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.joints import JointKind
from freecad.menuiserie.core.text import bounded_text
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.i18n import report_warning, translated, translated_errors
from freecad.menuiserie.features.joints.base import JointFeature
from freecad.menuiserie.features.joints.dovetail import DovetailJoint
from freecad.menuiserie.features.joints.dowels import DowelJoint
from freecad.menuiserie.features.joints.factories import checked_blanks, creation_params
from freecad.menuiserie.features.joints.feasible import trial_plan
from freecad.menuiserie.features.joints.glue import GlueJoint
from freecad.menuiserie.features.joints.half_lap import HalfLapJoint
from freecad.menuiserie.features.joints.miter import MiterJoint
from freecad.menuiserie.features.joints.mortise_tenon import MortiseTenonJoint
from freecad.menuiserie.features.joints.rabbet import RabbetJoint
from freecad.menuiserie.features.joints.slots import BiscuitJoint, LooseTenonJoint
from freecad.menuiserie.features.joints.tongue_groove import TongueGrooveJoint
from freecad.menuiserie.features.machined_part import blank_of

__all__ = ["kind_problem"]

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
_TRIAL_FAILED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Vérification d'un assemblage impossible : {error}"
)


def kind_problem(kind: JointKind, host: DocumentObject, guest: DocumentObject) -> str | None:
    """``None`` si un assemblage ``kind`` aux paramètres par défaut est réalisable entre ``host``
    et ``guest`` (pièces de bois ou usinées), dans un sens ou dans l'autre ; sinon la raison
    traduite, celle des rôles donnés. Ne lève pas : un échec inattendu (pièce disparue…) donne
    un message général et un avertissement dans la vue rapport."""
    try:
        joint_class = _CLASSES[kind]
        with translated_errors():
            params = joint_class.completed(creation_params(joint_class, {}))
        problem = _oriented_problem(kind, host, guest, params)
        if problem is None or _oriented_problem(kind, guest, host, params) is None:
            return None
    except ValueError as error:
        return str(error)
    except Exception as error:  # le menu doit s'ouvrir quoi qu'il arrive
        report_warning(translated(_TRIAL_FAILED, {"error": bounded_text(repr(error))}))
        return translated(_UNKNOWN)
    return problem


def _oriented_problem(
    kind: JointKind, host: DocumentObject, guest: DocumentObject, params: Any
) -> str | None:
    """Raison du refus avec ``host`` pour hôte et ``guest`` pour invitée, ``None`` si possible."""
    try:
        host_blank, guest_blank = checked_blanks(blank_of(host).Document, host, guest)
        with translated_errors():
            trial_plan(kind, host_blank, guest_blank, params)
    except ValueError as error:
        return str(error)
    return None
