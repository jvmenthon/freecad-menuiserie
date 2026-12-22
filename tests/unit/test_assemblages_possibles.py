# SPDX-License-Identifier: LGPL-2.1-or-later
"""Menu « Assembler… » : type grisé (raison) ou actif (``None``), sur un essai de plan simulé."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.joints import JointKind
from tests.unit.aides_freecad import simulated_freecad

HOST = SimpleNamespace(Name="Host")
GUEST = SimpleNamespace(Name="Guest")


@pytest.fixture
def oracle(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, dict[str, Exception]]]:
    """Module ``availability`` dont l'essai d'un sens échoue selon le nom de l'hôte."""
    failures: dict[str, Exception] = {}

    def trial(host: Any, _guest: object, _params: object) -> None:
        if host.Name in failures:
            raise failures[host.Name]

    with simulated_freecad(monkeypatch):
        module = importlib.import_module("freecad.menuiserie.features.joints.availability")
        monkeypatch.setattr(module, "creation_params", lambda _cls, _params: None)
        monkeypatch.setattr(module, "checked_blanks", lambda _doc, host, guest: (host, guest))
        monkeypatch.setattr(module, "blank_of", lambda part: SimpleNamespace(Document=part))
        monkeypatch.setattr(module, "trial_blocks", lambda _kind, host, guest: (host, guest))
        monkeypatch.setattr(module, "strategy_for", lambda _kind: SimpleNamespace(plan=trial))
        yield module, failures


@pytest.mark.parametrize("failing", [(), ("Host",), ("Guest",)])
def test_actif_si_un_des_deux_sens_est_possible(
    oracle: tuple[Any, dict[str, Exception]], failing: tuple[str, ...]
) -> None:
    module, failures = oracle
    failures.update({name: ValueError(name) for name in failing})
    assert module.kind_problem(JointKind.MITER, HOST, GUEST) is None


def test_grise_avec_la_raison_des_roles_donnes(oracle: tuple[Any, dict[str, Exception]]) -> None:
    module, failures = oracle
    failures.update(Host=ValueError("sens direct"), Guest=ValueError("sens inverse"))
    assert module.kind_problem(JointKind.MITER, HOST, GUEST) == "sens direct"


def test_echec_inattendu_grise_avec_un_message_general(
    oracle: tuple[Any, dict[str, Exception]],
) -> None:
    module, failures = oracle
    failures["Host"] = RuntimeError("panne")
    message = module.kind_problem(JointKind.MITER, HOST, GUEST)
    assert message.startswith("Impossible de vérifier")
