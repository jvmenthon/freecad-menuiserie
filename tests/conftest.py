# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fixtures communes à tous les tests (unitaires, intégration, interface)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def sans_ordonnanceur_differe() -> Iterator[None]:
    """Remet ``defer_with(None)`` après chaque test : l'ordonnanceur de ``core.deferred`` est un
    état global du processus (ADR 0078), un test qui en pose un ne doit pas le laisser au suivant
    (audit du 2026-12-06, m11)."""
    yield
    from freecad.menuiserie.core import deferred

    deferred.defer_with(None)
