# SPDX-License-Identifier: LGPL-2.1-or-later
"""Les montages de référence couvrent tout le registre des assemblages (``JointKind``).

Les propriétés transverses (persistance, annulation, usinage, débit, répétition, Std Part, ...)
sont parcourues sur ``MONTAGES`` : un nouveau type d'assemblage sans montage fait échouer ce
fichier, donc la CI, au lieu d'échapper silencieusement à ces vérifications.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind, strategy_for
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import MONTAGES, PROXIES, SCENARIOS, Scenario, build

pytestmark = pytest.mark.integration

api = importlib.import_module("freecad.menuiserie.api")


def test_un_montage_par_type_du_registre() -> None:
    assert set(MONTAGES) == set(JointKind)
    assert all(strategy_for(kind).kind is kind for kind in MONTAGES)


def test_les_montages_sont_coherents() -> None:
    for kind, scenario in MONTAGES.items():
        assert scenario.kind is kind
        assert scenario.factory in PROXIES
        assert callable(getattr(api, scenario.factory)), scenario.name
    assert len({scenario.factory for scenario in MONTAGES.values()}) == len(JointKind)
    assert all(scenario in MONTAGES.values() for scenario in SCENARIOS)
    assert set(PROXIES) == {scenario.factory for scenario in MONTAGES.values()}


@pytest.mark.parametrize("scenario", MONTAGES.values(), ids=lambda s: s.name)
def test_volumes_attendus_de_chaque_type(document: Any, scenario: Scenario) -> None:
    """Chaque montage construit l'assemblage du type et donne les volumes usinés attendus."""
    montage = build(document, scenario)
    montage.assert_expected()
    assert montage.joint.isValid()
    assert montage.joint.Placement == montage.host.Placement
    assert type(montage.joint.Proxy).__module__.endswith(PROXIES[scenario.factory][0])
    assert api.machined_part_of(montage.host).Joints.count(montage.joint) == 1
    assert stale_or_invalid(document) == []
