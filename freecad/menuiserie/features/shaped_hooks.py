# SPDX-License-Identifier: LGPL-2.1-or-later
"""Référence du dessin d'une pièce en bois inscrite dans le crochet de sa restauration (ADR 0081).

``shaped_part`` ne connaît pas ``drawn_reference`` (qui lit la pièce en bois) : ce module,
importé par ``features/__init__.py``, inscrit :func:`initialize_reference` dans
``SHAPED_PARTS.restored``.
"""

from __future__ import annotations

import traceback

import FreeCAD as App

from freecad.menuiserie.core.drawn_bounds import Bounds
from freecad.menuiserie.features.drawn_bounds_store import read_bounds, write_bounds
from freecad.menuiserie.features.drawn_reference import (
    DRAWN_BOUNDS,
    SOURCE_BOUNDS,
    accept_reference,
)
from freecad.menuiserie.features.freecad_types import DocumentObject
from freecad.menuiserie.features.hooks import SHAPED_PARTS
from freecad.menuiserie.features.repeat_kind import is_copy
from freecad.menuiserie.features.shaped_part import shaped_form

__all__ = ["initialize_reference"]


def initialize_reference(obj: DocumentObject) -> bool:
    """Référence du dessin de ``obj`` absente (document d'avant l'ADR 0074) : le dessin tel qu'il
    est enregistré, lu dans sa source, est pris pour référence dès l'ouverture. Sinon, une esquisse
    modifiée avant le premier contrôle de l'atelier serait prise pour référence et la réparation
    ne verrait rien à faire. Rien pour une copie liée (sa référence est celle de sa source), ni si
    la source est illisible (le contrôle de l'atelier l'initialisera). Vrai si elle est écrite.

    Une source absente ou refusée (``ValueError``, ``TypeError`` : erreurs traduites de l'atelier)
    ne dit rien ; toute autre erreur est écrite dans la vue rapport (audit du 2026-12-06, F10),
    sans interrompre la réouverture du document."""
    if read_bounds(obj, SOURCE_BOUNDS) is not None or is_copy(obj):
        return False
    try:
        form = shaped_form(obj)
    except (ValueError, TypeError):
        return False  # source absente ou refusée : l'état de la pièce le dira au recalcul
    except Exception:  # pylint: disable=broad-exception-caught
        App.Console.PrintWarning(traceback.format_exc())  # bug : visible, sans bloquer
        return False
    write_bounds(obj, DRAWN_BOUNDS, Bounds(*form.bounds))
    return accept_reference(obj)


def _restored(obj: DocumentObject) -> None:
    initialize_reference(obj)


SHAPED_PARTS.restored.register(_restored)
