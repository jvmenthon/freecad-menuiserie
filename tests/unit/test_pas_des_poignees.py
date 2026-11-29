# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pas des poignées de taille (jv, 2026-11-29) : ``core.magnet.stepped``."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core.geometry import Box, Vec3
from freecad.menuiserie.core.magnet import Handle, MagnetHit, MagnetKind, ResizeResult, stepped

BOX = Box.from_ranges([(0, 400.3), (0, 100), (0, 22)])


def _end(size: float) -> ResizeResult:
    return ResizeResult(size, Vec3(0, 0, 0))


@pytest.mark.parametrize(
    ("size", "step", "expected"),
    [(400.3, 1.0, 400.0), (401.6, 1.0, 402.0), (403.2, 5.0, 405.0), (400.34, 0.1, 400.3)],
)
def test_cote_au_pas_le_plus_proche(size: float, step: float, expected: float) -> None:
    result = stepped(BOX, Handle(0, True), _end(size), step)
    assert result.size == pytest.approx(expected)
    assert result.origin_shift == Vec3(0, 0, 0)  # poignée de fin : l'origine reste


def test_poignee_de_debut_garde_l_autre_face() -> None:
    """Poignée de début : la face de fin (400,3) reste, l'origine recule de ce que la cote gagne."""
    raw = ResizeResult(402.6, Vec3(-2.3, 0, 0))
    result = stepped(BOX, Handle(0, False), raw, 1.0)
    assert result.size == 403.0
    assert BOX.lo(0) + result.origin_shift.x + result.size == pytest.approx(BOX.hi(0))


def test_face_aimantee_inchangee() -> None:
    hit = MagnetHit(0, 0, True, MagnetKind.CONTACT, 400.37)
    raw = ResizeResult(400.37, Vec3(0, 0, 0), hit)
    assert stepped(BOX, Handle(0, True), raw, 1.0) is raw


@pytest.mark.parametrize("step", [0.0, -1.0, math.nan, math.inf])
def test_pas_invalide_sans_effet(step: float) -> None:
    raw = _end(400.37)
    assert stepped(BOX, Handle(0, True), raw, step) is raw


def test_jamais_sous_le_minimum() -> None:
    assert stepped(BOX, Handle(2, True), _end(1.2), 5.0, minimum=1.0).size == 5.0
    assert stepped(BOX, Handle(2, True), _end(1.4), 1.0, minimum=1.0).size == 1.0
    assert stepped(BOX, Handle(2, True), _end(0.04), 0.1, minimum=0.1).size == 0.1


def test_pas_decimal_sans_bruit() -> None:
    assert stepped(BOX, Handle(1, True), _end(0.31), 0.1, minimum=0.1).size == 0.3
