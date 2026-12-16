# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des collisions et des contacts de la façade publique (ADR 0085).

Module privé : importer par :mod:`freecad.menuiserie.api`, la façade publique.
"""

from __future__ import annotations

from collections.abc import Sequence

from freecad.menuiserie.core.interference import InterferenceReport, InterferenceSettings
from freecad.menuiserie.features import interference
from freecad.menuiserie.features.freecad_types import Document, DocumentObject


def check_interferences(
    doc: Document,
    objects: Sequence[DocumentObject] | None = None,
    settings: InterferenceSettings | None = None,
) -> InterferenceReport:
    """Vérifie les collisions, les contacts sans assemblage et les pièces non tenues ou dans le
    vide de ``doc`` et rend le rapport (:class:`InterferenceReport`).

    Pièces vérifiées : forme affichée (pièce usinée si elle existe), à leur position globale ;
    quincaillerie, pièces rapportées des assemblages et objets d'autres ateliers sont ignorés.
    ``objects`` (non vide) : pièces, ensembles, répétitions ou Std Parts à vérifier contre tout le
    document (seules les lignes qui les concernent sont rendues) ; ``None`` : tout le document.
    ``settings`` : seuils (:class:`InterferenceSettings`, défauts de la spécification : 0,01 mm,
    1 mm³, 100 mm²). Lecture seule : aucun objet ajouté, aucune transaction, aucun recalcul.
    ``ValueError`` traduite pour un objet d'un autre document."""
    return interference.check_document(doc, objects, settings)
