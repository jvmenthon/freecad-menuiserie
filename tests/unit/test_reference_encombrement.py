# SPDX-License-Identifier: LGPL-2.1-or-later
"""État de référence de l'encombrement du dessin (ADR 0074), sur des objets simulés : lecture des
écarts, référence acceptée, recalée au quart de tour, copie liée, aucune écriture pendant un
recalcul, schéma des trois propriétés. Le document réel est vérifié par
``tests/integration/test_reference_encombrement.py``."""

from __future__ import annotations

import importlib
import types
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, NamedTuple

import pytest

from tests.unit.aides_freecad import simulated_freecad
from tests.unit.aides_piece_en_bois import FakePart

LOW, HIGH = (0.0, 0.0, 0.0), (720.0, 95.0, 45.0)
TOLERANCE = 0.01


class Vec(NamedTuple):
    """Vecteur FreeCAD simulé."""

    x: float
    y: float
    z: float


class Rotation:
    """``Placement`` simulé : rotation seule, lue par ``toMatrix().A`` comme dans FreeCAD."""

    def __init__(self, rows: tuple[tuple[float, ...], ...]) -> None:
        self.rows = rows

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Rotation) and self.rows == other.rows

    def __hash__(self) -> int:
        return hash(self.rows)

    def toMatrix(self) -> Any:  # nom imposé par FreeCAD
        values = [value for row in self.rows for value in (*row, 0.0)] + [0.0, 0.0, 0.0, 1.0]
        return types.SimpleNamespace(A=values)


IDENTITY = Rotation(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
TURN_Z = Rotation(((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
SKEW = Rotation(((0.99, -0.14, 0.0), (0.14, 0.99, 0.0), (0.0, 0.0, 1.0)))


class Proxy:
    """Proxy simulé : ``synchronizing`` compte les écritures silencieuses."""

    def __init__(self) -> None:
        self.quiet = 0

    @contextmanager
    def synchronizing(self) -> Iterator[None]:
        self.quiet += 1
        yield


class Part(FakePart):
    """Pièce en bois simulée : les trois propriétés de référence et ``SourceAxes``."""

    def __init__(self, **props: Any) -> None:
        defaults: dict[str, Any] = {
            "DrawnBounds": [Vec(*LOW), Vec(*HIGH)],
            "SourceBounds": [],
            "SourceBoundsAxes": IDENTITY,
            "SourceAxes": IDENTITY,
        }
        super().__init__(**{**defaults, **props})
        object.__setattr__(self, "Proxy", Proxy())


@pytest.fixture
def modules(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.SimpleNamespace]:
    """Modules de la référence sur un FreeCAD simulé dont ``Vector`` est lisible."""
    with simulated_freecad(monkeypatch):
        store = importlib.import_module("freecad.menuiserie.features.drawn_bounds_store")
        reference = importlib.import_module("freecad.menuiserie.features.drawn_reference")
        schema = importlib.import_module("freecad.menuiserie.features.shaped_part_schema")
        monkeypatch.setattr(store.App, "Vector", Vec)
        monkeypatch.setattr(
            reference, "is_copy", lambda part: "RepeatSource" in part.PropertiesList
        )
        shaped = importlib.import_module("freecad.menuiserie.features.shaped_part")
        yield types.SimpleNamespace(store=store, reference=reference, schema=schema, shaped=shaped)


def referenced(**props: Any) -> Part:
    """Pièce dont la référence est l'encombrement ``LOW`` - ``HIGH``."""
    return Part(SourceBounds=[Vec(*LOW), Vec(*HIGH)], **props)


def stretched_left(part: Part, by: float = 50.0) -> None:
    """Le dessin de ``part`` s'allonge de ``by`` mm vers le bas de X (esquisse vers la gauche)."""
    part.props["DrawnBounds"] = [Vec(-by, 0.0, 0.0), Vec(*HIGH)]


# --- Lecture des écarts ---------------------------------------------------------------------


def test_reference_absente_est_a_initialiser(modules: Any) -> None:
    assert modules.reference.reference_state(Part()) is None
    assert not modules.reference.is_modified(Part())


def test_dessin_inchange_sans_ecart(modules: Any) -> None:
    state = modules.reference.reference_state(referenced())
    assert state is not None
    assert not state.modified(TOLERANCE)


def test_esquisse_allongee_vers_la_gauche(modules: Any) -> None:
    part = referenced()
    stretched_left(part)
    state = modules.reference.reference_state(part)
    assert (state.axes[0].low, state.axes[0].high) == (-50.0, 0.0)
    assert modules.reference.is_modified(part)


def test_encombrement_invalide_est_a_initialiser(modules: Any) -> None:
    part = referenced(DrawnBounds=[Vec(0.0, 0.0, 0.0)])
    assert modules.reference.reference_state(part) is None


def test_propriete_absente_est_a_initialiser(modules: Any) -> None:
    part = Part()
    del part.props["SourceBoundsAxes"]
    assert modules.reference.reference_state(part) is None


def test_reference_tournee_par_les_axes_sans_ecart(modules: Any) -> None:
    """``SourceAxes`` tourné d'un quart de tour : l'état lu est tourné, sans écart."""
    part = referenced(SourceAxes=TURN_Z)
    part.props["DrawnBounds"] = [Vec(0.0, -720.0, 0.0), Vec(95.0, 0.0, 45.0)]
    state = modules.reference.reference_state(part)
    assert state is not None
    assert not state.modified(TOLERANCE)
    assert part.writes == []  # lecture seule


def test_rotation_quelconque_est_a_initialiser(modules: Any) -> None:
    assert modules.reference.reference_state(referenced(SourceAxes=SKEW)) is None


# --- Acceptation de la référence ------------------------------------------------------------


def test_accepter_copie_encombrement_et_axes(modules: Any) -> None:
    part = Part(SourceAxes=TURN_Z)
    stretched_left(part)
    assert modules.reference.accept_reference(part) is True
    assert part.SourceBounds == part.DrawnBounds
    assert part.SourceBoundsAxes == TURN_Z
    assert part.Proxy.quiet == 1
    assert not modules.reference.is_modified(part)


def test_accepter_deux_fois_n_ecrit_qu_une_fois(modules: Any) -> None:
    part = Part()
    modules.reference.accept_reference(part)
    part.writes.clear()
    assert modules.reference.accept_reference(part) is False
    assert part.writes == []


def test_accepter_sans_encombrement_valide_ne_fait_rien(modules: Any) -> None:
    part = Part(DrawnBounds=[])
    assert modules.reference.accept_reference(part) is False
    assert part.writes == []


def test_aucune_ecriture_pendant_un_recalcul(modules: Any) -> None:
    part = Part()
    part.State.append("Recompute")
    assert modules.reference.accept_reference(part) is False
    assert modules.reference.realign_reference(part) is False
    assert part.writes == []


# --- Recalage quand SourceAxes change -------------------------------------------------------


def test_recalage_au_quart_de_tour(modules: Any) -> None:
    part = referenced(SourceAxes=TURN_Z)
    assert modules.reference.realign_reference(part) is True
    assert part.SourceBoundsAxes == TURN_Z
    assert [(v.x, v.y, v.z) for v in part.SourceBounds] == [(0.0, -720.0, 0.0), (95.0, 0.0, 45.0)]


def test_recalage_sans_changement_d_axes_n_ecrit_rien(modules: Any) -> None:
    part = referenced()
    assert modules.reference.realign_reference(part) is False
    assert part.writes == []


def test_recalage_hors_quart_de_tour_reinitialise(modules: Any) -> None:
    part = referenced(SourceAxes=SKEW)
    stretched_left(part)
    assert modules.reference.realign_reference(part) is True
    assert part.SourceBounds == part.DrawnBounds
    assert part.SourceBoundsAxes == SKEW


def test_recalage_hors_quart_de_tour_sans_encombrement_efface_la_reference(modules: Any) -> None:
    part = referenced(SourceAxes=SKEW, DrawnBounds=[])
    assert modules.reference.realign_reference(part) is True
    assert part.SourceBounds == []
    assert modules.reference.reference_state(part) is None


def test_recalage_d_une_reference_absente_ne_fait_rien(modules: Any) -> None:
    part = Part(SourceAxes=TURN_Z)
    assert modules.reference.realign_reference(part) is False
    assert part.writes == []


# --- Copies liées ---------------------------------------------------------------------------


def test_copie_liee_suit_l_etat_de_sa_source(modules: Any) -> None:
    source = referenced()
    stretched_left(source)
    copy = Part(RepeatSource=source)
    assert modules.reference.reference_owner(copy) is source
    assert modules.reference.is_modified(copy)
    assert modules.reference.reference_state(copy) == modules.reference.reference_state(source)


def test_copie_liee_n_a_pas_de_recalage_propre(modules: Any) -> None:
    copy = referenced(RepeatSource=Part(), SourceAxes=TURN_Z)
    assert modules.reference.realign_reference(copy) is False
    assert copy.writes == []


def test_copie_nouvelle_prend_l_etat_courant_de_la_source(modules: Any) -> None:
    source = Part()
    stretched_left(source)
    copy = Part(DrawnBounds=[], SourceAxes=TURN_Z)
    assert modules.reference.copy_reference(copy, source) is True
    assert [(v.x, v.y, v.z) for v in copy.SourceBounds] == [(-50.0, 0.0, 0.0), HIGH]
    assert copy.SourceBoundsAxes == TURN_Z


# --- Magasin et schéma ----------------------------------------------------------------------


def test_ecriture_seulement_si_la_valeur_change(modules: Any) -> None:
    part = Part()
    bounds = modules.store.read_bounds(part, "DrawnBounds")
    assert modules.store.write_bounds(part, "DrawnBounds", bounds) is False
    assert modules.store.write_bounds(part, "SourceBounds", bounds) is True
    assert modules.store.write_bounds(part, "SourceBounds", bounds) is False
    assert modules.store.write_bounds(part, "SourceBounds", None) is True
    assert modules.store.write_bounds(part, "Absente", bounds) is False


def test_le_schema_declare_les_trois_proprietes_masquees_en_lecture_seule(modules: Any) -> None:
    specs = {spec.name: spec for spec in modules.schema.PROPERTIES}
    expected = {
        "DrawnBounds": "App::PropertyVectorList",
        "SourceBounds": "App::PropertyVectorList",
        "SourceBoundsAxes": "App::PropertyPlacement",
    }
    for name, type_id in expected.items():
        assert specs[name].type_id == type_id
        assert specs[name].mode == 3  # masquée et en lecture seule
        assert specs[name].group == "Forme"
        assert specs[name].tooltip
    assert tuple(expected) == modules.schema.REFERENCE_NAMES
    assert modules.schema.MODEL_VERSION == 1  # un passage à 2 est interdit (spécification § 4.1)


def test_les_trois_proprietes_sont_ajoutees_aux_documents_anciens(modules: Any) -> None:
    part = Part()
    for name in modules.schema.REFERENCE_NAMES:
        del part.props[name]
    statuses: dict[str, list[str]] = {}

    def add_property(_type_id: str, name: str, _group: str, _tooltip: str) -> None:
        part.props[name] = None  # nom imposé par FreeCAD : propriété vide

    object.__setattr__(part, "addProperty", add_property)
    object.__setattr__(part, "getPropertyStatus", lambda name: statuses.get(name, []))
    object.__setattr__(
        part, "setPropertyStatus", lambda name, value: statuses.setdefault(name, []).append(value)
    )
    modules.schema.add_reference_properties(part)
    assert set(modules.schema.REFERENCE_NAMES) <= set(part.props)
    assert statuses == {name: ["Output"] for name in modules.schema.REFERENCE_NAMES}
    modules.schema.add_reference_properties(part)  # idempotent
    assert all(len(values) == 1 for values in statuses.values())


# --- execute() -----------------------------------------------------------------------------


def test_execute_ecrit_drawn_bounds_seulement_si_elle_change(
    modules: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    form = types.SimpleNamespace(
        shape="SHAPE", extents=HIGH, bounds=((-50.0, 0.0, 0.0), HIGH), frame=None
    )
    monkeypatch.setattr(modules.shaped, "shaped_form", lambda _obj: form)
    sizes = {
        name: types.SimpleNamespace(Value=value)
        for name, value in zip(("Length", "Width", "Thickness"), HIGH, strict=True)
    }
    part = Part(
        Placement="P", Length=sizes["Length"], Width=sizes["Width"], Thickness=sizes["Thickness"]
    )
    proxy = modules.shaped.ShapedPart.__new__(modules.shaped.ShapedPart)
    proxy.execute(part)
    assert part.DrawnBounds == [Vec(-50.0, 0.0, 0.0), Vec(*HIGH)]
    assert part.writes.count("DrawnBounds") == 1
    proxy.execute(part)  # même dessin : rien de réécrit
    assert part.writes.count("DrawnBounds") == 1
    assert part.SourceBounds == []  # la référence n'est jamais écrite par execute()
