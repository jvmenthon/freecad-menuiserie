# SPDX-License-Identifier: LGPL-2.1-or-later
"""Propriétés d'un usinage de pièce ↔ description du calcul (lot U-c, ADR 0083) : conversion
sans FreeCAD, aller-retour de chaque famille, contrat de persistance des énumérations."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core._extrusion import Extrusion
from freecad.menuiserie.core.geometry import Cylinder
from freecad.menuiserie.core.machining import (
    PROPERTY_CHOICES,
    PROPERTY_DEFAULTS,
    PROPERTY_FAMILIES,
    Anchor,
    Anchored,
    ArcMode,
    Corner,
    CornerKind,
    CornerParams,
    Cutout,
    CutoutFamily,
    Drilling,
    Face,
    GrooveParams,
    HoleFamily,
    HoleParams,
    MachiningError,
    NotchParams,
    NotchSide,
    PartSize,
    Series,
    SeriesDirection,
    SeriesKind,
    ShapeAnchor,
    ShapeKind,
    ShapeParams,
    Spacing,
    Vertex,
    description_from_values,
    description_solids,
    is_drilling_family,
    system32,
    values_from_description,
)

PLATE = PartSize(600.0, 400.0, 18.0)
LINE = Series(SeriesKind.LINE, SeriesDirection.U, Spacing(4, 64.0), Spacing())
GRID = Series(SeriesKind.GRID, SeriesDirection.U, Spacing(3, 0.0, 40.0, 50.0), Spacing(2, 60.0))

DRILLINGS = {
    "trou par défaut": Drilling(),
    "trou borgne en pointe": Drilling(params=HoleParams(6.0, 12.0, pointed=True)),
    "trou lamé": Drilling(
        HoleFamily.COUNTERBORE,
        Face.Y_POS,
        Anchored(Anchor.START, 50.0),
        Anchored(Anchor.END, 9.0),
        HoleParams(8.0, 15.0, counterbore_diameter=16.0, counterbore_depth=4.0),
    ),
    "trou fraisé en ligne": Drilling(
        HoleFamily.COUNTERSINK,
        Face.Z_NEG,
        params=HoleParams(5.0, 0.0, countersink_diameter=10.0, countersink_angle=100.0),
        series=LINE,
    ),
    "système 32": system32(Face.X_POS, 6, SeriesDirection.V),
}
CUTOUTS = {
    "lumière par défaut": Cutout(),
    "lumière ronde en grille": Cutout(
        shape=ShapeKind.ROUND, params=ShapeParams(diameter=30.0), series=GRID, depth=10.0
    ),
    "triangle ancré": Cutout(
        family=CutoutFamily.EDGE_CUT,
        shape=ShapeKind.TRIANGLE,
        params=ShapeParams(
            length=80.0, width=40.0, apex_offset=-10.0, right_angle=True, anchor=ShapeAnchor.U_START
        ),
    ),
    "arc par rayon et angle": Cutout(
        shape=ShapeKind.ARC,
        params=ShapeParams(arc_mode=ArcMode.RADIUS, radius=60.0, angle=120.0, rotation=30.0),
    ),
    "polygone régulier": Cutout(
        shape=ShapeKind.POLYGON, params=ShapeParams(sides=8, diameter=40.0, across_flats=True)
    ),
    "polygone par points": Cutout(
        shape=ShapeKind.POINTS,
        params=ShapeParams(points=(Vertex(0, 0), Vertex(60, 0, 5.0), Vertex(30, 40))),
    ),
    "encoche": Cutout(
        family=CutoutFamily.NOTCH,
        notch=NotchParams(60.0, 40.0, 5.0, NotchSide.END_START),
    ),
    "rainure arrêtée": Cutout(
        family=CutoutFamily.GROOVE,
        depth=8.0,
        groove=GrooveParams(8.0, 20.0, 30.0, True, SeriesDirection.V),
    ),
    "coins": Cutout(
        family=CutoutFamily.CORNER,
        corner=CornerParams(CornerKind.CHAMFER, 10.0, 15.0, 25.0, (Corner.START_START,)),
    ),
}


ALL: list[Drilling | Cutout] = [*DRILLINGS.values(), *CUTOUTS.values()]


@pytest.mark.parametrize("description", DRILLINGS.values(), ids=list(DRILLINGS))
def test_un_percage_fait_l_aller_retour(description: Drilling) -> None:
    assert description_from_values(values_from_description(description)) == description


@pytest.mark.parametrize("description", CUTOUTS.values(), ids=list(CUTOUTS))
def test_une_decoupe_fait_l_aller_retour(description: Cutout) -> None:
    assert description_from_values(values_from_description(description)) == description


def test_les_valeurs_ecrites_sont_des_types_simples() -> None:
    """Rien d'autre que nombres, booléens, textes et listes : une propriété FreeCAD les porte."""
    for description in ALL:
        for name, value in values_from_description(description).items():
            assert isinstance(value, bool | int | float | str | list), name
            assert name in PROPERTY_DEFAULTS


def test_les_valeurs_des_enumerations_sont_declarees() -> None:
    for description in ALL:
        for name, value in values_from_description(description).items():
            if name in PROPERTY_CHOICES:
                assert value in PROPERTY_CHOICES[name], name


def test_valeurs_par_defaut_trou_de_8_debouchant_centre_sur_le_parement() -> None:
    description = description_from_values(PROPERTY_DEFAULTS)
    assert description == Drilling()
    assert PROPERTY_DEFAULTS["Family"] == "hole"
    assert PROPERTY_DEFAULTS["Face"] == "Z+"
    assert (PROPERTY_DEFAULTS["Diameter"], PROPERTY_DEFAULTS["Depth"]) == (
        8.0,
        0.0,
    )  # 0 : débouchant (figé)
    assert (PROPERTY_DEFAULTS["UReference"], PROPERTY_DEFAULTS["UOffset"]) == ("center", 0.0)


def test_une_famille_de_decoupe_donne_la_decoupe_par_defaut_des_autres_proprietes() -> None:
    values = {**PROPERTY_DEFAULTS, "Family": "notch"}
    assert description_from_values(values) == Cutout(family=CutoutFamily.NOTCH)


def test_les_proprietes_d_une_autre_famille_sont_ignorees() -> None:
    values = {**PROPERTY_DEFAULTS, "Family": "opening", "Diameter": 3.0, "CountersinkAngle": 12.0}
    assert description_from_values(values) == Cutout()


# --- contrat de persistance (ADR 0003) : valeurs écrites dans les documents -------------------


def test_familles_figees_dans_l_ordre() -> None:
    assert PROPERTY_FAMILIES == (
        "hole",
        "counterbore",
        "countersink",
        "opening",
        "notch",
        "edge_cut",
        "groove",
        "corner",
        "footprint",
        "sketch",
        "contour",
    )
    assert [is_drilling_family(family) for family in PROPERTY_FAMILIES] == [True] * 3 + [False] * 8


def test_enumerations_figees() -> None:
    assert PROPERTY_CHOICES["Face"] == ["X+", "X-", "Y+", "Y-", "Z+", "Z-"]
    assert PROPERTY_CHOICES["UReference"] == ["start", "center", "end"]
    assert PROPERTY_CHOICES["SeriesKind"] == ["single", "line", "grid"]
    assert PROPERTY_CHOICES["SeriesDirection"] == ["u", "v"]
    shapes = PROPERTY_CHOICES["ShapeKind"]
    assert (shapes[0], shapes[-1], len(shapes)) == ("rectangle", "points", 8)
    assert shapes.index("triangle") == 3 and shapes.index("sector") == 6
    assert PROPERTY_CHOICES["CornerKind"] == ["chamfer", "round"]
    assert PROPERTY_CHOICES["ShapeArcMode"] == ["chord", "radius"]
    assert PROPERTY_CHOICES["NotchSide"][:4] == ["u-v-", "u+v-", "u-v+", "u+v+"]


# --- refus ------------------------------------------------------------------------------------


def test_une_enumeration_inconnue_est_refusee() -> None:
    with pytest.raises(ValueError, match="Z"):
        description_from_values({**PROPERTY_DEFAULTS, "Face": "Z?"})
    with pytest.raises(ValueError, match="futur"):
        description_from_values({**PROPERTY_DEFAULTS, "Family": "futur"})


@pytest.mark.parametrize(
    "values",
    [
        {"Diameter": 0.5},
        {"Diameter": 250.0},
        {"Depth": -1.0},
        {"UOffset": 20000.0},
        {"CountU": 0, "SeriesKind": "line"},
        {"CountU": 2000, "SeriesKind": "line"},
        {"StepU": -3.0, "CountU": 2, "SeriesKind": "line"},
        {"Diameter": float("nan")},
    ],
)
def test_une_valeur_hors_bornes_est_refusee_par_le_calcul(values: dict[str, Any]) -> None:
    with pytest.raises(MachiningError):
        description_from_values({**PROPERTY_DEFAULTS, **values})


# --- solides ----------------------------------------------------------------------------------


def test_solides_d_un_percage_en_ligne() -> None:
    solids = description_solids(
        PLATE, description_from_values(values_from_description(DRILLINGS["trou fraisé en ligne"]))
    )
    assert len(solids) == 4 * 2  # quatre trous, un cylindre et un cône chacun


def test_solides_d_une_decoupe() -> None:
    (solid,) = description_solids(PLATE, Cutout())
    assert isinstance(solid, Extrusion)


def test_solide_d_un_trou_debouchant_traverse_l_epaisseur() -> None:
    (solid,) = description_solids(PLATE, Drilling())
    assert isinstance(solid, Cylinder)
    assert solid.height > PLATE.thickness


def test_percage_entierement_hors_de_la_piece_est_refuse() -> None:
    far = Drilling(u=Anchored(Anchor.START, 5000.0))
    with pytest.raises(MachiningError):
        description_solids(PLATE, far)
