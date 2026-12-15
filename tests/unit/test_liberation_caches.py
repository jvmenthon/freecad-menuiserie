# SPDX-License-Identifier: LGPL-2.1-or-later
"""Caches de formes libérés à la fermeture du dernier document (audit du 2026-12-06, F7)."""

from __future__ import annotations

import types
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import imported_with_stubs


@pytest.fixture
def release() -> Iterator[types.SimpleNamespace]:
    """``gui.cache_release`` sur un FreeCAD simulé, avec des caches remplacés par des témoins."""
    app = MagicMock()
    stubs: dict[str, Any] = {"FreeCAD": app, "Part": MagicMock()}
    with imported_with_stubs("freecad.menuiserie.gui.cache_release", stubs) as module:
        module.reset_machined_cache = MagicMock()
        module.reset_plan_cache = MagicMock()
        module.reset_material_warnings = MagicMock()
        yield types.SimpleNamespace(module=module, app=module.App)


@pytest.mark.parametrize(
    ("closing", "open_names", "last"),
    [
        ("A", ["A"], True),  # notifié avant le retrait
        ("A", [], True),  # notifié après le retrait
        ("A", ["A", "B"], False),
        ("A", ["B"], False),
    ],
)
def test_dernier_document(release: Any, closing: str, open_names: list[str], last: bool) -> None:
    assert release.module.is_last_document(closing, open_names) is last


def test_caches_vides_a_la_fermeture_du_dernier_document(release: Any) -> None:
    release.app.listDocuments.return_value = {"A": object()}
    release.module.CacheRelease().slotDeletedDocument(types.SimpleNamespace(Name="A"))
    release.module.reset_machined_cache.assert_called_once_with()
    release.module.reset_plan_cache.assert_called_once_with()
    release.module.reset_material_warnings.assert_called_once_with()


def test_caches_gardes_tant_qu_un_autre_document_est_ouvert(release: Any) -> None:
    release.app.listDocuments.return_value = {"A": object(), "B": object()}
    release.module.CacheRelease().slotDeletedDocument(types.SimpleNamespace(Name="A"))
    release.module.reset_machined_cache.assert_not_called()
    release.module.reset_plan_cache.assert_not_called()


def test_pose_et_retrait_idempotents(release: Any) -> None:
    watcher = release.module.CacheRelease()
    watcher.install()
    watcher.install()
    watcher.uninstall()
    watcher.uninstall()
    release.app.addDocumentObserver.assert_called_once_with(watcher)
    release.app.removeDocumentObserver.assert_called_once_with(watcher)
    assert not watcher.installed


def test_une_erreur_est_ecrite_sans_etre_relancee(release: Any) -> None:
    release.app.listDocuments.side_effect = RuntimeError("boum")
    release.module.CacheRelease().slotDeletedDocument(types.SimpleNamespace(Name="A"))
    release.app.Console.PrintError.assert_called_once()


def test_atelier_quitte_sans_document_ouvert_vide_les_caches(release: Any) -> None:
    release.app.listDocuments.return_value = {}
    watcher = release.module.CacheRelease()
    watcher.install()
    watcher.uninstall()
    release.module.reset_machined_cache.assert_called_once_with()
    release.module.reset_plan_cache.assert_called_once_with()
    release.module.reset_material_warnings.assert_called_once_with()


def test_atelier_quitte_avec_un_document_ouvert_garde_les_caches(release: Any) -> None:
    release.app.listDocuments.return_value = {"A": object()}
    watcher = release.module.CacheRelease()
    watcher.install()
    watcher.uninstall()
    release.module.reset_machined_cache.assert_not_called()
    release.module.reset_plan_cache.assert_not_called()


def test_retrait_sans_pose_ne_vide_rien(release: Any) -> None:
    release.app.listDocuments.return_value = {}
    release.module.CacheRelease().uninstall()
    release.module.reset_machined_cache.assert_not_called()
