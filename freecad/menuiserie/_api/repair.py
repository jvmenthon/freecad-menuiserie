# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réparation des assemblages de la façade publique (ADR 0074, lot RA-c).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.

Réparer les assemblages après la modification d'une pièce en bois (ADR 0074) ::

    from freecad.menuiserie.api import LoopPolicy, action_key, repair_joints

    bilan = repair_joints()  # propose : actions et conflits, rien n'est écrit
    bilan = repair_joints(policy=LoopPolicy.KEEP_OUTSIDE, apply=True)  # une seule transaction
    laissees = {action_key(bilan.actions[0])}  # actions à ne pas écrire
    repair_joints(apply=True, skipped=laissees)
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

from freecad.menuiserie._api.joints import show_joint
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.joint_repair import repair_parts
from freecad.menuiserie.features.joint_repair_model import RepairOutcome
from freecad.menuiserie.features.joint_repair_skip import ActionKey
from freecad.menuiserie.kit.resolve import LoopPolicy


def repair_joints(
    parts: Iterable[DocumentObject] | None = None,
    *,
    policy: LoopPolicy | None = None,
    apply: bool = False,
    skipped: Collection[ActionKey] = (),
) -> RepairOutcome:
    """Propose (et avec ``apply=True`` écrit) la réparation des assemblages défaits par la
    modification du dessin d'une pièce en bois.

    ``parts`` : pièces en bois à contrôler (toutes celles du document actif par défaut). Une pièce
    modifiée est replacée de façon que les faces que son dessin n'a pas changées restent en place ;
    ses partenaires suivent la face qui a bougé (déplacés ou allongés). ``policy`` est la règle
    appliquée aux pièces retenues de part et d'autre (``LoopPolicy.KEEP_OUTSIDE`` : garder les
    cotes extérieures, ``LoopPolicy.KEEP_INSIDE`` : garder l'intérieur) ; sans règle, et si elle
    est nécessaire, le résultat a ``choice_required`` et rien n'est écrit.

    Renvoie les actions proposées (``actions``), les conflits restants avec leur raison traduite et
    les solutions proposées (``conflicts``), des remarques (``notes``) et ``applied``. Avec
    ``apply=True``, une seule transaction « Réparer les assemblages » est ouverte (annulable en
    une fois), le document est recalculé et chaque assemblage du groupe est contrôlé ; les
    assemblages encore impossibles sont des conflits, non supprimés.

    Ensembles : ceux qui ont un membre dans le groupe, et leurs parents, sont libérés (liaisons
    mises de côté), leurs boîtes recalées et leurs membres reliés ; un ensemble copie ou piloté par
    une formule garde ses membres bloqués (conflit). Si un ensemble ne peut pas être relié,
    ``ValueError`` traduite et rien n'est écrit. Répétitions à pas fixe : seule la source est
    écrite, les copies suivent, et les assemblages recopiés sont remis à jour (``created``
    donne ceux qui ont été créés) ; un pas qui ferait chevaucher les copies, ou une répétition
    sous « Suivre le redimensionnement », est un conflit.

    ``skipped`` : actions à ne pas écrire, par leur clé (:func:`action_key` d'une action de
    ``actions``) ; ce qu'elles devaient réparer reste défait et apparaît dans ``conflicts``."""
    outcome = repair_parts(parts, policy, apply=apply, skipped=skipped)
    for joint in outcome.created:
        show_joint(joint)
    return outcome
