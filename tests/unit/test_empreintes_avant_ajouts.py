# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreintes retirées avant les ajouts des assemblages (jv 2026-12-10) : partage des usinages
entre empreintes et autres, clé du cache. FreeCAD simulé (ordre réel : tests/integration)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


@pytest.fixture
def modules(monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    with simulated_freecad(monkeypatch):
        names = ("machined_plans", "machined_cache", "solids")
        yield SimpleNamespace(
            **{
                name: importlib.import_module(f"freecad.menuiserie.features.{name}")
                for name in names
            }
        )


def _item(blank: Any, label: str) -> Any:
    return SimpleNamespace(Label=label, Part=blank)


def _partition(modules: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any]:
    plans = modules.machined_plans
    blank = SimpleNamespace(Label="P1")
    items = [_item(blank, "perçage"), _item(blank, "empreinte"), _item(blank, "découpe")]
    monkeypatch.setattr(plans, "is_part_machining", lambda _item: True)
    monkeypatch.setattr(plans, "is_footprint", lambda item: item.Label == "empreinte")
    monkeypatch.setattr(plans, "machining_solids", lambda item: [item.Label])
    return SimpleNamespace(Label="P1 (usinée)", Machinings=items), blank


def test_empreintes_et_autres_usinages_sont_disjoints_et_complets(
    modules: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    obj, blank = _partition(modules, monkeypatch)
    plans = modules.machined_plans
    assert plans.part_machinings_of(obj, blank) == ["perçage", "découpe"]
    assert plans.part_machinings_of(obj, blank, footprints=True) == ["empreinte"]


def test_cle_du_cache_change_avec_les_empreintes(modules: SimpleNamespace) -> None:
    blank = SimpleNamespace(
        Length=SimpleNamespace(Value=600), Width=SimpleNamespace(Value=400),
        Thickness=SimpleNamespace(Value=18),
    )  # fmt: skip
    extra = modules.solids.ExtraTools
    cache = modules.machined_cache
    plain = cache.machining_key(blank, [], [], extra())
    with_footprint = cache.machining_key(blank, [], [], extra(footprints=("x",)))
    in_machinings = cache.machining_key(blank, [], [], extra(machinings=("x",)))
    assert plain is not None and with_footprint is not None and in_machinings is not None
    assert len({plain, with_footprint, in_machinings}) == 3


def test_extra_tools_garde_l_ordre_des_champs_existants(modules: SimpleNamespace) -> None:
    """Les groupes existants gardent leur rang ; les empreintes sont ajoutées à la fin."""
    assert modules.solids.ExtraTools._fields == ("trims", "profiles", "machinings", "footprints")
