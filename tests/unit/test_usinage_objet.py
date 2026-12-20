# SPDX-License-Identifier: LGPL-2.1-or-later
"""Objet « Usinage » (``PartMachining``) et pièce usinée en version 3 (lot U-c, ADR 0083) :
lecture et écriture des propriétés, forme vide, usinage impossible signalé sans bloquer la pièce,
plafond de 500 usinages, refus avant toute création. FreeCAD simulé (tests/integration pour le
vrai document)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    PROPERTY_DEFAULTS,
    Anchor,
    Anchored,
    Cutout,
    CutoutFamily,
    Drilling,
    HoleParams,
    ShapeKind,
    ShapeParams,
    Slot,
    Vertex,
    values_from_description,
)
from tests.unit.aides_freecad import simulated_freecad

LENGTH_PROPERTIES = {
    "Diameter",
    "Depth",
    "UOffset",
    "ShapeLength",
    "StepU",
    "CountersinkAngle",
    "LengthGap",
    "WidthGap",
    "FootprintGap",
}


def quantity(value: float) -> Any:
    return SimpleNamespace(Value=value)


def vector(x: float, y: float, z: float) -> Any:
    return SimpleNamespace(x=x, y=y, z=z)


class FakeObject:
    """Usinage simulé : propriétés par défaut (les cotes en quantités), ``Part``, ``Label`` et la
    trace des écritures."""

    def __init__(self, part: Any, **values: Any) -> None:
        self.__dict__["written"] = []
        merged = {**PROPERTY_DEFAULTS, **values}
        for name, value in merged.items():
            if name in LENGTH_PROPERTIES:
                value = quantity(value)
            self.__dict__[name] = value
        self.__dict__.update(
            {
                "PropertiesList": [*merged, "Part"],
                "Part": part,
                "Label": "Usinage",
                "Shape": None,
                "ExpressionEngine": [],  # (chemin, texte) des expressions posées
            }
        )

    def setExpression(self, path: str, text: str | None) -> None:  # pylint: disable=invalid-name
        """Pose ou retire (``None``) l'expression de ``path`` ; la trace garde l'appel."""
        self.__dict__["written"].append(f"setExpression:{path}")
        kept = [item for item in self.__dict__["ExpressionEngine"] if item[0].lstrip(".") != path]
        self.__dict__["ExpressionEngine"] = kept if text is None else [*kept, (path, text)]

    def __getattr__(self, name: str) -> Any:
        raise AttributeError(name)  # seulement pour typer l'accès aux propriétés

    def __setattr__(self, name: str, value: Any) -> None:
        self.__dict__["written"].append(name)
        self.__dict__[name] = value


def board(length: float = 600.0, width: float = 400.0, thickness: float = 18.0) -> Any:
    return SimpleNamespace(
        Label="P1",
        Length=quantity(length),
        Width=quantity(width),
        Thickness=quantity(thickness),
    )


@pytest.fixture
def workbench(monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    with simulated_freecad(monkeypatch) as report:
        # import_module : ``from paquet import module`` rendrait un module resté sur le paquet.
        machined_part, machined_plans, part_machining = (
            importlib.import_module(f"freecad.menuiserie.features.{name}")
            for name in ("machined_part", "machined_plans", "part_machining")
        )
        monkeypatch.setattr(part_machining.App, "Vector", vector, raising=False)
        yield SimpleNamespace(
            part_machining=part_machining,
            machined_plans=machined_plans,
            machined_part=machined_part,
            report=report,
        )


def machining(workbench: SimpleNamespace, part: Any, **values: Any) -> Any:
    """Usinage simulé reconnu comme tel (proxy de la bonne classe)."""
    obj = FakeObject(part, **values)
    obj.__dict__["Proxy"] = object.__new__(workbench.part_machining.PartMachining)
    return obj


# --- propriétés -------------------------------------------------------------------------------


def test_lecture_des_proprietes_en_valeurs_simples(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board(), ShapePoints=[vector(0, 0, 0), vector(10, 5, 2)])
    values = workbench.part_machining.read_values(obj)
    assert values["Diameter"] == 8.0
    assert type(values["Diameter"]) is float
    assert values["ShapePoints"] == [(0, 0, 0), (10, 5, 2)]
    assert values["Face"] == "Z+"


def test_propriete_absente_prend_sa_valeur_par_defaut(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board())
    obj.__dict__["PropertiesList"].remove("Diameter")
    del obj.__dict__["Diameter"]
    assert workbench.part_machining.read_values(obj)["Diameter"] == 8.0


def test_description_de_l_objet(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board(), Diameter=12.0, UReference="start", UOffset=40.0)
    description = workbench.part_machining.description_of_machining(obj)
    assert description == Drilling(u=Anchored(Anchor.START, 40.0), params=HoleParams(diameter=12.0))
    assert workbench.part_machining.is_drilling(obj)


def test_ecriture_seulement_de_ce_qui_change(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board())
    wanted = Drilling(u=Anchored(Anchor.START, 40.0), params=HoleParams(diameter=8.0))
    workbench.part_machining.write_values(obj, values_from_description(wanted))
    assert sorted(obj.__dict__["written"]) == ["UOffset", "UReference"]
    assert obj.UOffset == 40.0


def expressed(**values: Any) -> FakeObject:
    """Usinage dont ``UOffset`` est piloté par une part de sa brute."""
    obj = FakeObject(board(), UReference="start", UOffset=200.0, **values)
    obj.__dict__["ExpressionEngine"] = [(".UOffset", "P1.Length * 1 / 3")]
    return obj


def start_at(offset: float, diameter: float = 8.0) -> dict[str, Any]:
    wanted = Drilling(u=Anchored(Anchor.START, offset), params=HoleParams(diameter=diameter))
    return values_from_description(wanted)


def test_une_valeur_qui_change_retire_l_expression(workbench: SimpleNamespace) -> None:
    """Un nombre tapé ou tiré à la souris fixe la cote : l'expression (« 1/3 ») est retirée."""
    obj = expressed()
    workbench.part_machining.write_values(obj, start_at(120.0))
    assert obj.ExpressionEngine == [] and obj.UOffset == 120.0
    assert "setExpression:UOffset" in obj.__dict__["written"]


def test_une_valeur_inchangee_garde_l_expression(workbench: SimpleNamespace) -> None:
    obj = expressed()
    workbench.part_machining.write_values(obj, start_at(200.0))
    assert obj.ExpressionEngine == [(".UOffset", "P1.Length * 1 / 3")]
    assert "setExpression:UOffset" not in obj.__dict__["written"]


def test_un_ecart_d_arrondi_garde_l_expression(workbench: SimpleNamespace) -> None:
    obj = expressed()
    workbench.part_machining.write_values(obj, start_at(200.0000001))  # champ du panneau
    assert obj.ExpressionEngine == [(".UOffset", "P1.Length * 1 / 3")]


def test_une_autre_cote_changee_garde_l_expression(workbench: SimpleNamespace) -> None:
    obj = expressed()
    workbench.part_machining.write_values(obj, start_at(200.0, diameter=10.0))
    assert obj.ExpressionEngine == [(".UOffset", "P1.Length * 1 / 3")]
    assert obj.Diameter == 10.0


def test_ecriture_des_sommets_en_vecteurs(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board())
    points = (Vertex(0, 0), Vertex(60, 0, 5.0), Vertex(30, 40))
    cutout = Cutout(shape=ShapeKind.POINTS, params=ShapeParams(points=points))
    workbench.part_machining.write_values(obj, values_from_description(cutout))
    assert [(p.x, p.y, p.z) for p in obj.ShapePoints] == [(0, 0, 0), (60, 0, 5.0), (30, 40, 0)]
    assert workbench.part_machining.description_of_machining(obj).params.points == points


# --- forme vide, erreur sans blocage ----------------------------------------------------------


def test_solides_aux_cotes_de_la_piece(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board(thickness=22.0))
    (solid,) = workbench.part_machining.machining_solids(obj)
    assert solid.height > 22.0


def test_execute_ne_leve_pas_d_erreur_et_garde_une_forme_vide(
    workbench: SimpleNamespace,
) -> None:
    obj = FakeObject(board(), UReference="start", UOffset=5000.0)  # entièrement hors de la pièce
    workbench.part_machining.PartMachining.execute(object(), obj)
    assert obj.Shape is not None
    [message] = workbench.report
    assert "Usinage" in message and "ignoré" in message


def test_execute_d_un_usinage_possible_ne_dit_rien(workbench: SimpleNamespace) -> None:
    workbench.part_machining.PartMachining.execute(object(), FakeObject(board()))
    assert workbench.report == []


def test_usinage_sans_piece_est_signale_sans_erreur(workbench: SimpleNamespace) -> None:
    obj = FakeObject(None)
    workbench.part_machining.PartMachining.execute(object(), obj)
    assert len(workbench.report) == 1
    with pytest.raises(ValueError, match="sans pièce"):
        workbench.part_machining.machining_solids(obj)


def test_valeur_refusee_est_signalee_sans_erreur(workbench: SimpleNamespace) -> None:
    obj = FakeObject(board(), Diameter=500.0)
    workbench.part_machining.PartMachining.execute(object(), obj)
    assert len(workbench.report) == 1


def test_reconnaissance_de_l_objet(workbench: SimpleNamespace) -> None:
    assert workbench.part_machining.is_part_machining(machining(workbench, board()))
    assert not workbench.part_machining.is_part_machining(FakeObject(board()))
    assert workbench.part_machining.PartMachining.TYPE == "Menuiserie::PartMachining"
    assert workbench.part_machining.PartMachining.VERSION == 7


# --- pièce usinée : usinages ------------------------------------------------------------------


def machined(*items: Any) -> Any:
    return SimpleNamespace(Label="P1 (usinée)", Machinings=list(items), Joints=[], Finishes=[])


def test_les_solides_de_chaque_usinage_sont_retires_dans_l_ordre(
    workbench: SimpleNamespace,
) -> None:
    blank = board()
    first = machining(workbench, blank)
    second = machining(workbench, blank, UReference="start", UOffset=100.0)
    solids = workbench.machined_plans.part_machinings_of(machined(first, second), blank)
    assert len(solids) == 2
    assert solids[0].base.x != solids[1].base.x


def test_un_usinage_en_erreur_ne_bloque_pas_la_piece(workbench: SimpleNamespace) -> None:
    blank = board()
    broken = machining(workbench, blank, UReference="start", UOffset=5000.0)
    good = machining(workbench, blank)
    solids = workbench.machined_plans.part_machinings_of(machined(broken, good), blank)
    assert len(solids) == 1
    assert workbench.report == []  # c'est l'usinage qui se signale, pas la pièce usinée


def test_plafond_de_500_usinages(workbench: SimpleNamespace) -> None:
    # plafond testé par le compteur : 500 recalculs réels dans FreeCAD seraient trop lents
    blank = board()
    item = machining(workbench, blank)
    limit = workbench.machined_plans.MAX_MACHININGS
    assert limit == 500
    assert (
        len(workbench.machined_plans.part_machinings_of(machined(*[item] * limit), blank)) == limit
    )
    with pytest.raises(ValueError, match="500"):
        workbench.machined_plans.part_machinings_of(machined(*[item] * (limit + 1)), blank)


def test_un_objet_qui_n_est_pas_un_usinage_est_refuse(workbench: SimpleNamespace) -> None:
    blank = board()
    with pytest.raises(ValueError, match="n'est pas un usinage"):
        workbench.machined_plans.part_machinings_of(machined(FakeObject(blank)), blank)


def test_un_usinage_d_une_autre_piece_est_refuse(workbench: SimpleNamespace) -> None:
    blank, other = board(), board()
    other.Label = "P2"
    with pytest.raises(ValueError, match="ne correspond plus"):
        workbench.machined_plans.part_machinings_of(machined(machining(workbench, other)), blank)


def test_pas_d_usinage_pas_de_solide(workbench: SimpleNamespace) -> None:
    assert workbench.machined_plans.part_machinings_of(machined(), board()) == []


def test_une_piece_usinee_porte_un_outil_des_qu_elle_a_un_usinage(
    workbench: SimpleNamespace,
) -> None:
    module = workbench.machined_part
    assert not module.has_tools(machined())
    assert module.has_tools(machined(object()))
    assert module.has_tools(SimpleNamespace(Joints=[1], Finishes=[], Machinings=[]))
    assert module.removal_refusal(machined()) is None
    assert "usinages" in str(module.removal_refusal(machined(object())))


def test_version_3_de_la_piece_usinee(workbench: SimpleNamespace) -> None:
    schema = workbench.machined_part
    assert schema.MachinedPart.VERSION == 3
    names = [spec.name for spec in schema.PROPERTIES]
    assert names == ["Base", "Joints", "Finishes", "Machinings", "Version"]
    machinings = schema.PROPERTIES[3]
    assert machinings.type_id == "App::PropertyLinkList"
    assert machinings.mode == 1  # lecture seule


def test_schema_de_l_usinage_couvre_toutes_les_valeurs_par_defaut(
    workbench: SimpleNamespace,
) -> None:
    schema = importlib.import_module("freecad.menuiserie.features.part_machining_schema")

    names = [spec.name for spec in schema.PROPERTIES]
    assert len(names) == len(set(names))
    links = {slot.link_property for slot in Slot}
    extra = {"Part", "ReferenceCache", "Version", "ThroughParts", "ThroughCount", "Sketch"}
    assert set(names) == {*PROPERTY_DEFAULTS, *links, *extra}
    by_name = {spec.name: spec for spec in schema.PROPERTIES}
    assert by_name["Version"].default == 7
    fixed = by_name["FixedDimensions"]  # lot C-b : cotes fixées, lecture seule, groupe des usinages
    assert (fixed.type_id, fixed.group, fixed.mode) == ("App::PropertyStringList", "Usinage", 1)
    assert PROPERTY_DEFAULTS["FixedDimensions"] == []  # liste vide : toutes les cotes sont libres
    assert by_name["ThroughParts"].type_id == "App::PropertyLinkListGlobal"
    assert by_name["FootprintGap"].type_id == "App::PropertyDistance"
    assert by_name["FootprintGap"].default == 0.5
    assert {by_name[link].type_id for link in links} == {"App::PropertyLinkSubGlobal"}
    assert by_name["LengthGap"].type_id == "App::PropertyDistance"  # jeu signé
    assert by_name["Diameter"].type_id == "App::PropertyLength"
    assert by_name["UOffset"].type_id == "App::PropertyDistance"  # signé, expressions permises
    assert by_name["Part"].type_id == "App::PropertyLink"
    assert by_name["Family"].default == PROPERTY_DEFAULTS["Family"] == "hole"


def test_cle_du_cache_change_avec_les_usinages(workbench: SimpleNamespace) -> None:
    machined_cache = importlib.import_module("freecad.menuiserie.features.machined_cache")
    solids = importlib.import_module("freecad.menuiserie.features.solids")

    blank = SimpleNamespace(Length=quantity(600), Width=quantity(400), Thickness=quantity(18))
    drill = workbench.part_machining.machining_solids(FakeObject(board()))
    plain = machined_cache.machining_key(blank, [], [], solids.ExtraTools())
    drilled = machined_cache.machining_key(blank, [], [], solids.ExtraTools(machinings=drill))
    assert plain is not None and drilled is not None and plain != drilled
    assert machined_cache.machining_key(blank, [], []) == plain


# --- API --------------------------------------------------------------------------------------


def test_l_api_refuse_un_mauvais_type_avant_toute_ecriture(workbench: SimpleNamespace) -> None:
    del workbench
    api = importlib.import_module("freecad.menuiserie.api")

    with pytest.raises(TypeError, match="Drilling"):
        api.make_drilling(object(), Cutout())
    with pytest.raises(TypeError, match="Cutout"):
        api.make_cutout(object(), Drilling())


def test_l_api_expose_les_descriptions() -> None:
    with pytest.MonkeyPatch.context() as monkeypatch, simulated_freecad(monkeypatch):
        api = importlib.import_module("freecad.menuiserie.api")
        for name in (
            "make_drilling",
            "make_cutout",
            "set_machining",
            "remove_machining",
            "machinings_of",
            "Drilling",
            "Cutout",
            "Face",
            "Anchored",
            "system32",
        ):
            assert name in api.__all__
            assert hasattr(api, name)
        assert api.CutoutFamily.NOTCH is CutoutFamily.NOTCH
