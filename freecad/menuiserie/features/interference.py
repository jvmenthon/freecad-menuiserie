# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des collisions, des contacts sans assemblage et des pièces non tenues (ADR 0085).

Lecture seule du document (:mod:`.interference_read`), puis moteur pur ``core/interference``
(mesures par paquets, chemin rapide des planches brutes, rapport) avec les calculs OCC de
:mod:`.interference_occ`. Aucun objet, aucune propriété, aucune transaction, aucun recalcul : les
formes sont lues telles qu'elles sont.

Deux façons de s'en servir ::

    rapport = check_document(doc)               # synchrone

    check = start_check(doc, cache=cache)       # par paquets, pour une interface réactive
    while not check.step(0.05):                 # la lecture du document en fait partie
        afficher(check.progress)                # « Annuler » : check.cancel()
    rapport = check.report()
"""

from __future__ import annotations

from collections.abc import Sequence

from freecad.menuiserie.core.interference import (
    MAX_CHECKED_PARTS,
    InterferenceCache,
    InterferenceCheck,
    InterferenceReport,
    InterferenceSettings,
    Progress,
    ShapeOracle,
)
from freecad.menuiserie.features.cutlist_collect import checked_objects
from freecad.menuiserie.features.freecad_types import Document, DocumentObject
from freecad.menuiserie.features.interference_occ import OccOracle
from freecad.menuiserie.features.interference_read import LinkSource, check_size, read_steps

__all__ = [
    "MAX_CHECKED_PARTS",
    "InterferenceCache",
    "InterferenceCheck",
    "LinkSource",
    "Progress",
    "check_document",
    "start_check",
]


def start_check(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    settings: InterferenceSettings | None = None,
    *,
    cache: InterferenceCache | None = None,
    oracle: ShapeOracle | None = None,
    extra_links: Sequence[LinkSource] = (),
) -> InterferenceCheck:
    """Vérification de ``doc`` prête à être calculée par paquets (:meth:`InterferenceCheck.step`).

    ``objects`` (non vide) : pièces, ensembles, répétitions, Std Parts ou assemblages à vérifier
    contre tout le document ; ``settings`` : seuils (défaut : ceux de la spécification) ;
    ``cache`` : mesures gardées d'une vérification à l'autre (seules les paires dont une forme ou
    un placement a changé sont recalculées) ; ``oracle`` : calculs géométriques (OCC par
    défaut) ; ``extra_links`` : sources de liaisons déclarées en plus des assemblages (Empreinte).
    ``ValueError`` traduite si un objet est d'un autre document, ou si le document entier compte
    plus de :data:`MAX_CHECKED_PARTS` pièces (il faut alors choisir une sélection). Rien n'est lu
    ici : le document est lu par étapes, par les premiers :meth:`InterferenceCheck.step`, et une
    seule fois."""
    chosen = checked_objects(doc, objects)
    check_size(doc, chosen)
    reader = read_steps(doc, chosen, extra_links)
    return InterferenceCheck(reader, oracle or OccOracle(), settings, cache)


def check_document(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    settings: InterferenceSettings | None = None,
    *,
    cache: InterferenceCache | None = None,
) -> InterferenceReport:
    """Rapport de la vérification de ``doc`` (ou de ``objects`` contre tout le document), d'un
    seul tenant (:func:`start_check` pour le calcul par paquets et le plafond de pièces)."""
    return start_check(doc, objects, settings, cache=cache).run()
