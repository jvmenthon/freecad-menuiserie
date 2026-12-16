# SPDX-License-Identifier: LGPL-2.1-or-later
"""Lecture du document par étapes et plafond de pièces de la vérification (ADR 0085, S1) : la
lecture est consommée par ``step`` comme les mesures (progression, annulation), jamais d'un
bloc avant le premier paquet ; le document entier est refusé au-delà de ``MAX_CHECKED_PARTS``."""

from __future__ import annotations

import types
from collections.abc import Generator, Iterator
from typing import Any

import pytest

from freecad.menuiserie.core.interference import (
    MAX_CHECKED_PARTS,
    CheckedPart,
    CheckInputs,
    InputReader,
    InterferenceCheck,
    Nature,
)
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.aides_verification import FakeOracle, plank, report_of


class Reading:
    """Lecteur d'entrées qui note ses étapes et sa fermeture."""

    def __init__(self, parts: list[CheckedPart]) -> None:
        self.parts = parts
        self.steps = 0
        self.closed = False

    def reader(self) -> InputReader:
        try:
            for _ in self.parts:
                self.steps += 1
                yield
            return CheckInputs(tuple(self.parts))
        finally:
            self.closed = True


def pieces() -> list[CheckedPart]:
    return [plank("a", 0), plank("b", 50, 10, 5), plank("c", 500)]


def test_la_lecture_est_consommee_par_les_paquets_et_non_avant() -> None:
    reading = Reading(pieces())
    oracle = FakeOracle()
    check = InterferenceCheck(reading.reader(), oracle)
    assert reading.steps == 0  # rien n'est lu à la création
    assert check.parts == {}
    assert check.progress.fraction == 0.0
    check.step(0.0)  # budget nul : une étape
    assert reading.steps == 1 and not check.finished
    assert check.parts == {}  # pièces connues à la fin de la lecture
    assert check.progress.fraction == 0.0  # total inconnu pendant la lecture


def test_les_mesures_ne_commencent_qu_apres_la_lecture() -> None:
    reading = Reading(pieces())
    oracle = FakeOracle()
    check = InterferenceCheck(reading.reader(), oracle)
    while reading.steps < len(reading.parts):
        check.step(0.0)
        assert sum(oracle.calls.values()) == 0
    check.run()
    assert set(check.parts) == {"a", "b", "c"}


def test_meme_rapport_avec_une_lecture_par_etapes() -> None:
    direct = report_of(pieces())
    stepped = InterferenceCheck(Reading(pieces()).reader(), FakeOracle()).run()
    assert stepped == direct
    assert stepped.lines_of(Nature.COLLISION)


def test_annuler_pendant_la_lecture_ferme_le_lecteur() -> None:
    reading = Reading(pieces())
    check = InterferenceCheck(reading.reader(), FakeOracle())
    check.step(0.0)
    assert not reading.closed
    check.cancel()
    assert reading.closed
    assert not check.step(1.0)  # plus aucune étape
    assert reading.steps == 1
    assert not check.finished
    with pytest.raises(RuntimeError):
        check.report()


def test_annuler_avant_toute_etape_ou_apres_la_fin_est_sans_danger() -> None:
    reading = Reading(pieces())
    check = InterferenceCheck(reading.reader(), FakeOracle())
    check.cancel()
    check.cancel()
    done = InterferenceCheck(Reading(pieces()).reader(), FakeOracle())
    report = done.run()
    done.cancel()
    assert done.report() == report


def test_entrees_deja_lues_acceptees() -> None:
    inputs = CheckInputs(tuple(pieces()))
    assert InterferenceCheck(inputs, FakeOracle()).run().lines_of(Nature.COLLISION)


# --- features/interference_read : étapes et plafond -------------------------------------------


@pytest.fixture
def reading_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """``features.interference_read`` sur un FreeCAD simulé, avec un document factice : chaque
    objet porte la pièce (``part``) que sa lecture rend ; ``None`` : pas une pièce."""
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features import interference_read as module

        monkeypatch.setattr(module, "_reader_of", lambda obj: None if obj.part is None else _read)
        monkeypatch.setattr(module, "_read_object", lambda obj: obj.part)
        monkeypatch.setattr(module, "_joint_links", lambda _doc: [])
        monkeypatch.setattr(module, "_depths", lambda _doc: {})
        yield module


def _read(obj: Any) -> CheckedPart | None:
    return obj.part  # type: ignore[no-any-return]


def document(count: int, part: CheckedPart | None = None) -> Any:
    objects = [types.SimpleNamespace(part=part, Name=f"o{i}") for i in range(count)]
    return types.SimpleNamespace(Objects=objects)


def test_la_lecture_rend_une_etape_par_objet_puis_les_entrees(reading_module: Any) -> None:
    doc = types.SimpleNamespace(
        Objects=[
            types.SimpleNamespace(part=plank("a", 0)),
            types.SimpleNamespace(part=None),
            types.SimpleNamespace(part=plank("b", 500)),
        ]
    )
    reader: Generator[None, None, CheckInputs] = reading_module.read_steps(doc)
    steps = 0
    try:
        while True:
            next(reader)
            steps += 1
    except StopIteration as done:
        inputs: CheckInputs = done.value
    assert steps == 4  # trois objets, puis les liaisons
    assert [part.name for part in inputs.parts] == ["a", "b"]
    assert reading_module.read_inputs(doc) == inputs


def test_un_objet_supprime_pendant_la_lecture_est_ignore(reading_module: Any) -> None:
    class Gone:
        @property
        def part(self) -> CheckedPart:
            raise ReferenceError("objet supprimé")

    doc = types.SimpleNamespace(Objects=[Gone(), types.SimpleNamespace(part=plank("a", 0))])
    inputs = reading_module.read_inputs(doc)
    assert [part.name for part in inputs.parts] == ["a"]


def test_plafond_de_pieces_du_document_entier(reading_module: Any) -> None:
    part = plank("p", 0)
    reading_module.check_size(document(MAX_CHECKED_PARTS, part))  # au plafond : accepté
    with pytest.raises(ValueError, match=f"{MAX_CHECKED_PARTS + 1} pièces") as error:
        reading_module.check_size(document(MAX_CHECKED_PARTS + 1, part))
    assert "Sélectionnez" in str(error.value)  # invite à vérifier une sélection


def test_plafond_ignore_les_objets_qui_ne_sont_pas_des_pieces(reading_module: Any) -> None:
    reading_module.check_size(document(MAX_CHECKED_PARTS * 2, None))


def test_une_selection_n_est_pas_plafonnee(reading_module: Any) -> None:
    doc = document(MAX_CHECKED_PARTS + 1, plank("p", 0))
    reading_module.check_size(doc, [doc.Objects[0]])


def test_plafond_parametre(reading_module: Any) -> None:
    doc = document(3, plank("p", 0))
    reading_module.check_size(doc, None, 3)
    with pytest.raises(ValueError, match="3 pièces"):
        reading_module.check_size(doc, None, 2)


def test_start_check_refuse_avant_toute_lecture(reading_module: Any) -> None:
    from freecad.menuiserie.features import interference

    doc = document(MAX_CHECKED_PARTS + 1, plank("p", 0))
    with pytest.raises(ValueError, match="pièces"):
        interference.start_check(doc)
    assert interference.start_check(document(2, None)).progress.fraction == 0.0
