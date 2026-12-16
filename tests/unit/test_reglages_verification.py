# SPDX-License-Identifier: LGPL-2.1-or-later
"""Réglages de « Vérifier l'assemblage », lot IC-d (ADR 0069 et 0085, spécification #307).

Quatre seuils avancés : lecture, valeurs par défaut, bornes, valeur abîmée et prise en compte à
chaque vérification.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from freecad.menuiserie.core.interference import InterferenceSettings
from freecad.menuiserie.kit.config.catalog import Kind, SettingError
from tests.unit.aides_reglages import settings_module


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Any]:
    with settings_module(monkeypatch, tmp_path) as module:
        yield module


def _keys(config: Any) -> tuple[str, ...]:
    return (
        config.CHECK_CONTACT_TOLERANCE,
        config.CHECK_MIN_VOLUME,
        config.CHECK_MIN_CONTACT_AREA,
        config.CHECK_NEAR_GAP,
    )


def test_defauts_ceux_de_la_specification(config: Any) -> None:
    values = config.settings()
    assert [values.value(key) for key in _keys(config)] == [0.01, 1.0, 100.0, 20.0]
    configured = importlib.import_module("freecad.menuiserie.features.interference_settings")
    assert configured.configured_settings() == InterferenceSettings()


def test_reglages_avances_du_groupe_verification(config: Any) -> None:
    for key in _keys(config):
        setting = config.CATALOG.get(key)
        assert setting.group == config.CHECK
        assert setting.kind is Kind.FLOAT
        assert setting.advanced
        assert not setting.remember_last
        assert setting.unit


def test_bornes_refusees_hors_limites(config: Any) -> None:
    values = config.settings()
    bounds = {
        config.CHECK_CONTACT_TOLERANCE: (0.001, 1.0),
        config.CHECK_MIN_VOLUME: (0.001, 1000.0),
        config.CHECK_MIN_CONTACT_AREA: (0.01, 10000.0),
        config.CHECK_NEAR_GAP: (1.0, 1000.0),
    }
    for key, (low, high) in bounds.items():
        assert values.set(key, low) == low
        assert values.set(key, high) == high
        for bad in (low / 2, -1.0, 0.0, high * 2, float("nan"), float("inf")):
            with pytest.raises(SettingError):
                values.set(key, bad)


def test_valeur_abimee_redonne_le_defaut(config: Any) -> None:
    for key in _keys(config):
        config.group.SetFloat(key, -5.0)
    configured = importlib.import_module("freecad.menuiserie.features.interference_settings")
    assert configured.configured_settings() == InterferenceSettings()


def test_changement_pris_a_la_verification_suivante(config: Any) -> None:
    configured = importlib.import_module("freecad.menuiserie.features.interference_settings")
    values = config.settings()
    values.set(config.CHECK_MIN_VOLUME, 5.0)
    values.set(config.CHECK_MIN_CONTACT_AREA, 250.0)
    values.set(config.CHECK_CONTACT_TOLERANCE, 0.05)
    values.set(config.CHECK_NEAR_GAP, 40.0)
    assert configured.configured_settings() == InterferenceSettings(
        contact_tolerance_mm=0.05,
        min_collision_volume_mm3=5.0,
        min_contact_area_mm2=250.0,
        near_gap_mm=40.0,
    )
