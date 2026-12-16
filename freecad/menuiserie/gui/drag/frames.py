# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dernier rendu de chaque vue 3D, relu par la sonde de l'incrustation (``overlay.py``) et lu par
les projections de :class:`~freecad.menuiserie.gui.drag.view.ViewPort`.

Les rendus sont rangés par nœud racine de la vue (adresse du nœud Coin : pivy crée un nouvel
objet Python à chaque lecture d'un nœud). Aucun import de pivy ni de Qt.
"""

from __future__ import annotations

import contextlib
from typing import Any

from freecad.menuiserie.core.render_frame import RenderFrame

__all__ = ["forget", "latest", "node_key", "record"]

_FRAMES: dict[int, RenderFrame] = {}


def node_key(node: Any) -> int | None:
    """Clé d'un nœud Coin (son adresse) ; ``None`` sans nœud lisible."""
    with contextlib.suppress(AttributeError, RuntimeError, TypeError, ValueError):
        return int(node.this)
    return None


def record(key: int | None, frame: RenderFrame) -> None:
    """Rendu ``frame`` vu sous le nœud ``key`` (ignoré sans clé ou s'il est invalide)."""
    if key is not None and frame.valid():
        _FRAMES[key] = frame


def latest(key: int | None) -> RenderFrame | None:
    """Dernier rendu vu sous le nœud ``key``, ``None`` s'il n'y en a pas."""
    return None if key is None else _FRAMES.get(key)


def forget(key: int | None) -> None:
    """Rendu du nœud ``key`` oublié (incrustation retirée)."""
    if key is not None:
        _FRAMES.pop(key, None)
