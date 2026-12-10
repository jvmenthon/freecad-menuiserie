# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cohérence de la version minimale de FreeCAD (ADR 0084) : package.xml, CI, code."""

from __future__ import annotations

import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]


def test_package_xml_freecadmin_26_3() -> None:
    texte = (RACINE / "package.xml").read_text(encoding="utf-8")
    assert re.findall(r"<freecadmin>([^<]+)</freecadmin>", texte) == ["26.3.0"]


def test_ci_integration_sur_26_3_seule() -> None:
    texte = (RACINE / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert re.findall(r"^\s*freecad:\s*(\[.*\])\s*$", texte, re.M) == ['["26.3"]']


def test_captures_create_args_sans_commentaire() -> None:
    """Dans le scalaire replié ``>-``, un ``#`` n'est pas un commentaire : micromamba le lirait
    comme une dépendance (« Error parsing MatchSpec »)."""
    texte = (RACINE / ".github/workflows/captures.yml").read_text(encoding="utf-8")
    bloc = re.search(r"create-args:\s*>-\n((?:\s+.*\n)+?)\s*condarc:", texte)
    assert bloc is not None
    assert "#" not in bloc.group(1)
    assert "freecad=26.3.*" in bloc.group(1)
