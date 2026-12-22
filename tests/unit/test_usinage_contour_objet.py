# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contour de la pièce sur l'objet « Usinage » (lot U-g, ADR 0083) : propriétés relues en contour,
solide demandé à FreeCAD seulement si le contour enlève de la matière, contour impossible signalé
sans bloquer la pièce (avertissement), propriété des références ajoutée à la fin du schéma. FreeCAD
est simulé ; le volume réel est vérifié dans tests/integration."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    Anchor,
    Anchored,
    ContourCut,
    ContourPoint,
    values_from_description,
)
from tests.unit.test_usinage_objet import (  # noqa: F401
    FakeObject,
    board,
    machining,
    vector,
    workbench,
)


def at(u: float, v: float) -> ContourPoint:
    return ContourPoint(Anchored(Anchor.START, u), Anchored(Anchor.START, v))


CHAMFER = ContourCut((at(0, 0), at(600, 0), at(600, 300), at(500, 400), at(0, 400)))


def contour_object(workbench: SimpleNamespace, cut: ContourCut = CHAMFER) -> Any:  # noqa: F811
    values = values_from_description(cut)
    values["ShapePoints"] = [vector(*point) for point in values["ShapePoints"]]
    return machining(workbench, board(), **values)


def test_description_du_contour_relue_dans_les_proprietes(workbench: SimpleNamespace) -> None:  # noqa: F811
    obj = contour_object(workbench)
    assert workbench.part_machining.is_contour(obj)
    assert not workbench.part_machining.is_drilling(obj)
    assert workbench.part_machining.description_of_machining(obj) == CHAMFER


def test_solide_demande_a_freecad_pour_la_matiere_enlevee(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[Any] = []
    removed = object()

    def contour_solid(size: Any, cut: ContourCut) -> Any:
        asked.append((size, cut))
        return removed

    monkeypatch.setattr(workbench.part_machining, "contour_solid", contour_solid)
    solids = workbench.part_machining.machining_solids(contour_object(workbench))
    assert solids == (removed,)
    assert asked[0][0].length == 600.0 and asked[0][1] == CHAMFER


def test_contour_egal_a_la_face_sans_solide(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workbench.part_machining, "contour_solid", lambda *_args: None)
    obj = contour_object(workbench, ContourCut())
    assert workbench.part_machining.machining_solids(obj) == ()


def test_contour_hors_de_la_brute_signale_sans_erreur(workbench: SimpleNamespace) -> None:  # noqa: F811
    outside = ContourCut((at(0, 0), at(900, 0), at(600, 400)))  # 900 > 600 : hors de la brute
    obj = contour_object(workbench, outside)
    workbench.part_machining.PartMachining.execute(object(), obj)
    assert len(workbench.report) == 1
    assert "hors de la pièce" in workbench.report[0]
    with pytest.raises(ValueError, match="hors de la pièce"):
        workbench.part_machining.machining_solids(obj)


def test_contour_qui_se_recoupe_signale_sans_erreur(workbench: SimpleNamespace) -> None:  # noqa: F811
    bowtie = ContourCut((at(0, 0), at(600, 400), at(600, 0), at(0, 400)))
    obj = contour_object(workbench, bowtie)
    workbench.part_machining.PartMachining.execute(object(), obj)
    assert len(workbench.report) == 1
