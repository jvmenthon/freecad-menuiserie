# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des collisions, lecture seule du document, cache, paquets et performance (IC-b,
V8) : aucun objet ajouté, aucune transaction, document non modifié."""

from __future__ import annotations

import importlib
import time
from typing import Any

import pytest

from tests.integration.aides_verification import Nature, assert_same_report, occ_report
from tests.integration.cadre import stale_or_invalid
from tests.integration.types_assemblages import wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
interference = importlib.import_module("freecad.menuiserie.features.interference")
occ = importlib.import_module("freecad.menuiserie.features.interference_occ")
BOARD = (600, 100, 22)
PERFORMANCE_LIMIT_S = 10.0  # objectif de la spécification : 2 s sur un PC courant ; CI plus lente
COLUMNS, ROWS, BANDS = 25, 20, 5


def snapshot(doc: Any) -> dict[str, Any]:
    """État observable du document : objets, étiquettes, états, formes, placements, annulation."""
    objects = {
        obj.Name: (
            obj.Label,
            tuple(obj.State),
            obj.Placement.toMatrix().A if hasattr(obj, "Placement") else None,
            # Forme stockée seulement : celle d'un ``App::Link`` est recalculée à chaque lecture.
            obj.Shape.hashCode() if "Shape" in obj.PropertiesList else None,
        )
        for obj in doc.Objects
    }
    return {"objects": objects, "undo": doc.UndoCount, "redo": doc.RedoCount}


def test_aucune_ecriture_dans_le_document(cadre_assemble: Any) -> None:
    doc = cadre_assemble.doc
    wood(doc, "Croix", (600, 100, 22), (100, -200, 90))
    link = doc.addObject("App::Link", "Lien")
    link.LinkedObject = cadre_assemble.parts["M1"]
    doc.recompute()
    before = snapshot(doc)
    report = api.check_interferences(doc)
    api.check_interferences(doc, [cadre_assemble.parts["M1"]])
    assert report.lines  # le travail a bien été fait
    assert snapshot(doc) == before
    assert stale_or_invalid(doc) == []


def test_le_calcul_par_paquets_donne_le_meme_rapport(cadre_assemble: Any) -> None:
    doc = cadre_assemble.doc
    wood(doc, "Croix", (600, 100, 22), (100, -200, 90))
    doc.recompute()
    check = interference.start_check(doc)
    packets = 0
    while not check.step(0.0):  # budget nul : une mesure par paquet
        packets += 1
        assert 0.0 <= check.progress.fraction <= 1.0
    assert packets > 1
    assert check.progress.fraction == 1.0
    assert_same_report(check.report(), api.check_interferences(doc))
    assert check.parts[next(iter(check.parts))].label


def test_cache_les_paires_inchangees_ne_sont_pas_recalculees(cadre_assemble: Any) -> None:
    class Counting:
        """Oracle d'OCC qui compte ses calculs de distance."""

        def __init__(self) -> None:
            self.calls = 0
            self._oracle = occ.OccOracle()

        def distance(self, first: Any, second: Any) -> float:
            self.calls += 1
            return float(self._oracle.distance(first, second))

        def common(self, first: Any, second: Any) -> Any:
            return self._oracle.common(first, second)

        def contact_area(self, first: Any, second: Any, tolerance_mm: float) -> float:
            return float(self._oracle.contact_area(first, second, tolerance_mm))

    doc = cadre_assemble.doc
    cache = interference.InterferenceCache()
    oracle = Counting()
    first = interference.start_check(doc, cache=cache, oracle=oracle).run()
    made = oracle.calls
    assert made > 0
    second = interference.start_check(doc, cache=cache, oracle=oracle).run()
    assert oracle.calls == made  # tout vient du cache
    assert_same_report(first, second)


def test_selection_d_un_autre_document_refusee(document: Any) -> None:
    other = App.newDocument("Autre")
    try:
        foreign = wood(other, "X", BOARD, (0, 0, 0))
        with pytest.raises(ValueError, match="autre document"):
            api.check_interferences(document, [foreign])
    finally:
        App.closeDocument(other.Name)


def test_v8_cinq_cents_pieces(document: Any, capsys: pytest.CaptureFixture[str]) -> None:
    """Grille de 25 x 20 planches jointives (copies liées de répétitions) : mesurée et affichée.

    Une répétition donne au plus 100 pièces (``MAX_COPIES``) : cinq bandes de 25 x 4 planches,
    jointives entre elles."""
    band = ROWS // BANDS
    for index in range(BANDS):
        source = wood(document, f"P{index}", (100, 50, 20), (0, index * band * 50.0, 0))
        document.recompute()
        grid = (
            api.AxisRepeat(api.RepeatAxis.X, COLUMNS, 100.0),
            api.AxisRepeat(api.RepeatAxis.Y, band, 50.0),
        )
        api.make_repeat([source], api.RepeatParams(grid=grid))
    document.recompute()
    started = time.perf_counter()
    report = api.check_interferences(document)
    elapsed = time.perf_counter() - started
    with capsys.disabled():
        print(f"\nV8 : {COLUMNS * ROWS} pièces vérifiées en {elapsed:.2f} s (objectif 2 s)")
    assert elapsed < PERFORMANCE_LIMIT_S
    assert report.lines_of(Nature.COLLISION) == ()
    assert report.lines_of(Nature.FLOATING) == ()  # toutes se touchent
    # Aucun assemblage : une seule pièce tient. Les copies de mêmes origines et de mêmes contacts
    # sont regroupées (« et N copies », V6) : moins de lignes, mais le compte des occurrences reste
    # celui des pièces non tenues.
    not_held = report.lines_of(Nature.NOT_HELD)
    assert len(not_held) < COLUMNS * ROWS - 1
    assert sum(1 + line.copies for line in not_held) == COLUMNS * ROWS - 1
    assert report.count(Nature.NOT_HELD) == COLUMNS * ROWS - 1


def test_v8_chemin_rapide_et_occ_donnent_le_meme_rapport(document: Any) -> None:
    """Petite grille de 5 x 4 planches : mêmes lignes par le chemin rapide et par OCC seul."""
    source = wood(document, "P", (100, 50, 20), (0, 0, 0))
    document.recompute()
    grid = (api.AxisRepeat(api.RepeatAxis.X, 5, 100.0), api.AxisRepeat(api.RepeatAxis.Y, 4, 50.0))
    api.make_repeat([source], api.RepeatParams(grid=grid))
    wood(document, "Croix", (100, 50, 20), (150, 25, 0))  # chevauche des planches de la grille
    wood(document, "Loin", (100, 50, 20), (2000, 0, 0))
    document.recompute()
    fast = api.check_interferences(document)
    assert fast.lines_of(Nature.COLLISION)
    assert fast.lines_of(Nature.FLOATING)
    assert_same_report(fast, occ_report(document))
