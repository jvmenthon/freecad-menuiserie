# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des assemblages manquants (IC-b, V3, V6, V10 à V12, Collage, portée, copies,
Std Parts imbriqués, liens)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.etat_objets import objet_casse
from tests.integration.aides_verification import Nature, checked, names_of, shown
from tests.integration.types_assemblages import wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
BOARD = (600, 100, 22)
UPRIGHT = App.Rotation(App.Vector(0, 1, 0), -90)  # X local vers le haut, Z local vers -X


def carcass(document: Any) -> dict[str, Any]:
    """Caisson : deux joues debout (x de 0 à 19 et de 581 à 600) et un dessous entre elles, plus
    une étagère entre les joues à 250 mm de haut. Rien n'est assemblé."""
    left = wood(
        document, "Joue gauche", (500, 400, 19), App.Placement(App.Vector(19, 0, 0), UPRIGHT)
    )
    right = wood(
        document, "Joue droite", (500, 400, 19), App.Placement(App.Vector(600, 0, 0), UPRIGHT)
    )
    bottom = wood(document, "Dessous", (562, 400, 19), (19, 0, 0))
    shelf = wood(
        document, "Étagère", (562, 400, 19), App.Placement(App.Vector(19, 0, 250), App.Rotation())
    )
    document.recompute()
    return {"left": left, "right": right, "bottom": bottom, "shelf": shelf}


def test_v3_etagere_posee_sans_assemblage_est_non_tenue(document: Any) -> None:
    parts = carcass(document)
    api.make_glue(parts["bottom"], parts["left"])
    api.make_glue(parts["bottom"], parts["right"])
    report = checked(document)
    (line,) = report.lines
    assert line.nature is Nature.NOT_HELD
    assert line.parts == (shown(parts["shelf"]),)
    assert set(line.main_parts) == set(names_of(parts["left"], parts["right"], parts["bottom"]))
    assert len(line.contacts) == 2
    sides = {name for contact in line.contacts for name in contact.key} - set(line.parts)
    assert sides == set(names_of(parts["left"], parts["right"]))
    assert all(c.nature is Nature.UNJOINED_CONTACT for c in line.contacts)
    assert report.lines_of(Nature.UNJOINED_CONTACT) == ()  # rangés sous la ligne « non tenue »
    assert report.count(Nature.NOT_HELD) == 1


def test_v3_sans_aucun_assemblage_toute_piece_hors_du_groupe_principal_est_non_tenue(
    document: Any,
) -> None:
    carcass(document)
    report = checked(document)
    assert report.count(Nature.NOT_HELD) == 3
    assert sum(len(line.contacts) for line in report.lines_of(Nature.NOT_HELD)) >= 3


def test_collage_remplace_le_contact_sans_assemblage(document: Any) -> None:
    first = wood(document, "A", BOARD, (0, 0, 0))
    second = wood(document, "B", BOARD, App.Placement(App.Vector(0, 0, 22), App.Rotation()))
    document.recompute()
    (line,) = checked(document).lines_of(Nature.NOT_HELD)
    assert len(line.contacts) == 1
    api.make_glue(first, second)
    assert checked(document).clean
    second.Placement = App.Placement(App.Vector(0, 0, 50), App.Rotation())  # décollée
    document.recompute()
    report = checked(document)  # défait : la paire est déclarée mais ne tient plus
    assert [line.nature for line in report.lines] == [Nature.FLOATING, Nature.FLOATING]


def test_collision_avec_un_collage_defait_est_une_seule_ligne_a_reparer(document: Any) -> None:
    """Le collage défait par le chevauchement est déjà la « collision malgré un assemblage » : la
    pièce n'est pas aussi « Non tenue » (le problème n'est pas compté deux fois)."""
    first = wood(document, "A", BOARD, (0, 0, 0))
    second = wood(document, "B", BOARD, App.Placement(App.Vector(0, 0, 22), App.Rotation()))
    document.recompute()
    api.make_glue(first, second)
    second.Placement = App.Placement(App.Vector(0, 0, 10), App.Rotation())  # chevauche A
    document.recompute()
    report = checked(document)
    (line,) = report.lines
    assert line.nature is Nature.COLLISION_DESPITE_JOINT
    assert line.repair
    assert report.count(Nature.NOT_HELD) == 0


def test_v6_repetition_de_quatre_etageres_une_seule_ligne(document: Any) -> None:
    wood(document, "Montant", (600, 50, 22), (0, 0, 0))
    shelf = wood(document, "Etagere", (50, 200, 22), (100, -75, 0))  # traverse le montant
    document.recompute()
    repeat = api.make_repeat([shelf], api.RepeatParams(count=3, step=150.0, axis="X"))
    document.recompute()
    report = checked(document)
    (line,) = report.lines_of(Nature.COLLISION)
    assert line.copies == 3
    assert len(line.copy_keys) == 3
    assert line.measures.common_volume_mm3 == pytest.approx(50 * 50 * 22, rel=1e-6)
    assert report.count(Nature.COLLISION) == 4  # le résumé compte les occurrences
    assert dict(report.summary)[Nature.COLLISION] == 4
    only_source = checked(document, [shelf])  # la source seule : sa paire
    assert [line.copies for line in only_source.lines_of(Nature.COLLISION)] == [0]
    whole = checked(document, [repeat])  # la répétition : la source et ses copies
    assert [line.copies for line in whole.lines_of(Nature.COLLISION)] == [3]


def test_v6_repetition_de_quatre_etageres_posees_une_ligne_non_tenue(document: Any) -> None:
    """Quatre étagères copies posées contre un montant sans assemblage : une ligne « Non tenue »
    et trois copies ; le résumé compte les quatre occurrences."""
    wood(document, "Montant", (600, 50, 22), (0, 0, 0))
    shelf = wood(document, "Etagere", (50, 200, 22), (100, 50, 0))  # contre la face du montant
    document.recompute()
    api.make_repeat([shelf], api.RepeatParams(count=3, step=150.0, axis="X"))
    document.recompute()
    report = checked(document)
    (line,) = report.lines_of(Nature.NOT_HELD)
    assert line.copies == 3
    assert len(line.copy_keys) == 3
    assert len(line.contacts) == 1
    assert report.count(Nature.NOT_HELD) == 4
    assert dict(report.summary)[Nature.NOT_HELD] == 4


def test_portee_de_la_selection(document: Any) -> None:
    wood(document, "A", BOARD, (0, 0, 0))
    wood(document, "B", BOARD, (350, -250, 90))
    far = wood(document, "Loin", BOARD, (0, 3000, 0))
    document.recompute()
    assert checked(document).lines_of(Nature.COLLISION)
    scoped = checked(document, [far])
    assert scoped.lines_of(Nature.COLLISION) == ()
    assert [line.parts for line in scoped.lines] == [(shown(far),)]  # dans le vide


def test_v10_etagere_a_3_mm_est_dans_le_vide_et_rapprochable(document: Any) -> None:
    cheek = wood(document, "Joue gauche", BOARD, (0, 0, 0))
    shelf = wood(document, "Étagère", BOARD, App.Placement(App.Vector(0, 0, 25), App.Rotation()))
    document.recompute()
    report = checked(document)
    by_part = {line.parts[0]: line for line in report.lines_of(Nature.FLOATING)}
    line = by_part[shown(shelf)]
    assert line.nearest.part == shown(cheek)
    assert line.nearest.distance_mm == pytest.approx(3.0, abs=1e-3)
    assert line.nearable


def drawer(document: Any) -> dict[str, Any]:
    """Côté de caisson ``C`` et tiroir de quatre pièces collées entre elles (``T`` posé sur ``C``,
    ``D2`` à ``D4`` empilées dessus), sans coulisse."""
    parts = {"C": wood(document, "C", (700, 400, 19), (0, 0, 0))}
    for index, name in enumerate(("T", "D2", "D3", "D4")):
        where = App.Placement(App.Vector(0, 50, 19 + 16 * index), App.Rotation())
        parts[name] = wood(document, name, (450, 150, 16), where)
    document.recompute()
    for below, above in (("T", "D2"), ("D2", "D3"), ("D3", "D4")):
        api.make_glue(parts[below], parts[above])
    return parts


def test_v11_tiroir_sans_coulisse_est_une_ligne_non_tenue(document: Any) -> None:
    parts = drawer(document)
    report = checked(document)
    (line,) = report.lines
    assert line.nature is Nature.NOT_HELD
    assert set(line.parts) == set(names_of(*(parts[n] for n in ("T", "D2", "D3", "D4"))))
    assert line.main_parts == names_of(parts["C"])
    assert [c.key for c in line.contacts] == [tuple(sorted(names_of(parts["C"], parts["T"])))]


def test_v11_tiroir_avec_coulisse_rien(document: Any) -> None:
    parts = drawer(document)
    joint = api.make_drawer_slide(parts["C"], parts["T"])
    assert not objet_casse(joint)  # les côtés se touchent : accepté, la coulisse tient le tiroir
    assert checked(document).clean


def test_v12_deux_meubles_separes(document: Any) -> None:
    for index, shift in enumerate((0, 5000)):
        below = wood(document, f"B{index}", BOARD, (shift, 0, 0))
        above = wood(
            document, f"H{index}", BOARD, App.Placement(App.Vector(shift, 0, 22), App.Rotation())
        )
        document.recompute()
        api.make_glue(below, above)
    assert checked(document).clean


def test_pieces_de_std_parts_differents_a_leur_position_globale(document: Any) -> None:
    first = wood(document, "A", (100, 100, 22), (0, 0, 0))
    second = wood(document, "B", (100, 100, 22), (0, 0, 0))  # même place locale que A
    for name, shift, part in (("Caisson1", 0, first), ("Caisson2", 50, second)):
        container = document.addObject("App::Part", name)
        container.Placement = App.Placement(App.Vector(shift, 0, 0), App.Rotation())
        container.addObject(part)
    document.recompute()
    (line,) = checked(document).lines_of(Nature.COLLISION)
    assert line.measures.common_volume_mm3 == pytest.approx(50 * 100 * 22, rel=1e-6)


def test_lien_vers_une_piece_a_son_placement(document: Any) -> None:
    board = wood(document, "A", BOARD, (0, 0, 0))
    link = document.addObject("App::Link", "Lien")
    link.LinkedObject = board
    link.Placement = App.Placement(App.Vector(50, 10, 5), App.Rotation())
    document.recompute()
    (line,) = checked(document).lines_of(Nature.COLLISION)
    assert link.Name in line.key
    assert line.measures.common_volume_mm3 == pytest.approx(550 * 90 * 17, rel=1e-6)
