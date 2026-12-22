# SPDX-License-Identifier: LGPL-2.1-or-later
"""Curseur d'attente pendant un calcul qui occupe l'interface."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from PySide import QtCore, QtGui

__all__ = ["wait_cursor"]


@contextmanager
def wait_cursor() -> Iterator[None]:
    """Curseur d'attente pendant le bloc, rendu quoi qu'il arrive."""
    QtGui.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        yield
    finally:
        QtGui.QApplication.restoreOverrideCursor()
