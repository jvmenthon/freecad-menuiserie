# SPDX-License-Identifier: LGPL-2.1-or-later
"""Vérification des collisions (IC-b, spécification #307, V1, V2, V4, V5) : cadre complet,
planches qui se croisent, faces jointives, quincaillerie et objets d'autres ateliers ignorés.

Chaque rapport est comparé à celui d'OCC seul (chemin rapide des planches brutes désactivé)."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.integration.aides_verification import Nature, checked, names_of, shown
from tests.integration.types_assemblages import DOWELS, build, wood

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = importlib.import_module("freecad.menuiserie.api")
reading = importlib.import_module("freecad.menuiserie.features.interference_read")
BOARD = (600, 100, 22)


def stacked(document: Any, gap: float = 0.0) -> tuple[Any, Any]:
    """Deux planches l'une sur l'autre : la seconde à ``gap`` au-dessus de la première (négatif :
    elle y pénètre)."""
    first = wood(document, "A", BOARD, (0, 0, 0))
    where = App.Placement(App.Vector(0, 0, 22 + gap), App.Rotation())
    second = wood(document, "B", BOARD, where)
    document.recompute()
    return first, second


def test_v1_cadre_tenon_mortaise_complet_sans_probleme(cadre_assemble: Any) -> None:
    report = checked(cadre_assemble.doc)
    assert report.clean
    assert report.summary == ()


def test_v1_tourillons_sans_probleme(document: Any) -> None:
    build(document, DOWELS)
    assert checked(document).clean


def test_v2_deux_planches_qui_se_croisent(document: Any) -> None:
    a = wood(document, "A", BOARD, (0, 0, 0))
    b = wood(document, "B", BOARD, (350, -250, 90))  # x de 250 à 350, y de -250 à 350
    document.recompute()
    report = checked(document)
    (line,) = report.lines_of(Nature.COLLISION)
    assert (line.part_a, line.part_b) == names_of(a, b)
    assert line.measures.common_volume_mm3 == pytest.approx(100 * 100 * 22, rel=1e-6)
    assert sorted(line.measures.common_dimensions_mm) == pytest.approx([22, 100, 100], abs=1e-3)
    assert not line.measures.joined
    assert report.count(Nature.COLLISION) == 1


def test_v2_croisement_dans_un_repere_quelconque(document: Any) -> None:
    frame = App.Placement(App.Vector(120, -75, 40), App.Rotation(App.Vector(1, 2, 3), 37))
    wood(document, "A", BOARD, (0, 0, 0), frame)
    wood(document, "B", BOARD, (350, -250, 90), frame)
    document.recompute()
    (line,) = checked(document).lines_of(Nature.COLLISION)
    assert line.measures.common_volume_mm3 == pytest.approx(100 * 100 * 22, rel=1e-6)
    assert sorted(line.measures.common_dimensions_mm) == pytest.approx([22, 100, 100], abs=1e-3)


def test_v4_faces_jointives_a_1e7_pres(document: Any) -> None:
    first, second = stacked(document, gap=-1e-7)
    report = checked(document)
    assert report.lines_of(Nature.COLLISION) == ()
    (held,) = report.lines_of(Nature.NOT_HELD)
    assert len(held.contacts) == 1
    assert held.contacts[0].measures.contact_area_mm2 == pytest.approx(600 * 100, rel=1e-6)
    api.make_glue(first, second)
    assert checked(document).clean


def test_v4_jeu_de_1e7_entre_deux_faces_est_un_contact(document: Any) -> None:
    first, second = stacked(document, gap=1e-7)
    api.make_glue(first, second)
    assert checked(document).clean


def test_v4_contact_par_une_arete_ne_signale_rien(document: Any) -> None:
    wood(document, "A", BOARD, (0, 0, 0))
    wood(document, "B", BOARD, (600, 100, 0))  # n'a avec A que l'arête x = 600, y = 100
    document.recompute()
    report = checked(document)
    assert {line.nature for line in report.lines} == {Nature.FLOATING}
    assert report.count(Nature.UNJOINED_CONTACT) == 0


def test_v5_pieds_et_solides_d_un_autre_atelier_ignores(document: Any) -> None:
    panel = wood(document, "F", (600, 500, 19), (0, 0, 0))
    document.recompute()
    foot = api.make_foot(panel, foot_material="wood")
    block = document.addObject(
        "Part::Box", "Bloc"
    )  # 10 x 10 x 10 à l'origine : traverse le panneau
    document.recompute()
    parts = reading.read_inputs(document).parts
    assert [part.name for part in parts] == [shown(panel)]  # ni pieds, ni Part::Box
    assert foot.Shape.Volume > 0
    assert block.Shape.Volume > 0
    assert checked(document).clean


def test_v5_tourillons_ne_sont_pas_des_pieces(document: Any) -> None:
    montage = build(document, DOWELS)
    names = {part.name for part in reading.read_inputs(document).parts}
    assert names == set(names_of(montage.host, montage.guest))
    assert montage.joint.Shape.Volume > 0


def test_v5_coulisses_sont_une_liaison(document: Any) -> None:
    host = wood(document, "C", (500, 300, 19), (0, 0, 0))
    where = App.Placement(App.Vector(0, 50, 19 + 12.7), App.Rotation())
    guest = wood(document, "T", (450, 150, 16), where)
    document.recompute()
    before = checked(document)
    assert [line.nature for line in before.lines] == [Nature.FLOATING, Nature.FLOATING]
    assert all(line.nearable for line in before.lines)  # 12,7 mm : rapprochable
    api.make_drawer_slide(host, guest)
    after = checked(document)
    assert after.clean
    assert {part.name for part in reading.read_inputs(document).parts} == set(names_of(host, guest))
