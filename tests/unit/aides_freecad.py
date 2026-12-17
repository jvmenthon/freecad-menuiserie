# SPDX-License-Identifier: LGPL-2.1-or-later
"""FreeCAD simulé pour importer ``features/`` dans les tests unitaires."""

from __future__ import annotations

import importlib
import sys
import types
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest


class Stub(types.ModuleType):
    """Module FreeCAD de remplacement : tout attribut inconnu est un ``MagicMock``."""

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        value = MagicMock(name=name)
        setattr(self, name, value)
        return value


@contextmanager
def simulated_freecad(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """``FreeCAD`` et ``Part`` simulés (traduction neutre) le temps du bloc ; les modules de
    ``features/`` importés dans le bloc sont retirés de ``sys.modules`` à la sortie (les autres
    tests ne doivent pas les voir). Donne la liste des avertissements écrits."""
    report: list[str] = []
    freecad: Any = Stub("FreeCAD")
    freecad.Qt = types.SimpleNamespace(translate=lambda _context, text: text)
    freecad.Console = types.SimpleNamespace(PrintWarning=report.append, PrintError=report.append)
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "FreeCAD", freecad)
    monkeypatch.setitem(sys.modules, "Part", Stub("Part"))
    try:
        yield report
    finally:
        for name in set(sys.modules) - before:
            if name.startswith(("freecad.menuiserie.features", "freecad.menuiserie._api")) or (
                name == "freecad.menuiserie.api"
            ):
                del sys.modules[name]
        features = sys.modules.get("freecad.menuiserie")
        if features is not None and hasattr(features, "features"):
            delattr(features, "features")


@contextmanager
def imported_with_stubs(module: str, stubs: dict[str, Any]) -> Iterator[Any]:
    """Module ``module`` importé avec les modules ``stubs`` (nom → doublure) à la place des vrais ;
    à la sortie, les modules de l'atelier importés dans le bloc sont retirés et les modules
    remplacés rendus, pour ne pas fausser les autres tests."""
    before = set(sys.modules)
    saved = {name: sys.modules.get(name) for name in stubs}
    sys.modules.update(stubs)
    try:
        yield importlib.import_module(module)
    finally:
        for name in set(sys.modules) - before:
            if name.startswith("freecad.menuiserie"):
                del sys.modules[name]
                parent_name, _, child = name.rpartition(".")
                parent = sys.modules.get(parent_name)
                if parent is not None and hasattr(parent, child):
                    delattr(parent, child)  # sinon « from paquet import module » le rend périmé
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous


SHAPE_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


class Qt:
    """Constantes Qt distinctes, pour que le filtre d'évènements distingue les cas."""

    LeftButton, RightButton = 1, 2
    AltModifier, MetaModifier, ShiftModifier = 4, 8, 16
    MouseButtonPress, MouseButtonRelease, MouseMove = "press", "release", "move"
    MouseButtonDblClick, KeyPress, ShortcutOverride = "dblclick", "key", "shortcut"
    KeyRelease = "keyrelease"


@contextmanager
def shape_handles_module() -> Iterator[Any]:
    """``gui.shape_handles`` importé avec FreeCAD, PySide et Coin3D remplacés par des doublures
    (``PySide.QtCore.Qt`` et ``QEvent`` : :class:`Qt`)."""
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["PySide"].QtCore.Qt = Qt
    stubs["PySide"].QtCore.QEvent = Qt
    with imported_with_stubs("freecad.menuiserie.gui.shape_handles", stubs) as module:
        yield module


def shape_handles(
    module: Any,
    size: Any,
    press: Callable[[Any, Any], bool],
    *,
    releases: bool = False,
) -> Any:
    """Poignées de ``module`` (:func:`shape_handles_module`) sur un contrôleur doublé : ``press``
    répond aux appuis, ``releases`` au relâchement ; pixels et vue 3D pris tels quels."""
    editor = SimpleNamespace(
        press=press,
        release=lambda: releases,
        move=lambda _port, _at, _fine: False,
        edit=None,
        label_size=None,
    )
    vars(sys.modules[module.FaceHandles.__module__])["is_viewport_3d"] = lambda _widget: True
    handles = module.ShapeHandles(editor, MagicMock(), size)
    handles._pointer = SimpleNamespace(  # pylint: disable=protected-access
        pixel=lambda _viewport, event: (event.position().x(), event.position().y()),
        expect=lambda _event: None,
        stop=lambda: None,
    )
    return handles


def mouse_event(kind: str, button: int = Qt.LeftButton, modifiers: int = 0) -> Any:
    """Évènement souris doublé, au pixel (10, 20)."""
    return SimpleNamespace(
        type=lambda: kind,
        button=lambda: button,
        modifiers=lambda: modifiers,
        position=lambda: SimpleNamespace(x=lambda: 10.0, y=lambda: 20.0),
    )
