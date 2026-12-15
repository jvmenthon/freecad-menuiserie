# SPDX-License-Identifier: LGPL-2.1-or-later
"""Taille initiale d'une nouvelle pièce ramenée au jeu libre avant ses voisines
(``features.size_limit.limit_initial_size``, appelée à l'ouverture du panneau de création).

Le calcul pur (``core.snap.limit_dimensions``) est testé en unitaire ; ici : lecture des formes
voisines, seuil de chevauchement, cote pilotée par une expression, annuler / rétablir.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
wood_part = importlib.import_module("freecad.menuiserie.features.wood_part")
size_limit = importlib.import_module("freecad.menuiserie.features.size_limit")
placement_module = importlib.import_module("freecad.menuiserie.features.placement")
snap_targets = importlib.import_module("freecad.menuiserie.features.snap_targets")

CREATE = "Créer une pièce de bois"
DEFAULT_LENGTH = 800.0
NEIGHBOUR_X = 500.0  # la voisine occupe x de 500 à 600 : la nouvelle pièce s'arrête à 500


def _session() -> Any:
    """Session d'accrochage sans cible : la pièce neuve est posée à l'origine, sans étirement."""
    return placement_module.SnapSession(stretch=False)


def _neighbour(doc: Any, x: float) -> Any:
    """Pièce de bois de 100 x 200 x 22 mm dont l'origine est à ``x``, recalculée."""
    part = wood_part.create_wood_part(doc, length=100, width=200, thickness=22)
    part.Placement = App.Placement(App.Vector(x, 0, 0), App.Rotation())
    doc.recompute()
    return part


def _new_part(doc: Any) -> Any:
    """Pièce neuve aux cotes par défaut (800 x 200 x 22), posée à l'origine, recalculée."""
    part = wood_part.create_wood_part(doc)
    doc.recompute()
    return part


def _common_volume(left: Any, right: Any) -> float:
    return float(left.Shape.common(right.Shape).Volume)


def test_la_longueur_s_arrete_a_la_voisine(document: Any) -> None:
    neighbour = _neighbour(document, NEIGHBOUR_X)
    part = _new_part(document)
    assert size_limit.limit_initial_size(part, _session()) is True
    document.recompute()
    assert part.Length.Value == pytest.approx(NEIGHBOUR_X, abs=1.0)
    assert (part.Width.Value, part.Thickness.Value) == (200.0, 22.0)
    assert _common_volume(part, neighbour) < snap_targets.OVERLAP_MM3


def test_une_voisine_lointaine_ne_change_rien(document: Any) -> None:
    _neighbour(document, 2000.0)
    part = _new_part(document)
    assert size_limit.limit_initial_size(part, _session()) is False
    assert part.Length.Value == DEFAULT_LENGTH


def test_sans_autre_piece_rien_ne_change(document: Any) -> None:
    part = _new_part(document)
    assert size_limit.limit_initial_size(part, _session()) is False
    assert (part.Length.Value, part.Width.Value, part.Thickness.Value) == (800.0, 200.0, 22.0)


def test_une_piece_qui_ne_fait_que_toucher_ne_limite_pas(document: Any) -> None:
    """Contact par une face (volume commun nul, sous le seuil) : pas de chevauchement."""
    _neighbour(document, DEFAULT_LENGTH)  # commence où la nouvelle pièce finit
    part = _new_part(document)
    assert size_limit.limit_initial_size(part, _session()) is False
    assert part.Length.Value == DEFAULT_LENGTH


def test_une_cote_pilotee_par_une_expression_n_est_pas_ecrite(document: Any) -> None:
    _neighbour(document, NEIGHBOUR_X)
    part = _new_part(document)
    part.setExpression("Length", "800 mm")
    document.recompute()
    assert size_limit.limit_initial_size(part, _session()) is False
    assert part.Length.Value == DEFAULT_LENGTH
    assert dict(part.ExpressionEngine).get("Length") == "800 mm"


def test_annuler_puis_retablir_la_taille_limitee(document: Any) -> None:
    _neighbour(document, NEIGHBOUR_X)
    document.UndoMode = 1
    document.openTransaction(CREATE)
    part = _new_part(document)
    document.commitTransaction()
    document.openTransaction("Limiter la taille")
    assert size_limit.limit_initial_size(part, _session()) is True
    document.commitTransaction()
    document.recompute()
    assert part.Length.Value == pytest.approx(NEIGHBOUR_X, abs=1.0)
    document.undo()
    document.recompute()
    assert part.Length.Value == DEFAULT_LENGTH
    document.redo()
    document.recompute()
    assert part.Length.Value == pytest.approx(NEIGHBOUR_X, abs=1.0)
