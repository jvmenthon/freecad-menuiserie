# SPDX-License-Identifier: LGPL-2.1-or-later
"""``kind_problem`` sans essai simulé : stratégies de ``core``, réglages réels et pièces doublées.

Le verdict est comparé à celui de la création (``plan_for`` sur les propriétés écrites, dans un
sens puis dans l'autre, comme ``feasible_joint``)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Vec3
from freecad.menuiserie.core.joints import JointKind
from tests.unit.aides_reglages import settings_module

Spec = tuple[tuple[float, float, float], tuple[float, float, float]]  # (cotes, position)

LAYOUTS: dict[str, tuple[Spec, Spec]] = {
    "chant_sur_face": (((600, 100, 22), (0, 0, 0)), ((600, 22, 60), (0, 40, 22))),
    "bout_contre_chant": (((80, 600, 22), (0, 0, 0)), ((300, 80, 22), (80, 100, 0))),
    "croisement": (((600, 80, 22), (0, 0, 0)), ((80, 600, 22), (260, -260, 0))),
    "coin": (((600, 80, 22), (0, 0, 0)), ((80, 600, 22), (0, 0, 0))),
    "ecartees": (((600, 100, 22), (0, 0, 0)), ((600, 100, 22), (0, 0, 200))),
    "arete": (((600, 100, 22), (0, 0, 0)), ((600, 100, 22), (0, 100, 22))),
}


class Placement:
    """Translation seule, lue par ``rigid_transform``."""

    def __init__(self, x: float, y: float, z: float) -> None:
        self.values = [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1]

    def toMatrix(self) -> Any:
        return SimpleNamespace(A=self.values)


class Env:
    """Modules de ``features`` importés avec le FreeCAD simulé."""

    def __init__(self, config: Any) -> None:
        def load(name: str) -> Any:
            return importlib.import_module(f"freecad.menuiserie.features.{name}")

        self.config = config
        self.values = config.settings()
        self.availability: Any = load("joints.availability")
        self.base: Any = load("joints.base")
        self.cache: Any = load("joints.plan_cache")
        self.factories: Any = load("joints.factories")
        self.wood: Any = load("wood_part")
        self.near_gap: Any = load("near_gap")
        self.document = object()

    def part(self, name: str, spec: Spec) -> Any:
        size, position = spec
        return SimpleNamespace(
            Name=name,
            Label=name,
            Proxy=object.__new__(self.wood.WoodPart),
            Length=SimpleNamespace(Value=float(size[0])),
            Width=SimpleNamespace(Value=float(size[1])),
            Thickness=SimpleNamespace(Value=float(size[2])),
            Placement=Placement(*position),
            Document=self.document,
            getParentGeoFeatureGroup=lambda: None,
        )

    def pair(self, layout: str) -> tuple[Any, Any]:
        first, second = LAYOUTS[layout]
        return self.part("A", first), self.part("B", second)

    def created_problem(self, kind: JointKind, host: Any, guest: Any) -> str | None:
        """Verdict de la création : propriétés écrites puis relues, rôles puis rôles inversés."""
        joint_class = self.factories.PAIR_JOINT_CLASSES[kind]
        params = self.factories.creation_params(joint_class, {})
        errors = []
        for first, second in ((host, guest), (guest, host)):
            joint = SimpleNamespace(
                Proxy=object.__new__(joint_class), HostPart=first, GuestPart=second
            )
            self.base.write_params(joint, params)
            try:
                self.base.plan_for(joint)
            except ValueError as error:
                errors.append(str(error))
            else:
                return None
        return errors[0]


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Env]:
    with settings_module(monkeypatch, tmp_path) as config:
        yield Env(config)


def _kinds(env: Env) -> list[JointKind]:
    return list(env.factories.PAIR_JOINT_CLASSES)


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_meme_verdict_que_la_creation(env: Env, layout: str) -> None:
    host, guest = env.pair(layout)
    for kind in _kinds(env):
        for first, second in ((host, guest), (guest, host)):
            expected = env.created_problem(kind, first, second)
            env.cache.reset_plan_cache()
            assert env.availability.kind_problem(kind, first, second) == expected, kind


def test_chant_sur_face_colle_sans_onglet(env: Env) -> None:
    host, guest = env.pair("chant_sur_face")
    assert env.availability.kind_problem(JointKind.GLUE, host, guest) is None
    assert env.availability.kind_problem(JointKind.MITER, host, guest)


def test_pieces_ecartees_tout_est_grise(env: Env) -> None:
    host, guest = env.pair("ecartees")
    assert all(env.availability.kind_problem(kind, host, guest) for kind in _kinds(env))


def test_surface_minimale_de_l_atelier_appliquee_au_collage(env: Env) -> None:
    """600 x 22 mm de contact (13 200 mm²) : grisé si l'atelier en exige davantage."""
    env.values.set(env.config.CHECK_MIN_CONTACT_AREA, 10000.0)
    host = env.part("A", ((200, 100, 22), (0, 0, 0)))
    guest = env.part("B", ((200, 22, 60), (0, 40, 22)))
    assert env.availability.kind_problem(JointKind.GLUE, host, guest)


def test_piece_a_cote_nulle_grisee_sans_exception(env: Env) -> None:
    host = env.part("A", ((600, 100, 0), (0, 0, 0)))
    guest = env.part("B", ((600, 100, 22), (0, 0, 0)))
    for kind in _kinds(env):
        assert env.availability.kind_problem(kind, host, guest), kind


def test_objet_qui_n_est_pas_une_piece_raison_du_refus(env: Env) -> None:
    host, _ = env.pair("chant_sur_face")
    other = SimpleNamespace(Name="Cube", Label="Cube", Document=env.document)
    message = env.availability.kind_problem(JointKind.GLUE, host, other)
    assert "Cube" in str(message)


def test_cache_de_plans_intact(env: Env) -> None:
    env.cache.reset_plan_cache()
    host, guest = env.pair("chant_sur_face")
    for kind in _kinds(env):
        env.availability.kind_problem(kind, host, guest)
    assert env.cache.plan_cache_size() == 0


NEAR: tuple[Spec, Spec] = (((600, 100, 22), (0, 0, 0)), ((600, 100, 22), (0, 0, 30)))


@pytest.mark.parametrize(
    ("shift", "growth", "axis"),
    [((0, 0, -8), (0, 0, 0), None), ((0, 0, -8), (0, 0, 8), 2)],
    ids=["deplacer", "agrandir"],
)
def test_possible_apres_rapprochement(
    env: Env, monkeypatch: pytest.MonkeyPatch, shift: Any, growth: Any, axis: int | None
) -> None:
    host, guest = env.part("A", NEAR[0]), env.part("B", NEAR[1])
    reshape = env.near_gap.Reshape(guest, Vec3(*shift), Vec3(*growth), axis=axis)
    monkeypatch.setattr(env.availability, "closing_reshape", lambda *_args: reshape)
    assert env.availability.kind_problem(JointKind.GLUE, host, guest)
    for first, second in ((host, guest), (guest, host)):
        assert env.availability.fits_once_closed(JointKind.GLUE, first, second, ("move",))
        assert not env.availability.fits_once_closed(JointKind.MITER, first, second, ("move",))
    assert not env.availability.fits_once_closed(JointKind.GLUE, host, guest, ())
    assert env.cache.plan_cache_size() == 0
    assert guest.Placement.values[11] == 30


def test_rapprochement_d_un_objet_qui_n_est_pas_une_piece(env: Env) -> None:
    host = env.part("A", NEAR[0])
    other = SimpleNamespace(Name="Link", Label="Link", Document=env.document)
    assert env.availability.closing_ways(host, other) == ()
    assert not env.availability.fits_once_closed(JointKind.GLUE, host, other, ("move",))


def test_avertissement_d_un_echec_inattendu_cite_le_type(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    warnings: list[str] = []

    def failing(*_args: object) -> None:
        raise RuntimeError("panne")

    monkeypatch.setattr(env.availability, "report_warning", warnings.append)
    monkeypatch.setattr(env.availability, "creation_params", failing)
    host, guest = env.pair("chant_sur_face")
    assert env.availability.kind_problem(JointKind.GLUE, host, guest)
    assert "Glue" in warnings[0]
