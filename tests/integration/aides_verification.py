# SPDX-License-Identifier: LGPL-2.1-or-later
"""Aides des tests d'intégration de la vérification des collisions (IC-b, ADR 0085).

Module d'aide importé seulement avec FreeCAD : rapport par le chemin rapide et par OCC seul,
comparaison de deux rapports, nom de la pièce affichée.
"""

from __future__ import annotations

import importlib
from dataclasses import replace
from typing import Any

import pytest

pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
engine = importlib.import_module("freecad.menuiserie.core.interference.engine")
occ = importlib.import_module("freecad.menuiserie.features.interference_occ")
reading = importlib.import_module("freecad.menuiserie.features.interference_read")
core = importlib.import_module("freecad.menuiserie.core.interference")
Nature = core.Nature


def shown(part: Any) -> str:
    """Nom de la pièce affichée de ``part`` (sa pièce usinée si elle existe)."""
    return str((api.machined_part_of(part) or part).Name)


def names_of(*parts: Any) -> tuple[str, ...]:
    """Noms des pièces affichées, triés."""
    return tuple(sorted(shown(part) for part in parts))


def occ_report(doc: Any, objects: Any = None) -> Any:
    """Rapport calculé par OCC seul : le chemin rapide des planches brutes est désactivé."""
    inputs = reading.read_inputs(doc, objects)
    parts = tuple(replace(part, block=None) for part in inputs.parts)
    return engine.InterferenceCheck(replace(inputs, parts=parts), occ.OccOracle()).run()


def _numbers(finding: Any) -> list[float]:
    m = finding.measures
    return [m.common_volume_mm3, *sorted(m.common_dimensions_mm), m.distance_mm, m.contact_area_mm2]


def _same_pair(first: Any, second: Any) -> None:
    assert (first.nature, first.key, first.copies, first.repair) == (
        second.nature,
        second.key,
        second.copies,
        second.repair,
    )
    assert (first.measures.joined, first.measures.undone) == (
        second.measures.joined,
        second.measures.undone,
    )
    assert _numbers(first) == pytest.approx(_numbers(second), rel=1e-6, abs=1e-3)


def _same_group(first: Any, second: Any) -> None:
    assert (first.nature, first.parts, first.main_parts, first.nearable) == (
        second.nature,
        second.parts,
        second.main_parts,
        second.nearable,
    )
    assert len(first.contacts) == len(second.contacts)
    for one, other in zip(first.contacts, second.contacts, strict=True):
        _same_pair(one, other)
    assert (first.nearest is None) == (second.nearest is None)
    if first.nearest is not None:
        assert first.nearest.part == second.nearest.part
        assert first.nearest.distance_mm == pytest.approx(second.nearest.distance_mm, abs=1e-3)


def assert_same_report(first: Any, second: Any) -> None:
    """Deux rapports ont les mêmes lignes (mesures égales à 1e-6 près)."""
    assert len(first.lines) == len(second.lines)
    for one, other in zip(first.lines, second.lines, strict=True):
        assert type(one) is type(other)
        (_same_group if hasattr(one, "parts") else _same_pair)(one, other)


def checked(doc: Any, objects: Any = None) -> Any:
    """Rapport de l'API, identique à celui d'OCC seul (vérifié) : ce que les tests lisent."""
    report = api.check_interferences(doc, objects)
    assert_same_report(report, occ_report(doc, objects))
    return report
