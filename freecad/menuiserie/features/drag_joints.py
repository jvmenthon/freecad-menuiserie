# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assemblages défaits par un déplacement, au relâchement (ADR 0026, qui modifie B7 de l'ADR 0021).

Un glissement (souris) ou une distance définie déplace la brute sans recalcul. Au relâchement,
avant tout recalcul, :func:`settle_joints` essaie le plan de chaque assemblage lié à la pièce
(``plan_for``, dans un ``try``, sans recalcul) : un recalcul qui lèverait ``ValueError`` ferait
imprimer la trace Python par FreeCAD. Pour les assemblages qui ne tiennent plus, la fonction de
choix ``choose`` (injectée : la fenêtre est dans ``gui/``, rien d'interactif ici) décide :

- ``True`` : les assemblages sont supprimés (:func:`remove_joints`), avec leurs pièces usinées
  devenues sans assemblage, et le déplacement est gardé ;
- ``False`` : :class:`DragCancelledError`, l'appelant remet la pièce où elle était.

Le contrôle est commun à tout changement de ``Placement`` fait par les outils de l'atelier :
glissement et « Définir une distance » (``part_drag.end_drag``), rotation du panneau de la pièce
(:func:`rotate_checked`).

Sans fonction de choix (script, API), rien n'est décidé : B7 d'origine (déplacement gardé,
avertissement).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from typing import Final

import FreeCAD as App

from freecad.menuiserie.core.i18n import QT_TRANSLATE_NOOP
from freecad.menuiserie.core.snap import Turn
from freecad.menuiserie.core.text import quoted_value
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.furniture import has_member_properties
from freecad.menuiserie.features.furniture_members import remove_members
from freecad.menuiserie.features.i18n import report_warning, translated
from freecad.menuiserie.features.joints.base import is_joint, plan_for
from freecad.menuiserie.features.joints.feasible import joint_problem, joints_in_error
from freecad.menuiserie.features.machined_part import (
    has_tools,
    machined_part_of,
    remove_machined_part,
    show_blank,
)
from freecad.menuiserie.features.placement import SnapSession, rotate_part

__all__ = [
    "DragCancelledError",
    "JointChoice",
    "RemovalChoice",
    "broken_joints",
    "delete_machined_part",
    "invalid_joints",
    "new_joint_warnings",
    "remove_joints",
    "rotate_checked",
    "settle_joints",
]

# Fonction de choix : reçoit les libellés (entre guillemets) des assemblages défaits ; vrai =
# supprimer les assemblages et garder le déplacement, faux = annuler le déplacement.
JointChoice = Callable[[Sequence[str]], bool]

# Fonction de choix de la suppression d'une pièce usinée : reçoit son libellé et ceux de ses
# assemblages (entre guillemets) ; vrai = supprimer les assemblages puis la pièce, faux = annuler.
RemovalChoice = Callable[[str, Sequence[str]], bool]

_REMOVED: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "L'assemblage {labels} a été supprimé : le déplacement le défaisait."
)
_REMOVED_MANY: Final = QT_TRANSLATE_NOOP(
    "Menuiserie", "Les assemblages {labels} ont été supprimés : le déplacement les défaisait."
)


class DragCancelledError(Exception):
    """Le déplacement est annulé au relâchement (choix « Annuler le déplacement », Échap ou
    fenêtre fermée) : la pièce est revenue où elle était, rien n'est à signaler."""


def invalid_joints(part: DocumentObject) -> frozenset[str]:
    """Noms des assemblages de la brute ``part`` déjà en erreur avant un changement de position :
    ils ne sont pas défaits par lui."""
    return frozenset(joints_in_error(part))


def broken_joints(
    part: DocumentObject, already_invalid: frozenset[str] = frozenset()
) -> list[DocumentObject]:
    """Assemblages liés à la brute ``part`` dont le plan d'usinage est impossible maintenant
    (``ValueError`` traduite de ``plan_for``), sans recalcul ; ceux de ``already_invalid`` (noms),
    déjà défaits avant le déplacement, ne comptent pas."""
    broken: list[DocumentObject] = []
    # ``InList`` cite un objet une fois par lien : doublons retirés, ordre gardé.
    for joint in {obj.Name: obj for obj in part.InList}.values():
        if not is_joint(joint) or joint.Name in already_invalid:
            continue
        try:
            plan_for(joint)
        except ValueError:
            broken.append(joint)
    return broken


def remove_joints(joints: Sequence[DocumentObject]) -> None:
    """Supprime ``joints`` (logique existante : la pièce usinée est recalculée sans eux) puis
    chaque pièce usinée de leurs pièces qui n'a plus d'assemblage (:func:`remove_machined_part`,
    la brute est réaffichée). Sans recalcul ni transaction : à l'appelant."""
    if not joints:
        return
    document = joints[0].Document
    machined: list[DocumentObject] = []
    for joint in joints:
        for part in (joint.HostPart, joint.GuestPart):
            found = None if part is None else machined_part_of(part)
            if found is not None and found not in machined:
                machined.append(found)
    for name in dict.fromkeys(joint.Name for joint in joints):  # une seule fois chacun
        if document.getObject(name) is not None:
            document.removeObject(name)
    for found in machined:
        if not has_tools(found):
            remove_machined_part(found)


def _all_inside(machined: DocumentObject, deleted: Collection[str]) -> bool:
    """Vrai si ``machined`` porte des assemblages et que chacun, avec ses deux pièces (brutes ou
    usinées), est dans ``deleted`` : rien ne les relie à l'extérieur de la suppression."""
    joints = list(machined.Joints)
    if not joints:
        return False
    deleted = set(deleted)
    for joint in joints:
        names = {joint.Name}
        for part in (joint.HostPart, joint.GuestPart):
            if part is None:
                return False
            found = machined_part_of(part)
            names |= {part.Name} | ({found.Name} if found is not None else set())
        if not names <= deleted:
            return False
    return True


def delete_machined_part(
    machined: DocumentObject, choose: RemovalChoice, deleted: Collection[str] = ()
) -> bool:
    """Suppression, depuis l'interface, de la pièce usinée ``machined`` (``onDelete``).

    Sans assemblage : la brute est réaffichée et le résultat est vrai, FreeCAD supprime la pièce
    lui-même. Avec assemblages, ``choose`` décide (sans transaction ni recalcul, ils sont à
    l'appelant) : faux = rien ne change et la suppression est refusée ; vrai = la pièce entière
    disparaît : retrait de son ensemble si elle en est membre, :func:`remove_joints` (assemblages
    puis pièces usinées vides), puis la brute, dont la source est réaffichée si c'est une pièce
    en forme libre. Les objets sont alors déjà détruits : le résultat est faux, pour que FreeCAD
    ne supprime pas un objet qui n'existe plus.

    ``deleted`` : noms des objets supprimés en même temps (Std Part de l'ensemble supprimé avec
    son contenu). Si tous les assemblages de la pièce et leurs pièces en font partie, aucun lien
    n'en sort : pas de question, FreeCAD supprime l'ensemble de ces objets."""
    if _all_inside(machined, deleted):
        show_blank(getattr(machined, "Base", None))
        return True
    joints = list(machined.Joints)
    finishes = [*machined.Finishes, *machined.Machinings]  # profils et usinages : supprimés avec
    blank = getattr(machined, "Base", None)
    if not joints and not finishes:
        show_blank(blank)
        return True
    labels = [f"« {quoted_value(item.Label)} »" for item in (*joints, *finishes)]
    if not choose(f"« {quoted_value(machined.Label)} »", labels):
        return False
    document, name = machined.Document, machined.Name
    if blank is not None and has_member_properties(blank):
        # Les voisines ne citent plus la pièce. Le message « reste dans son Std Part » est omis :
        # la pièce, assemblée par définition, disparaît juste après avec ses assemblages.
        remove_members([blank])
    for finish in finishes:
        document.removeObject(finish.Name)
    remove_joints(joints)
    if document.getObject(name) is not None:  # pièce non retrouvée par ses assemblages
        remove_machined_part(machined)
    if blank is not None and document.getObject(blank.Name) is not None:
        source = getattr(blank, "Source", None)
        document.removeObject(blank.Name)
        if source is not None:
            source.Visibility = True
    return False


def settle_joints(
    part: DocumentObject, already_invalid: frozenset[str], choose: JointChoice | None
) -> list[str]:
    """Avant le recalcul : teste les assemblages de ``part`` (:func:`broken_joints`) et, s'il y en
    a, demande à ``choose``. Renvoie le message (vue rapport) des assemblages supprimés, vide si
    rien n'est défait ou sans ``choose``. ``DragCancelledError`` si ``choose`` renvoie faux ;
    l'appelant remet la pièce."""
    if choose is None:
        return []
    broken = broken_joints(part, already_invalid)
    if not broken:
        return []
    labels = [f"« {quoted_value(joint.Label)} »" for joint in broken]
    if not choose(labels):
        raise DragCancelledError
    remove_joints(broken)
    template = _REMOVED if len(labels) == 1 else _REMOVED_MANY
    return [translated(template, {"labels": ", ".join(labels)})]


def rotate_checked(
    part: DocumentObject,
    turn: Turn,
    session: SnapSession | None = None,
    choose: JointChoice | None = None,
) -> bool:
    """:func:`~freecad.menuiserie.features.placement.rotate_part` avec le contrôle des assemblages
    (ADR 0026) : en modification (sans ``session``), le quart de tour est écrit sans recalcul,
    puis les assemblages de ``part`` sont essayés (:func:`settle_joints`). Supprimés au choix de
    ``choose`` (avertissement dans la vue rapport, rotation gardée), ou rotation annulée :
    ``Placement`` redevient celui d'avant, celui de la pièce usinée aussi, et le résultat est
    faux. Faux aussi si une expression pilote le ``Placement`` (comme ``rotate_part``)."""
    if session is not None or choose is None:
        return rotate_part(part, turn, session)
    previous, invalid = App.Placement(part.Placement), invalid_joints(part)
    if not rotate_part(part, turn):
        return False
    try:
        messages = settle_joints(part, invalid, choose)
    except DragCancelledError:
        part.Placement = previous
        machined = machined_part_of(part)
        if machined is not None:
            machined.Placement = previous
        return False
    for message in messages:
        report_warning(message)
    return True


_NO_LONGER_TOUCHING: Final = QT_TRANSLATE_NOOP(
    "Menuiserie",
    "L'assemblage « {label} » ne touche plus ses pièces après le déplacement : {detail}",
)


def new_joint_warnings(raw: DocumentObject, already_invalid: Collection[str]) -> list[str]:
    """Avertissement pour chaque assemblage de la brute ``raw`` devenu invalide (B7), hors ceux
    qui l'étaient déjà : le glissement est gardé, on prévient seulement (règle Q4 de J4)."""
    warnings = []
    for name, joint in joints_in_error(raw).items():
        if name not in already_invalid:
            detail = joint_problem(joint)  # déjà borné
            params = {"label": quoted_value(joint.Label), "detail": detail}
            warnings.append(translated(_NO_LONGER_TOUCHING, params))
    return warnings
