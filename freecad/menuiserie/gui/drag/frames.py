# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dernier rendu de chaque vue 3D, relu par la sonde de l'incrustation (``overlay.py``) et lu par
les projections de :class:`~freecad.menuiserie.gui.drag.view.ViewPort`.

Les rendus sont rangés par nœud racine de la vue (adresse du nœud Coin : pivy crée un nouvel
objet Python à chaque lecture d'un nœud). Plusieurs incrustations peuvent sonder la même racine :
le rendu n'est oublié qu'au retrait de la dernière. Un rendu isolé d'une autre taille de fenêtre
(vignette à l'enregistrement, image exportée) ne remplace pas celui de la vue : une nouvelle
taille n'est retenue qu'à son second rendu de suite. Aucun import de pivy ni de Qt.
"""

from __future__ import annotations

import contextlib
from typing import Any

from freecad.menuiserie.core.render_frame import RenderFrame

__all__ = ["forget", "hold", "latest", "node_key", "record", "release"]

_FRAMES: dict[int, RenderFrame] = {}
_CANDIDATES: dict[int, RenderFrame] = {}  # rendu d'une nouvelle taille, vu une seule fois
_HOLDERS: dict[int, int] = {}


def node_key(node: Any) -> int | None:
    """Clé d'un nœud Coin (son adresse) ; ``None`` sans nœud lisible."""
    with contextlib.suppress(AttributeError, RuntimeError, TypeError, ValueError):
        return int(node.this)
    return None


def record(key: int | None, frame: RenderFrame) -> None:
    """Rendu ``frame`` vu sous le nœud ``key`` (ignoré sans clé ou s'il est invalide)."""
    if key is None or not frame.valid():
        return
    current = _FRAMES.get(key)
    if current is None or current.window == frame.window:
        _FRAMES[key] = frame
        _CANDIDATES.pop(key, None)
        return
    candidate = _CANDIDATES.get(key)
    if candidate is not None and candidate.window == frame.window:  # nouvelle taille confirmée
        _FRAMES[key] = frame
        _CANDIDATES.pop(key, None)
    else:
        _CANDIDATES[key] = frame


def latest(key: int | None) -> RenderFrame | None:
    """Dernier rendu vu sous le nœud ``key``, ``None`` s'il n'y en a pas."""
    return None if key is None else _FRAMES.get(key)


def hold(key: int | None) -> None:
    """Une incrustation de plus sonde le nœud ``key``."""
    if key is not None:
        _HOLDERS[key] = _HOLDERS.get(key, 0) + 1


def release(key: int | None) -> None:
    """Une incrustation de moins sonde le nœud ``key`` ; son rendu est oublié avec la dernière."""
    if key is None:
        return
    left = _HOLDERS.get(key, 0) - 1
    if left > 0:
        _HOLDERS[key] = left
    else:
        _HOLDERS.pop(key, None)
        forget(key)


def forget(key: int | None) -> None:
    """Rendu du nœud ``key`` oublié."""
    if key is not None:
        _FRAMES.pop(key, None)
        _CANDIDATES.pop(key, None)
