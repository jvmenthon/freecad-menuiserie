# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rappel qui ne garde pas son objet en vie, pour les panneaux dont les lignes rappellent le
panneau. :func:`base.weak_callback` (rappel sans argument) s'appuie sur :func:`weak_method`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from weakref import WeakMethod

__all__ = ["weak_method"]


def weak_method(callback: Callable[..., Any]) -> Callable[..., Any]:
    """``callback`` sans le garder en vie quand c'est une méthode (arguments et résultat transmis) :
    le panneau, son formulaire et ses lignes ne forment pas de cycle, que le ramasse-miettes ne
    romprait qu'en pleine destruction de widgets. :func:`base.weak_callback` en est le cas sans
    argument."""
    if not hasattr(callback, "__self__"):
        return callback
    target = WeakMethod(callback)

    def call(*args: Any) -> Any:
        method = target()
        return None if method is None else method(*args)

    return call
