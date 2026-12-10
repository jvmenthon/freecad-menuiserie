# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dossiers temporaires des vérifications d'interface, supprimés à la fin du lancement.

Les lanceurs (``verifier_atelier.py``, ``tests/qtest/lanceur.py``) quittent par ``os._exit`` :
ni ``atexit`` ni ``tempfile.TemporaryDirectory`` ne passeraient. Ils appellent :func:`nettoyer`
avant de quitter ; sans cela, chaque lancement local laisserait ses dossiers dans ``/tmp``.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

_CREES: list[Path] = []


def dossier_temporaire(prefixe: str = "menuiserie_") -> Path:
    """Nouveau dossier temporaire, supprimé par :func:`nettoyer`."""
    dossier = Path(tempfile.mkdtemp(prefix=prefixe))
    _CREES.append(dossier)
    return dossier


def nettoyer() -> None:
    """Supprime les dossiers créés par :func:`dossier_temporaire` (sans échouer s'il en manque)."""
    while _CREES:
        shutil.rmtree(_CREES.pop(), ignore_errors=True)
