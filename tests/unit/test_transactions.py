# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gestionnaire de contexte unique des transactions (audit F1, F6) sur un document simulé."""

from __future__ import annotations

import sys
import types
from collections.abc import Iterator
from typing import Any

import pytest

from tests.unit.aides_freecad import simulated_freecad


class FakeDoc:
    """Document simulé qui note l'ouverture, la validation et l'abandon des transactions."""

    def __init__(
        self, *, pending: bool = False, abort_fails: bool = False, commit_fails: bool = False
    ) -> None:
        self.HasPendingTransaction = pending
        self.log: list[str] = []
        self._abort_fails = abort_fails
        self._commit_fails = commit_fails

    def openTransaction(self, title: str) -> None:
        self.log.append(f"open {title}")
        self.HasPendingTransaction = True

    def commitTransaction(self) -> None:
        self.log.append("commit")
        if self._commit_fails:
            raise RuntimeError("validation impossible")
        self.HasPendingTransaction = False

    def abortTransaction(self) -> None:
        self.log.append("abort")
        self.HasPendingTransaction = False
        if self._abort_fails:
            raise RuntimeError("abandon impossible")


@pytest.fixture(name="module")
def transactions_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import transactions

        yield transactions


def test_sortie_normale_valide(module: Any) -> None:
    doc = FakeDoc()
    with module.in_transaction(doc, "Titre"):
        doc.log.append("travail")
    assert doc.log == ["open Titre", "travail", "commit"]


@pytest.mark.parametrize("error", [ValueError("x"), KeyboardInterrupt(), SystemExit(1)])
def test_toute_exception_abandonne_et_se_propage(module: Any, error: BaseException) -> None:
    doc = FakeDoc()
    with pytest.raises(type(error)), module.in_transaction(doc, "Titre"):
        raise error
    assert doc.log == ["open Titre", "abort"]


def test_fermeture_du_generateur_abandonne(module: Any) -> None:
    doc = FakeDoc()
    manager = module.in_transaction(doc, "Titre")
    manager.__enter__()
    manager.gen.close()  # GeneratorExit : ni validée ni laissée ouverte
    assert doc.log == ["open Titre", "abort"]


def test_transaction_de_l_appelant_laissee_a_l_appelant(module: Any) -> None:
    doc = FakeDoc(pending=True)  # macro ou script qui a déjà modifié le document
    with module.in_transaction(doc, "Titre"):
        pass
    with pytest.raises(ValueError, match="x"), module.in_transaction(doc, "Titre"):
        raise ValueError("x")
    assert doc.log == []  # ni ouverte (FreeCAD couperait celle de l'appelant), ni validée


@pytest.mark.parametrize(("own", "pending", "opened"), [(True, True, True), (False, False, False)])
def test_own_explicite_l_emporte(module: Any, own: bool, pending: bool, opened: bool) -> None:
    doc = FakeDoc(pending=pending)
    with module.in_transaction(doc, "Titre", own=own):
        pass
    assert bool(doc.log) is opened


def test_own_for_traduit_le_parametre_public(module: Any) -> None:
    assert module.own_for(True) is True  # toujours ouverte ici, comme avant l'audit
    assert module.own_for(False) is False  # celle de l'appelant


def test_echec_de_l_abandon_ne_masque_pas_l_erreur_d_origine(
    module: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[str] = []
    freecad: Any = sys.modules["FreeCAD"]
    monkeypatch.setattr(freecad, "Console", types.SimpleNamespace(PrintError=errors.append))
    doc = FakeDoc(abort_fails=True)
    with pytest.raises(ValueError, match="origine"), module.in_transaction(doc, "Titre"):
        raise ValueError("origine")
    assert "abandon impossible" in errors[0]


def test_sans_transaction_en_cours_l_atelier_ouvre_la_sienne(module: Any) -> None:
    """``own=None`` : un document sans modification en attente reçoit celle de l'atelier."""
    doc = FakeDoc(pending=False)
    with module.in_transaction(doc, "Titre"):
        pass
    assert doc.log == ["open Titre", "commit"]


def test_validation_qui_echoue_abandonne_et_se_propage(module: Any) -> None:
    doc = FakeDoc(commit_fails=True)
    with pytest.raises(RuntimeError, match="validation"), module.in_transaction(doc, "Titre"):
        pass
    assert doc.log == ["open Titre", "commit", "abort"]
    assert not doc.HasPendingTransaction


def test_own_none_imbrique_dans_une_transaction_ouverte_ici_ne_l_ouvre_pas_deux_fois(
    module: Any,
) -> None:
    """``own=None`` : la transaction ouverte ici par l'extérieur est celle de l'appelant."""
    doc = FakeDoc()
    with module.in_transaction(doc, "Externe"), module.in_transaction(doc, "Interne", own=None):
        doc.log.append("travail")
    assert doc.log == ["open Externe", "travail", "commit"]
    with module.in_transaction(doc, "Seule", own=None):
        pass
    assert doc.log[-2:] == ["open Seule", "commit"]
