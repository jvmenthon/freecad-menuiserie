# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides communes aux cas limites de la réparation des assemblages (ADR 0074) : validité du
document, allongement de la tablette du caisson de référence, actions d'un plan. Module d'aide des
tests d'intégration.
"""

from __future__ import annotations

from typing import Any

from tests.etat_objets import objet_invalide
from tests.integration.aides_reparation import SPAN, Caisson
from tests.integration.test_reference_encombrement import redraw

WIDTH = 120.0
MIN_DIMENSION_MM = 0.1  # core/_validation.py


def invalid(doc: Any) -> list[str]:
    """``Name`` des objets de ``doc`` invalides ou à recalculer."""
    return [obj.Name for obj in doc.Objects if objet_invalide(obj)]


def stretch(caisson: Caisson, by: float) -> None:
    """Allonge la tablette (esquisse) de ``by`` mm à droite."""
    redraw(caisson.sketches["T"], 0.0, 0.0, SPAN + by, WIDTH)


def moves(plan: Any) -> dict[tuple[str, str, int], float]:
    """Écart de chaque action du plan, par (pièce, nature, axe)."""
    return {(a.part, a.kind.value, a.axis): a.amount for a in plan.actions}
