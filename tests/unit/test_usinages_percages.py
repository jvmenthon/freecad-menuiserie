# SPDX-License-Identifier: LGPL-2.1-or-later
"""Perçages d'une pièce : trou, trou lamé, trou fraisé (spécification § 4.1, 6, 10)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import Axis, Cylinder
from freecad.menuiserie.core.machining import (
    OVERRUN_MM,
    Anchor,
    Anchored,
    Drilling,
    Face,
    HoleFamily,
    HoleParams,
    MachiningError,
    PartSize,
    drilling_solids,
    tip_height,
)
from tests.unit.aides_usinages import PLATE, cones, cylinders

THROUGH_BY_FACE = {
    Face.X_POS: 600.0,
    Face.X_NEG: 600.0,
    Face.Y_POS: 400.0,
    Face.Y_NEG: 400.0,
    Face.Z_POS: 18.0,
    Face.Z_NEG: 18.0,
}


def drill(family: HoleFamily = HoleFamily.HOLE, **params: Any) -> Drilling:
    """Perçage au centre de la face ``Z+`` (défauts de la spécification) avec ces paramètres."""
    return Drilling(family, params=HoleParams(**params))


def test_defauts_trou_de_8_debouchant_au_centre() -> None:
    (hole,) = drilling_solids(PLATE, Drilling())
    assert isinstance(hole, Cylinder)
    assert (hole.radius, hole.axis) == (4.0, Axis.Z_NEG)
    assert (hole.base.x, hole.base.y) == (300.0, 200.0)


def test_depasse_de_0_01_mm_a_l_entree_et_a_la_sortie() -> None:
    (hole,) = cylinders(drilling_solids(PLATE, Drilling()))
    assert OVERRUN_MM == 0.01
    assert hole.base.z == pytest.approx(18.01)  # 0,01 mm au-dessus de la face d'entrée
    assert hole.base.z - hole.height == pytest.approx(-0.01)  # et sous la face de sortie
    assert hole.height == pytest.approx(18.02)


@pytest.mark.parametrize("face", list(Face))
def test_perçage_sur_chaque_face_entre_dans_la_matiere(face: Face) -> None:
    (hole,) = cylinders(drilling_solids(PLATE, Drilling(face=face)))
    through = THROUGH_BY_FACE[face]
    assert hole.height == pytest.approx(through + 2 * OVERRUN_MM)
    index, sign = hole.axis.index, hole.axis.sign
    assert index == "XYZ".index(face.value[0])
    assert sign == (-1 if face.value[1] == "+" else 1)  # axe opposé à la normale sortante
    start = hole.base.component(index)
    surface = through if face.value[1] == "+" else 0.0
    assert start == pytest.approx(surface - sign * OVERRUN_MM)


def test_debouchant_suit_l_epaisseur_de_la_piece() -> None:
    for thickness in (18.0, 25.0, 40.0):
        (hole,) = cylinders(drilling_solids(PartSize(600.0, 400.0, thickness), Drilling()))
        assert hole.height == pytest.approx(thickness + 2 * OVERRUN_MM)


def test_trou_borgne_fond_plat() -> None:
    (hole,) = cylinders(drilling_solids(PLATE, drill(diameter=8.0, depth=10.0)))
    assert hole.height == pytest.approx(10.0 + OVERRUN_MM)  # dépasse de la face d'entrée seule
    assert hole.base.z - hole.height == pytest.approx(8.0)  # fond à 10 mm sous la face


def test_trou_borgne_fond_en_pointe_118() -> None:
    solids = drilling_solids(PLATE, drill(diameter=8.0, depth=10.0, pointed=True))
    (shaft,), (tip,) = cylinders(solids), cones(solids)
    assert shaft.height == pytest.approx(10.0 + OVERRUN_MM)
    assert tip_height(8.0) == pytest.approx(4.0 / math.tan(math.radians(59.0)))
    assert (tip.base_radius, tip.top_radius) == (4.0, 0.0)
    assert tip.height == pytest.approx(2.4034, abs=1e-4)
    assert tip.base.z == pytest.approx(8.0)  # la pointe démarre au fond du fût
    assert tip.axis.value == "-Z"


def test_pointe_ignoree_pour_un_trou_debouchant() -> None:
    assert not cones(drilling_solids(PLATE, drill(pointed=True)))


def test_pointe_qui_sortirait_de_la_piece_refusee() -> None:
    with pytest.raises(MachiningError, match="pointe du foret"):
        drilling_solids(PLATE, drill(diameter=8.0, depth=16.0, pointed=True))
    assert drilling_solids(PLATE, drill(diameter=8.0, depth=15.0, pointed=True))


def test_trou_lame_par_defaut_2_fois_le_diametre_sur_3_mm() -> None:
    solids = drilling_solids(PLATE, drill(HoleFamily.COUNTERBORE, diameter=8.0))
    hole, bore = sorted(cylinders(solids), key=lambda c: c.radius)
    assert hole.radius == 4.0
    assert hole.height == pytest.approx(18.02)
    assert bore.radius == 8.0
    assert bore.height == pytest.approx(3.0 + OVERRUN_MM)
    assert bore.base.z == pytest.approx(18.01)  # le lamage s'ouvre sur la même face que le trou


def test_trou_lame_cotes_choisies() -> None:
    params = {"diameter": 5.0, "counterbore_diameter": 12.0, "counterbore_depth": 4.0}
    solids = drilling_solids(PLATE, drill(HoleFamily.COUNTERBORE, **params))
    assert sorted((c.radius, round(c.height, 2)) for c in cylinders(solids)) == [
        (2.5, 18.02),
        (6.0, 4.01),
    ]


def test_trou_fraisé_par_defaut_90_degres_diametre_double() -> None:
    solids = drilling_solids(PLATE, drill(HoleFamily.COUNTERSINK, diameter=5.0))
    (hole,), (cone,) = cylinders(solids), cones(solids)
    assert hole.radius == 2.5
    assert cone.top_radius == pytest.approx(2.5)  # se raccorde au trou
    assert cone.height == pytest.approx(2.5 + OVERRUN_MM)  # (10 - 5) / 2 / tan 45°
    assert cone.base_radius == pytest.approx(5.0 + OVERRUN_MM)  # fraisure Ø 10 en surface
    assert cone.base.z == pytest.approx(18.0 + OVERRUN_MM)


def test_fraisure_angle_et_diametre_choisis() -> None:
    params = {"diameter": 4.0, "countersink_diameter": 12.0, "countersink_angle": 60.0}
    (cone,) = cones(drilling_solids(PLATE, drill(HoleFamily.COUNTERSINK, **params)))
    depth = 4.0 / math.tan(math.radians(30.0))
    assert cone.height == pytest.approx(depth + OVERRUN_MM)
    assert cone.top_radius == pytest.approx(2.0)


@pytest.mark.parametrize(
    ("family", "params", "message"),
    [
        (HoleFamily.HOLE, {"depth": 19.0}, "dépasse l'épaisseur traversée"),
        (HoleFamily.COUNTERBORE, {"counterbore_diameter": 6.0}, "diamètre du lamage"),
        (HoleFamily.COUNTERBORE, {"depth": 3.0}, "profondeur du lamage"),
        (HoleFamily.COUNTERBORE, {"counterbore_depth": 18.0}, "profondeur du lamage"),
        (HoleFamily.COUNTERSINK, {"countersink_angle": 5.0}, "angle de la fraisure"),
        (HoleFamily.COUNTERSINK, {"countersink_angle": 175.0}, "angle de la fraisure"),
        (HoleFamily.COUNTERSINK, {"countersink_diameter": 7.0}, "diamètre de la fraisure"),
        (HoleFamily.COUNTERSINK, {"countersink_diameter": 100.0}, "moins profonde que le trou"),
    ],
)
def test_bornes_des_familles(family: HoleFamily, params: dict[str, float], message: str) -> None:
    with pytest.raises(MachiningError, match=message):
        drilling_solids(PLATE, drill(family, **params))


def test_profondeur_egale_a_l_epaisseur_acceptee_et_au_dela_refusee() -> None:
    assert drilling_solids(PLATE, drill(depth=18.0))
    with pytest.raises(MachiningError, match="19 mm"):
        drilling_solids(PLATE, drill(depth=18.5 + 0.5))


def test_profondeur_negative_refusee_et_zero_est_debouchant() -> None:
    with pytest.raises(MachiningError, match="supérieure à 0"):
        HoleParams(depth=-1.0)
    assert HoleParams(depth=0.0).through


def test_diametre_minimum_1_mm() -> None:
    assert HoleParams(diameter=1.0).diameter == 1.0
    for diameter in (0.0, 0.99, -3.0):
        with pytest.raises(MachiningError, match="au moins 1 mm"):
            HoleParams(diameter=diameter)
    with pytest.raises(MachiningError, match="finies"):
        HoleParams(diameter=float("nan"))


def test_les_familles_ont_un_registre_complet() -> None:
    from freecad.menuiserie.core.machining import HOLE_FAMILIES, hole_family

    assert set(HOLE_FAMILIES) == set(HoleFamily)
    assert [family.value for family in HoleFamily] == ["hole", "counterbore", "countersink"]
    assert all(hole_family(family).family is family for family in HoleFamily)


@pytest.mark.parametrize(("offset", "kept"), [(-2.0, True), (-3.9, True), (-4.0, False)])
def test_en_partie_hors_de_la_piece_permis_entierement_hors_refuse(
    offset: float, kept: bool
) -> None:
    description = Drilling(u=Anchored(Anchor.START, offset), v=Anchored(Anchor.START, 50.0))
    if kept:
        assert len(drilling_solids(PLATE, description)) == 1
    else:
        with pytest.raises(MachiningError, match="entièrement hors de la pièce"):
            drilling_solids(PLATE, description)


def test_hors_de_la_piece_par_la_fin() -> None:
    description = Drilling(u=Anchored(Anchor.END, -10.0))
    with pytest.raises(MachiningError, match="hors de la pièce"):
        drilling_solids(PLATE, description)


def test_le_lamage_compte_pour_l_emprise_hors_matiere() -> None:
    # Trou Ø 8 centré à -6 : hors de la pièce ; avec un lamage Ø 16 il mord dans la face.
    u, v = Anchored(Anchor.START, -6.0), Anchored(Anchor.START, 50.0)
    with pytest.raises(MachiningError):
        drilling_solids(PLATE, Drilling(u=u, v=v))
    assert drilling_solids(PLATE, Drilling(HoleFamily.COUNTERBORE, u=u, v=v))
