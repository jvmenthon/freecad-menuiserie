# SPDX-License-Identifier: LGPL-2.1-or-later
"""Moteur de la vérification (IC-b) sans FreeCAD : chemin rapide, oracle, cache, paquets, portée."""

from __future__ import annotations

import pytest

from freecad.menuiserie.core.interference import GroupFinding, Nature, PairFinding
from freecad.menuiserie.core.interference.blocks import block_distance, block_measures
from freecad.menuiserie.core.interference.engine import (
    CheckedPart,
    DeclaredLink,
    InterferenceCache,
)
from tests.unit.aides_verification import FakeOracle, check_of, plank, report_of


def test_chevauchement_de_deux_planches_est_une_collision_sans_oracle() -> None:
    oracle = FakeOracle()
    rapport = report_of([plank("a", 0), plank("b", 50, 10, 5)], oracle=oracle)
    (ligne,) = rapport.lines_of(Nature.COLLISION)
    assert isinstance(ligne, PairFinding)
    assert ligne.measures.common_volume_mm3 == pytest.approx(50 * 40 * 15)
    assert sorted(ligne.measures.common_dimensions_mm) == pytest.approx([15, 40, 50])
    assert oracle.calls == {"distance": 0, "common": 0, "area": 0}  # chemin rapide


def test_contact_par_une_face_donne_la_surface() -> None:
    mesures = block_measures(plank("a", 0).block, plank("b", 0, 0, 20).block)  # type: ignore[arg-type]
    assert mesures is not None
    assert mesures.contact_area_mm2 == pytest.approx(100 * 50)
    assert mesures.distance_mm == 0
    assert mesures.common_volume_mm3 == 0


def test_arete_et_ecart() -> None:
    arete = block_measures(plank("a", 0).block, plank("b", 100, 50, 0).block)  # type: ignore[arg-type]
    assert arete is not None
    assert (arete.contact_area_mm2, arete.distance_mm) == (0, 0)
    ecart = block_distance(plank("a", 0).block, plank("b", 103, 0, 0).block)  # type: ignore[arg-type]
    assert ecart == pytest.approx(3)


def test_planches_en_biais_ne_prennent_pas_le_chemin_rapide() -> None:
    assert block_measures(plank("a", 0).block, plank("b", 0, degrees=30).block) is None  # type: ignore[arg-type]
    assert block_distance(plank("a", 0).block, plank("b", 0, degrees=30).block) is None  # type: ignore[arg-type]


def test_meme_rapport_par_le_chemin_rapide_et_par_l_oracle() -> None:
    def parts(raw: bool) -> list[CheckedPart]:
        return [
            plank("a", 0, raw=raw),
            plank("b", 50, 10, 5, raw=raw),  # collision
            plank("c", 0, 0, 20, raw=raw),  # contact avec a
            plank("d", 300, raw=raw),  # dans le vide
        ]

    oracle = FakeOracle()
    fast = report_of(parts(True))
    slow = report_of(parts(False), oracle=oracle)
    assert fast == slow
    assert oracle.calls["distance"] > 0


def test_oracle_pas_de_volume_ni_de_surface_quand_les_pieces_sont_ecartees() -> None:
    oracle = FakeOracle()
    report_of([plank("a", 0, raw=False), plank("b", 100.005, 0, 30, raw=False)], oracle=oracle)
    assert oracle.calls["common"] == 0
    assert oracle.calls["area"] == 0


def test_oracle_la_surface_n_est_mesuree_que_sans_collision() -> None:
    oracle = FakeOracle()
    report_of([plank("a", 0, raw=False), plank("b", 50, 10, 5, raw=False)], oracle=oracle)
    assert oracle.calls["common"] == 1
    assert oracle.calls["area"] == 0
    other = FakeOracle()
    report_of([plank("a", 0, raw=False), plank("b", 0, 0, 20, raw=False)], oracle=other)
    assert other.calls["area"] == 1


def test_cache_par_paire_invalide_par_la_signature() -> None:
    cache = InterferenceCache()
    oracle = FakeOracle()
    parts = [plank("a", 0, raw=False), plank("b", 50, 10, 5, raw=False), plank("c", 500, raw=False)]
    first = report_of(parts, oracle=oracle, cache=cache)
    calls = dict(oracle.calls)
    assert report_of(parts, oracle=oracle, cache=cache) == first
    assert oracle.calls == calls  # tout vient du cache
    moved = [parts[0], plank("b", 52, 10, 5, raw=False), parts[2]]
    again = report_of(moved, oracle=oracle, cache=cache)
    assert oracle.calls["common"] == calls["common"] + 1  # seule la paire (a, b) est refaite
    assert again != first


def test_le_cache_oublie_les_pieces_disparues() -> None:
    cache = InterferenceCache()
    report_of([plank("a", 0, raw=False), plank("b", 50, raw=False)], cache=cache)
    assert cache.measures
    report_of([plank("a", 0, raw=False), plank("z", 900, raw=False)], cache=cache)
    assert all("b" not in key for key in cache.measures)


def test_calcul_par_paquets() -> None:
    check = check_of([plank(f"p{i}", 0, 0, 20 * i) for i in range(6)])
    assert not check.finished
    with pytest.raises(RuntimeError):
        check.report()
    seen = []
    while not check.step(0.0):
        seen.append(check.progress.done)
    assert seen == sorted(seen)
    assert len(seen) >= 3  # budget nul : une mesure par paquet
    assert check.progress.finished
    assert check.progress.fraction == 1.0
    assert check.step(0.0)  # déjà fini
    assert check.report().lines_of(Nature.NOT_HELD)


def test_liaison_qui_tient_et_assemblage_defait() -> None:
    contact = [plank("a", 0), plank("b", 0, 0, 20)]
    tenu = report_of(contact, links=(DeclaredLink("b", "a"),))
    assert tenu.clean
    defait = report_of(contact, links=(DeclaredLink("a", "b", holds=False),))
    assert [line.nature for line in defait.lines] == [Nature.NOT_HELD]
    croise = [plank("a", 0), plank("b", 50, 10, 5)]
    rapport = report_of(croise, links=(DeclaredLink("a", "b", holds=False),))
    (ligne,) = rapport.lines_of(Nature.COLLISION_DESPITE_JOINT)
    assert isinstance(ligne, PairFinding)
    assert ligne.nature is Nature.COLLISION_DESPITE_JOINT
    assert ligne.repair
    assert report_of(croise, links=(DeclaredLink("a", "b"),)).lines_of(
        Nature.COLLISION_DESPITE_JOINT
    )


def test_deux_assemblages_sur_la_meme_paire_dont_un_tient() -> None:
    contact = [plank("a", 0), plank("b", 0, 0, 20)]
    links = (DeclaredLink("a", "b", holds=False), DeclaredLink("b", "a"))
    assert report_of(contact, links=links).clean


def test_liaison_sans_contact_tient_une_piece_ecartee() -> None:
    parts = [plank("a", 0), plank("b", 0, 0, 22)]  # coulisse : jeu de 2 mm
    assert report_of(parts, links=(DeclaredLink("a", "b"),)).clean
    (vide, _autre) = report_of(parts).lines
    assert vide.nature is Nature.FLOATING


def test_piece_dans_le_vide_et_pieces_proches() -> None:
    parts = [plank("a", 0), plank("b", 103), plank("c", 1000)]
    floating = report_of(parts).lines_of(Nature.FLOATING)
    by_part = {line.parts[0]: line for line in floating if isinstance(line, GroupFinding)}
    near, far = by_part["a"].nearest, by_part["c"].nearest
    assert near is not None
    assert far is not None
    assert near.part == "b"
    assert near.distance_mm == pytest.approx(3)
    assert by_part["a"].nearable
    assert far.part == "b"
    assert far.distance_mm == pytest.approx(1000 - 203)
    assert not by_part["c"].nearable


def test_portee_de_la_selection() -> None:
    parts = [plank("a", 0), plank("b", 50, 10, 5), plank("c", 500), plank("d", 550, 10, 5)]
    tout = report_of(parts)
    assert len(tout.lines_of(Nature.COLLISION)) == 2
    seul = report_of(parts, scope=frozenset({"c"}))
    (collision,) = seul.lines_of(Nature.COLLISION)
    assert collision.key == ("c", "d")  # type: ignore[union-attr]
    assert all("a" not in getattr(line, "parts", ()) for line in seul.lines)


def test_copies_de_repetition_en_une_ligne() -> None:
    parts = [plank("montant", 0, size=(40, 400, 20))]
    parts += [
        plank(f"etagere{k}", 20, 100 * k, 0, size=(100, 20, 20), origin="etagere") for k in range(4)
    ]
    (ligne,) = report_of(parts).lines_of(Nature.COLLISION)
    assert isinstance(ligne, PairFinding)
    assert ligne.copies == 3
    assert report_of(parts).count(Nature.COLLISION) == 4


def test_un_seul_ou_aucune_piece() -> None:
    assert report_of([]).clean
    assert report_of([plank("seule", 0)]).clean


def test_tolerance_differente_passe_par_l_oracle() -> None:
    from freecad.menuiserie.core.interference import InterferenceSettings

    oracle = FakeOracle()
    parts = [plank("a", 0), plank("b", 0, 0, 20)]
    report_of(parts, oracle=oracle, settings=InterferenceSettings(contact_tolerance_mm=0.05))
    assert oracle.calls["distance"] == 1
