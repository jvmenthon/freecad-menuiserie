# SPDX-License-Identifier: LGPL-2.1-or-later
"""Re-pose des étiquettes restées sans place libre (revue du 2026-12-18) : terminaison, plafond,
ordre gardé sans gêne, cas limites."""

from __future__ import annotations

import math
import sys
from collections.abc import Hashable, Sequence
from typing import Any

import pytest

from freecad.menuiserie.core.machining._label_spread import (
    GAP_PX,
    MAX_RESPREAD,
    LabelSlot,
    spread_labels,
)

LABEL = (55.0, 26.0)
Point = tuple[float, float]


def _box(at: Point, size: Point) -> tuple[float, float, float, float]:
    return at[0] - size[0] / 2, at[1] - size[1] / 2, at[0] + size[0] / 2, at[1] + size[1] / 2


def _touch(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    return not (
        a[2] + GAP_PX <= b[0]
        or b[2] + GAP_PX <= a[0]
        or a[3] + GAP_PX <= b[1]
        or b[3] + GAP_PX <= a[1]
    )


def _crowded(
    slots: Sequence[LabelSlot], placed: dict[Hashable, Point], walls: Sequence[tuple[Point, float]]
) -> int:
    """Nombre d'étiquettes qui touchent une poignée ou une autre étiquette."""
    rects = {slot.key: _box(placed[slot.key], slot.size) for slot in slots}
    handles = [_box(at, (2 * half, 2 * half)) for at, half in walls]
    return sum(
        any(_touch(rects[slot.key], handle) for handle in handles)
        or any(_touch(rects[slot.key], rects[o.key]) for o in slots if o is not slot)
        for slot in slots
    )


def test_aucune_etiquette_et_aucune_poignee() -> None:
    assert spread_labels([], []) == {}
    assert spread_labels([], [((0.0, 0.0), 12.0)], (0.0, 0.0, 10.0, 10.0)) == {}


def test_etiquettes_non_finies_gardent_leur_place() -> None:
    slots = [
        LabelSlot("nan", (math.nan, 0.0), (1.0, 0.0), LABEL),
        LabelSlot("inf", (0.0, math.inf), (1.0, 0.0), LABEL),
        LabelSlot("ok", (0.0, 0.0), (0.0, 0.0), LABEL),
    ]
    placed = spread_labels(slots, [])
    assert placed["ok"] == (0.0, 0.0)
    assert math.isnan(placed["nan"][0]) and math.isinf(placed["inf"][1])


def test_sans_gene_l_ordre_donne_est_garde() -> None:
    a = LabelSlot("a", (0.0, 0.0), (200.0, 0.0), LABEL)
    b = LabelSlot("b", (0.0, 0.0), (200.0, 0.0), LABEL)
    first = spread_labels([a, b], [])
    assert first["a"] == (0.0, 0.0) and first["b"] != (0.0, 0.0)
    swapped = spread_labels([b, a], [])
    assert swapped["b"] == (0.0, 0.0) and swapped["a"] != (0.0, 0.0)


def test_la_repose_libere_toutes_les_etiquettes_dans_les_deux_ordres() -> None:
    walls = [((0.0, y), 12.0) for y in (-36.0, 36.0)]
    haute = LabelSlot("haut", (0.0, 0.0), (0.0, 40.0), LABEL)
    large = LabelSlot("large", (0.0, 0.0), (400.0, 0.0), LABEL)
    view = (-300.0, -40.0, 300.0, 40.0)
    for order in ([large, haute], [haute, large]):
        assert _crowded(order, spread_labels(order, walls, view), walls) == 0


def test_seconde_etiquette_coincee_essayee_quand_la_premiere_est_deja_devant() -> None:
    """La première étiquette coincée est déjà en tête : la suivante passe devant à son tour."""
    walls = [((0.0, y), 12.0) for y in (-36.0, 0.0, 36.0)]
    walls += [((400.0, y), 12.0) for y in (-36.0, 36.0)]
    view = (-300.0, -40.0, 700.0, 40.0)
    bloquee = LabelSlot("bloquee", (0.0, 0.0), (0.0, 0.0), LABEL)  # sur une poignée, sans issue
    large = LabelSlot("large", (400.0, 0.0), (800.0, 0.0), LABEL)
    haute = LabelSlot("haut", (400.0, 0.0), (0.0, 40.0), LABEL)
    placed = spread_labels([bloquee, large, haute], walls, view)
    assert _crowded([large, haute], placed, walls) == 0


def test_plafond_de_reposes_pour_beaucoup_d_etiquettes_coincees(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """60 étiquettes dans une petite vue : au plus ``MAX_RESPREAD`` nouvelles poses."""
    module = sys.modules[spread_labels.__module__]
    original = vars(module)["_spread_in_order"]
    poses: list[int] = []

    def counted(*args: Any) -> Any:
        poses.append(1)
        return original(*args)

    monkeypatch.setattr(module, "_spread_in_order", counted)
    slots = [LabelSlot(i, (10.0 * (i % 5), 10.0 * (i // 5)), (30.0, 0.0), LABEL) for i in range(60)]
    walls = [((float(x), float(y)), 12.0) for x in range(0, 60, 20) for y in range(0, 60, 20)]
    placed = spread_labels(slots, walls, (0.0, 0.0, 200.0, 120.0))
    assert set(placed) == set(range(60))
    assert 1 < len(poses) <= 1 + MAX_RESPREAD
