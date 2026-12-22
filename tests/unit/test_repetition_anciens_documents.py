# SPDX-License-Identifier: LGPL-2.1-or-later
"""Documents enregistrés avant les bornes du pas et de la longueur d'une répétition (audit de la
PR #303, reviewer R3) : ils se relisent sans refus, la valeur est ramenée à la borne avec un
avertissement, et « décocher Suivre le redimensionnement » ne lève pas."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from typing import Any

import pytest

from freecad.menuiserie.core.repeat import (
    AxisRepeat,
    RepeatAxis,
    RepeatError,
    RepeatParams,
    SpacingMode,
    clamp_grid,
)
from tests.unit.aides_freecad import simulated_freecad

X = RepeatAxis.X


def quantity(value: float) -> types.SimpleNamespace:
    return types.SimpleNamespace(Value=value)


def stored(spacing: str, *, count: int = 3, step: float, span: float) -> types.SimpleNamespace:
    """Répétition lue d'un document : une ligne sur X, valeurs brutes."""
    return types.SimpleNamespace(
        Label="Répétition",
        Spacing=spacing,
        Axis="X",
        Count=count,
        Step=quantity(step),
        Span=quantity(span),
        Reverse=False,
        Axis2="None",
        Axis3="None",
        CopyJoints=True,
        FollowResize=True,
    )


# --- Noyau ---------------------------------------------------------------------------------


def test_pas_trop_petit_et_longueur_trop_grande_sont_ramenes_aux_bornes() -> None:
    grid = (AxisRepeat(X, 3, 0.05, 30_000.0),)
    lines, found = clamp_grid(grid, SpacingMode.STEP_ON_SPAN)
    assert (lines[0].step, lines[0].span) == (0.1, 20_000.0)
    assert [(item.old, item.new) for item in found] == [(0.05, 0.1), (30_000.0, 20_000.0)]
    RepeatParams(spacing=SpacingMode.STEP_ON_SPAN, grid=lines)  # ne lève plus


def test_seuls_les_champs_du_mode_sont_touches() -> None:
    grid = (AxisRepeat(X, 3, 0.05, 30_000.0),)
    by_step, found_step = clamp_grid(grid, SpacingMode.COUNT_AND_STEP)
    assert (by_step[0].step, by_step[0].span) == (0.1, 30_000.0) and len(found_step) == 1
    by_span, found_span = clamp_grid(grid, SpacingMode.COUNT_ON_SPAN)
    assert (by_span[0].step, by_span[0].span) == (0.05, 20_000.0) and len(found_span) == 1


def test_valeurs_dans_les_bornes_et_valeurs_invalides_restent_telles_quelles() -> None:
    grid = (AxisRepeat(X, 3, 0.1, 20_000.0), AxisRepeat(RepeatAxis.Y, 2, 0.0, 5.0))
    lines, found = clamp_grid(grid, SpacingMode.STEP_ON_SPAN)
    assert lines == grid and found == ()
    with pytest.raises(RepeatError):  # le noyau refuse toujours un pas nul
        RepeatParams(spacing=SpacingMode.COUNT_AND_STEP, grid=(lines[1],))
    nan_span, none_found = clamp_grid(
        (AxisRepeat(X, 3, 5.0, float("nan")),), SpacingMode.COUNT_ON_SPAN
    )
    assert none_found == () and nan_span[0].span != nan_span[0].span


# --- Lecture du document ---------------------------------------------------------------------


@pytest.fixture
def repeat_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    with simulated_freecad(monkeypatch) as report:
        module = importlib.import_module("freecad.menuiserie.features.repeat")
        yield types.SimpleNamespace(module=module, report=report)


def test_relecture_d_un_pas_trop_petit_avertit_sans_refuser(repeat_module: Any) -> None:
    repeat = stored("CountAndStep", step=0.05, span=0.0)
    params = repeat_module.module.stored_params(repeat)
    assert params.grid[0].step == 0.1
    assert len(repeat_module.report) == 1 and "0,1 à 20 000 mm" in repeat_module.report[0]
    assert repeat.Step.Value == 0.05  # le document n'est pas modifié


def test_ancienne_repetition_ne_recopie_pas_les_usinages(repeat_module: Any) -> None:
    """Sans ``CopyMachinings`` (document d'avant l'ADR 0090), les copies restent non usinées."""
    old = stored("CountAndStep", step=100.0, span=0.0)
    assert repeat_module.module.stored_params(old).copy_machinings is False
    old.CopyMachinings = True
    assert repeat_module.module.stored_params(old).copy_machinings is True


def test_relecture_sans_valeur_hors_bornes_n_avertit_pas(repeat_module: Any) -> None:
    repeat = stored("CountAndStep", step=0.1, span=30_000.0)  # la longueur n'est pas utilisée
    assert repeat_module.module.stored_params(repeat).grid[0].step == 0.1
    assert repeat_module.report == []


def test_decocher_suivre_sur_un_pas_calcule_trop_petit_ne_leve_pas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """100 copies « sur une longueur » de 5 mm : pas calculé de 0,05 mm, passage en « nombre et
    pas »."""
    with simulated_freecad(monkeypatch) as report:
        module = importlib.import_module("freecad.menuiserie.features.joint_repair_repeat")
        written: list[RepeatParams] = []
        repeat = stored("CountOnSpan", count=99, step=0.05, span=5.0)
        monkeypatch.setattr(module, "sources_of", lambda _repeat: ["source"])
        monkeypatch.setattr(module.repeat_stop, "kept_stops", lambda *_: ())
        monkeypatch.setattr(module.repeat_stop, "bounded_params", lambda _s, params, *_: params)
        monkeypatch.setattr(module.repeat_copies, "resolve_for", lambda *_: None)
        monkeypatch.setattr(
            module.repeat_copies, "apply_repeat", lambda _r, params, _s: written.append(params)
        )
        module.uncheck_follow(repeat)
    assert len(written) == 1
    assert written[0].spacing is SpacingMode.COUNT_AND_STEP and not written[0].follow_resize
    assert written[0].grid[0].step == 0.1
    assert len(report) == 1
