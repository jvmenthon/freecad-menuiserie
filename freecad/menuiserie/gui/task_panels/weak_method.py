# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rappel qui ne garde pas son objet en vie, pour les panneaux dont les lignes rappellent le
panneau. :func:`base.weak_callback` (rappel sans argument) s'appuie sur :func:`weak_slot`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from weakref import WeakMethod

__all__ = ["weak_method", "weak_slot"]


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


def weak_slot(callback: Callable[[], None]) -> Callable[..., None]:
    """:func:`weak_method` d'un rappel sans argument, branché sur un signal Qt : la valeur que le
    signal porte (``valueChanged(double)``) est ignorée. PySide ajuste le nombre d'arguments d'une
    méthode liée, pas celui d'une fonction à arguments variables comme l'enveloppe faible."""
    target = weak_method(callback)

    def call(*_signal_args: Any) -> None:
        target()

    return call
