# SPDX-License-Identifier: LGPL-2.1-or-later
"""Double-clic sur la vue 3D pendant l'édition d'une forme (retour de jv du 2026-12-10) : un
second clic rapide est traité comme un clic, sauf hors geste de la forme (Alt, bouton droit,
rien sous le curseur), où il reste au filtre de double-clic de l'atelier."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import Any

import pytest

from freecad.menuiserie.core.machining import PartSize
from tests.unit.aides_freecad import Qt as _Qt
from tests.unit.aides_freecad import mouse_event, shape_handles, shape_handles_module

SIZE = PartSize(800.0, 200.0, 18.0)


@pytest.fixture(name="shape_module")
def _shape_module() -> Iterator[Any]:
    with shape_handles_module() as module:
        yield module


def make(shape_module: Any, presses: list[bool], *, releases: bool = False) -> Any:
    """Poignées dont le contrôleur répond tour à tour aux appuis par ``presses``."""
    answers = iter(presses)
    shape = shape_handles(shape_module, SIZE, lambda _port, _at: next(answers), releases=releases)
    shape._port = object()  # pylint: disable=protected-access
    return shape


def evenement(kind: str, button: int = _Qt.LeftButton, modifiers: int = 0) -> Any:
    return mouse_event(kind, button, modifiers)


def envoyer(shape: Any, kind: str, button: int = _Qt.LeftButton, modifiers: int = 0) -> bool:
    return bool(shape.handle(object(), evenement(kind, button, modifiers)))


def test_double_clic_appelle_le_controleur_comme_un_appui(shape_module: Any) -> None:
    calls: list[str] = []

    def press(_port: Any, _at: Any) -> bool:
        calls.append("press")
        return True

    shape = make(shape_module, [True])
    shape.editor.press = press
    assert envoyer(shape, _Qt.MouseButtonDblClick) is True
    assert calls == ["press"]


def test_double_clic_seul_garde_son_relachement(shape_module: Any) -> None:
    shape = make(shape_module, [True])
    assert envoyer(shape, _Qt.MouseButtonDblClick) is True
    assert envoyer(shape, _Qt.MouseButtonRelease) is True
    assert envoyer(shape, _Qt.MouseButtonRelease) is False  # une seule fois


def test_double_clic_hors_forme_n_est_pas_consomme_ni_son_relachement(shape_module: Any) -> None:
    shape = make(shape_module, [True, False])
    assert envoyer(shape, _Qt.MouseButtonPress) is True
    assert envoyer(shape, _Qt.MouseButtonRelease) is True
    assert envoyer(shape, _Qt.MouseButtonDblClick) is False
    assert envoyer(shape, _Qt.MouseButtonRelease) is False  # l'ancien appui consommé est oublié


@pytest.mark.parametrize("modifiers", [_Qt.AltModifier, _Qt.MetaModifier])
def test_double_clic_avec_alt_ou_meta_reste_a_la_vue(shape_module: Any, modifiers: int) -> None:
    shape = make(shape_module, [True])  # press ne doit même pas être appelé
    assert envoyer(shape, _Qt.MouseButtonDblClick, modifiers=modifiers) is False


def test_double_clic_du_bouton_droit_reste_a_la_vue(shape_module: Any) -> None:
    shape = make(shape_module, [True])
    assert envoyer(shape, _Qt.MouseButtonDblClick, button=_Qt.RightButton) is False


def test_double_clic_sans_plan_reste_a_la_vue(shape_module: Any) -> None:
    shape = make(shape_module, [True])
    shape._port = None  # pylint: disable=protected-access
    assert envoyer(shape, _Qt.MouseButtonDblClick) is False


def test_double_clic_hors_vue_3d_reste_a_la_vue(shape_module: Any) -> None:
    shape = make(shape_module, [True])
    vars(sys.modules[shape_module.FaceHandles.__module__])["is_viewport_3d"] = lambda _w: False
    assert envoyer(shape, _Qt.MouseButtonDblClick) is False


def test_double_clic_pendant_un_glissement_laisse_le_controleur_decider(
    shape_module: Any,
) -> None:
    """Un double-clic pendant un glissement (second appui sans relâchement) repasse par ``press`` :
    le contrôleur reste seul juge, le filtre ne garde pas d'état de plus."""
    shape = make(shape_module, [True, True], releases=True)
    assert envoyer(shape, _Qt.MouseButtonPress) is True
    assert envoyer(shape, _Qt.MouseButtonDblClick) is True
    assert envoyer(shape, _Qt.MouseButtonRelease) is True
