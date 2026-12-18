# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte sur la forme réelle de la pièce traversante (lot U-i, spécification § 5 bis point 3) :
décision de chaque pièce (découpée, qui ne touche pas, sans forme, non agrandie), jonctions de
l'agrandissement, couche de profondeur, repli sur la boîte avec avertissement. FreeCAD et ses
formes sont simulés (le volume réel est vérifié dans tests/integration)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import Face, Footprint, PartSize, footprint_limits
from tests.unit.test_usinage_empreinte_objet import execute, make, solids_of
from tests.unit.test_usinage_objet import workbench  # noqa: F401
from tests.unit.test_usinage_references_objet import install_refs

PLATE = PartSize(600.0, 400.0, 18.0)


class OccError(Exception):
    """``Part.OCCError`` simulée."""


class FakePlacement:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def inverse(self) -> FakePlacement:
        return self

    def multiply(self, _other: Any) -> FakePlacement:
        self.log.append("placed")
        return self

    def toMatrix(self) -> str:
        return "matrix"


class FakeShape:
    """Forme simulée : ``volume``, ``touches`` (la booléenne ``common`` n'est pas vide) et jonctions
    d'agrandissement qui échouent (``failing``)."""

    def __init__(
        self,
        name: str,
        volume: float = 1000.0,
        touches: bool = True,
        failing: tuple[int, ...] = (),
    ) -> None:
        self.name, self.Volume, self.touches, self.failing = name, volume, touches, failing
        self.Solids = [object()]
        self.Placement: Any = "placed"
        self.joins: list[int] = []
        self.moved: Any = None

    def isNull(self) -> bool:
        return False

    def isValid(self) -> bool:
        return True

    def copy(self) -> FakeShape:
        clone = FakeShape(self.name, self.Volume, self.touches, self.failing)
        clone.joins = self.joins
        return clone

    def transformShape(self, matrix: Any) -> None:
        self.moved = matrix

    def common(self, other: FakeShape) -> FakeShape:
        volume = min(self.Volume, other.Volume) if self.touches and other.touches else 0.0
        return FakeShape(f"{self.name}&{other.name}", volume)

    def makeOffsetShape(
        self, margin: float, _tol: float, _inter: bool, _self: bool, _mode: int, join: int
    ) -> FakeShape:
        self.joins.append(join)
        if join in self.failing:
            raise OccError(join)
        return FakeShape(f"{self.name}+{margin:g}", self.Volume * 2, self.touches)


class FakeBlank:
    def __init__(self, shape: Any, log: list[str]) -> None:
        self.Shape = shape
        self.log = log

    def getGlobalPlacement(self) -> FakePlacement:
        return FakePlacement(self.log)


@pytest.fixture
def forme(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    module = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    solids = importlib.import_module("freecad.menuiserie.features.solids")
    monkeypatch.setattr(module.Part, "OCCError", OccError)
    monkeypatch.setattr(solids.Part, "OCCError", OccError)
    monkeypatch.setattr(module, "solid_shape", lambda box: FakeShape(f"layer{box.size(2):g}", 18.0))
    yield SimpleNamespace(module=module, solids=solids, log=[])


def run(forme: SimpleNamespace, through: FakeShape, host: FakeShape, **kwargs: Any) -> Any:
    footprint = Footprint(**kwargs)
    limits = footprint_limits(PLATE, footprint)
    return forme.module.shape_footprint(
        FakeBlank(through, forme.log), FakeBlank(host, forme.log), limits, footprint.gap
    )


def test_la_forme_reelle_est_posee_dans_le_repere_de_la_piece_puis_agrandie(
    forme: SimpleNamespace,
) -> None:
    through = FakeShape("tige")
    result = run(forme, through, FakeShape("plateau"), gap=0.5)
    assert result.outcome is forme.module.Outcome.CUT
    assert result.solid.shape.name == "tige+0.5"
    assert forme.log == ["placed"]  # Placement global de la traversante dans celui de la pièce
    assert through.moved is None  # jamais d'écriture dans la forme de la pièce traversante


def test_sans_jeu_la_forme_n_est_pas_agrandie(forme: SimpleNamespace) -> None:
    result = run(forme, FakeShape("tige"), FakeShape("plateau"), gap=0.0)
    assert result.solid.shape.name == "tige"


def test_une_piece_qui_ne_touche_pas_est_a_l_ecart(forme: SimpleNamespace) -> None:
    result = run(forme, FakeShape("tige", touches=False), FakeShape("plateau"))
    assert result.outcome is forme.module.Outcome.APART and result.solid is None


def test_un_simple_contact_ne_decoupe_rien(forme: SimpleNamespace) -> None:
    result = run(forme, FakeShape("tige", volume=0.05), FakeShape("plateau"))
    assert result.outcome is forme.module.Outcome.APART


def test_la_jonction_est_en_angles_vifs_puis_en_arc_puis_repli(forme: SimpleNamespace) -> None:
    through = FakeShape("tige", failing=(2,))
    shape = through.copy()
    result = forme.solids.offset_solid(shape, 1.0)
    assert shape.joins == [2, 0] and result is not None
    assert forme.solids.offset_solid(FakeShape("x", failing=(0, 2)), 1.0) is None


def test_agrandissement_impossible_est_signale_comme_approche(forme: SimpleNamespace) -> None:
    result = run(forme, FakeShape("tige", failing=(0, 2)), FakeShape("plateau"))
    assert result.outcome is forme.module.Outcome.APPROXIMATED


def test_piece_sans_forme_laisse_le_repli_sans_avertissement(forme: SimpleNamespace) -> None:
    result = run(forme, SimpleNamespace(Solids=[], isNull=lambda: True), FakeShape("plateau"))  # type: ignore[arg-type]
    assert result.outcome is forme.module.Outcome.NO_SHAPE


def test_empreinte_borgne_limite_l_outil_a_la_couche(forme: SimpleNamespace) -> None:
    result = run(forme, FakeShape("tige"), FakeShape("plateau"), face=Face.Z_POS, depth=5.0)
    assert "&layer" in result.solid.shape.name  # intersection avec la couche de l'outil
    through = run(forme, FakeShape("tige"), FakeShape("plateau"))
    assert "&" not in through.solid.shape.name  # débouchant : aucune intersection


# --- chaîne complète sur l'objet Usinage ------------------------------------------------------


@pytest.fixture
def refs(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    yield from install_refs(workbench, monkeypatch)


def decide(
    refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, outcome: Any, solid: Any = None
) -> None:
    module = importlib.import_module("freecad.menuiserie.features.part_machining_footprint")
    shape = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    monkeypatch.setattr(
        module, "shape_footprint", lambda *_args: shape.ShapeFootprint(outcome, solid)
    )


def test_la_forme_reelle_remplace_la_boite(
    refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    _host, _posts, obj = make(refs)
    native = importlib.import_module("freecad.menuiserie.features.solids").NativeSolid(object())
    outcome = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    decide(refs, monkeypatch, outcome.Outcome.CUT, native)
    assert solids_of(refs, obj) == (native,)
    execute(refs, obj)
    assert refs.workbench.report == []


def test_une_forme_a_l_ecart_ne_decoupe_rien_et_avertit(
    refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    _host, _posts, obj = make(refs)
    outcome = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    decide(refs, monkeypatch, outcome.Outcome.APART)
    assert solids_of(refs, obj) == ()
    execute(refs, obj)
    assert "ne se touchent plus" in refs.workbench.report[0]


def test_forme_non_agrandie_replie_sur_la_boite_et_avertit(
    refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    _host, _posts, obj = make(refs)
    outcome = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    decide(refs, monkeypatch, outcome.Outcome.APPROXIMATED)
    (solid,) = solids_of(refs, obj)
    assert solid.volume() == pytest.approx(46.0 * 46.0 * 18.02)  # boîte agrandie
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "n'a pas pu être agrandie" in message and "Montant 1" in message


def test_piece_sans_forme_replie_sur_la_boite_sans_avertir(
    refs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    _host, _posts, obj = make(refs)
    outcome = importlib.import_module("freecad.menuiserie.features.part_machining_footprint_shape")
    decide(refs, monkeypatch, outcome.Outcome.NO_SHAPE)
    assert len(solids_of(refs, obj)) == 1
    execute(refs, obj)
    assert refs.workbench.report == []
