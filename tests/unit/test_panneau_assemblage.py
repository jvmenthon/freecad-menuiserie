# SPDX-License-Identifier: LGPL-2.1-or-later
"""Panneau de tâche des assemblages (J3e) vérifié sans FreeCAD, par analyse statique.

Critère E1 : formulaire construit d'après la description des paramètres de chaque type
(libellé traduisible, case « Auto » pour les paramètres « 0 = automatique » dont la valeur
effective existe dans le résultat de ``resolve``) ; E7 : textes traduisibles ; commandes qui
ouvrent le panneau ; socle commun aux deux panneaux.
"""

from __future__ import annotations

import ast
import re
import string
from dataclasses import fields
from pathlib import Path

import pytest

from freecad.menuiserie.core.joints._profile import ProfileValues
from freecad.menuiserie.core.joints.dovetail import DovetailParams, DovetailValues
from freecad.menuiserie.core.joints.dowels import DowelParams, DowelValues
from freecad.menuiserie.core.joints.feet import FootParams, FootValues
from freecad.menuiserie.core.joints.half_lap import HalfLapParams, HalfLapValues
from freecad.menuiserie.core.joints.miter import MiterParams, MiterValues
from freecad.menuiserie.core.joints.mortise_tenon import MortiseTenonParams
from freecad.menuiserie.core.joints.rabbet import RabbetParams, RabbetValues
from freecad.menuiserie.core.joints.shelf_pins import ShelfPinsParams, ShelfPinsValues
from freecad.menuiserie.core.joints.slides import SlideParams, SlideValues
from freecad.menuiserie.core.joints.slots import SlotParams, SlotValues
from freecad.menuiserie.core.joints.tongue_groove import TongueGrooveParams
from tests.unit.aides import ROOT, imported_modules

PACKAGE = ROOT / "freecad" / "menuiserie"
FEATURES = PACKAGE / "features" / "joints"
PANELS = PACKAGE / "gui" / "task_panels"
# Fichier du type -> (paramètres de core, valeurs effectives de resolve).
TYPES = {
    "mortise_tenon.py": (MortiseTenonParams, ProfileValues),
    "tongue_groove.py": (TongueGrooveParams, ProfileValues),
    "rabbet.py": (RabbetParams, RabbetValues),
    "dowels.py": (DowelParams, DowelValues),
    "slots.py": (SlotParams, SlotValues),
    "half_lap.py": (HalfLapParams, HalfLapValues),
    "dovetail.py": (DovetailParams, DovetailValues),
    "miter.py": (MiterParams, MiterValues),
    "feet.py": (FootParams, FootValues),
    "shelf_pins.py": (ShelfPinsParams, ShelfPinsValues),
    "slides.py": (SlideParams, SlideValues),
}
# Champs de paramètres calculés d'après le document, sans champ ni libellé dans le panneau
# (voisines du perçage LR32, ADR 0033 ; ``Neighbors`` est un lien, pas une cote).
WITHOUT_FIELD = {"shelf_pins.py": {"neighbors", "guest_neighbors"}}
# Types dont les cotes « Auto » valent 0 par défaut ; les pieds, taquets et coulisses ont une
# valeur du commerce par défaut (M10, Ø 5 x 12...) et acceptent 0 pour la valeur automatique.
AUTO_IS_DEFAULT = {"mortise_tenon.py", "tongue_groove.py", "rabbet.py", "dowels.py", "slots.py"} | {
    "half_lap.py",
    "dovetail.py",
    "miter.py",
}


def property_specs(path: Path) -> list[dict[str, ast.expr]]:
    """Arguments (positionnels nommés et mots-clés) de chaque ``PropertySpec(...)``."""
    names = ("name", "type_id", "group", "tooltip")
    specs = _specs_in(path, names)
    if "OBLIQUE_REFERENCE_SPEC" in path.read_text(encoding="utf-8"):  # spec commune (base.py)
        specs += [
            spec
            for spec in _specs_in(FEATURES / "base.py", names)
            if ast.literal_eval(spec["name"]) == "ObliqueReference"
        ]
    return specs


def _specs_in(path: Path, names: tuple[str, ...]) -> list[dict[str, ast.expr]]:
    specs = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "PropertySpec":
            arguments = dict(zip(names, node.args, strict=False))
            arguments |= {kw.arg: kw.value for kw in node.keywords if kw.arg}
            specs.append(arguments)
    return specs


def snake(name: str) -> str:
    """``TenonThickness`` -> ``tenon_thickness`` (inverse de ``property_name``)."""
    return re.sub(r"(?<!^)([A-Z])", r"_\1", name).lower()


@pytest.mark.parametrize("module", list(TYPES))
def test_chaque_parametre_a_un_libelle_traduisible(module: str) -> None:
    skipped = WITHOUT_FIELD.get(module, set())
    params_type, _values = TYPES[module]
    specs = [
        spec
        for spec in property_specs(FEATURES / module)
        if snake(ast.literal_eval(spec["name"])) not in skipped
    ]
    assert {snake(ast.literal_eval(s["name"])) for s in specs} == {
        f.name for f in fields(params_type)
    } - skipped
    labels = []
    for spec in specs:
        label = spec.get("label")
        assert isinstance(label, ast.Call), ast.literal_eval(spec["name"])
        assert getattr(label.func, "id", "") == "QT_TRANSLATE_NOOP"
        context, text = (ast.literal_eval(arg) for arg in label.args)
        assert context == "Menuiserie"
        labels.append(text)
    assert len(set(labels)) == len(labels)


@pytest.mark.parametrize("module", list(TYPES))
def test_case_auto_pour_les_cotes_automatiques(module: str) -> None:
    """« Auto » : paramètre à 0 par défaut dont la valeur effective est rendue par ``resolve``."""
    params_type, values_type = TYPES[module]
    defaults = {f.name: f.default for f in fields(params_type)}
    value_names = {f.name for f in fields(values_type)}
    for spec in property_specs(FEATURES / module):
        if "resolved" not in spec:
            continue
        resolved = ast.literal_eval(spec["resolved"])
        assert resolved in value_names
        name = snake(ast.literal_eval(spec["name"]))
        if module in AUTO_IS_DEFAULT:
            assert defaults[name] == 0
        else:  # valeur du commerce par défaut ; zéro reste permis : « Auto »
            assert getattr(params_type(**{name: 0}), name) == 0


def test_cotes_automatiques_attendues() -> None:
    """Paramètres « 0 = automatique » des spécifications (J3 § 4.3.3, J4 § 4.8.3 et 4.8.4)."""
    automatic = {
        (module, ast.literal_eval(spec["name"]))
        for module in TYPES
        for spec in property_specs(FEATURES / module)
        if "resolved" in spec
    }
    assert automatic == {
        ("mortise_tenon.py", "TenonThickness"),
        ("mortise_tenon.py", "TenonWidth"),
        ("mortise_tenon.py", "TenonLength"),
        ("tongue_groove.py", "TongueThickness"),
        ("dowels.py", "Diameter"),
        ("dowels.py", "DowelLength"),
        ("dowels.py", "HostDepth"),
        ("dowels.py", "EdgeDistance"),
        ("slots.py", "Thickness"),
        ("slots.py", "Along"),
        ("slots.py", "TotalDepth"),
        ("slots.py", "EdgeDistance"),
        ("half_lap.py", "Depth"),
        ("dovetail.py", "TailCount"),
        ("dovetail.py", "PinWidth"),
        ("dovetail.py", "Angle"),
        ("rabbet.py", "Depth"),
        ("feet.py", "StemDiameter"),
        ("feet.py", "BaseDiameter"),
        ("feet.py", "Height"),
        ("feet.py", "HoleDepth"),
        ("feet.py", "Columns"),
        ("feet.py", "Rows"),
        ("feet.py", "EdgeDistance"),
        ("shelf_pins.py", "HoleDiameter"),
        ("shelf_pins.py", "HoleDepth"),
        ("shelf_pins.py", "EdgeDistance"),
        ("shelf_pins.py", "EndMargin"),
        ("shelf_pins.py", "Rows"),
        ("shelf_pins.py", "PinRow"),
        ("shelf_pins.py", "ZoneHeight"),
        ("slides.py", "Length"),
        ("slides.py", "HoleCount"),
    }


def test_panneau_sans_formulaire_ui_par_type() -> None:
    assert sorted(p.name for p in PANELS.glob("*.ui")) == ["wood_part.ui"]


def test_les_commandes_ouvrent_le_panneau() -> None:
    modules = imported_modules(PACKAGE / "gui" / "commands" / "joints.py")
    assert "freecad.menuiserie.gui.task_panels.joint" in modules


@pytest.mark.parametrize(
    ("panel", "base", "overridden"),
    [
        ("wood_part.py", "ObjectTaskPanel", {"accept"}),  # refus d'une épaisseur (ADR 0019)
        ("joint.py", "ObjectTaskPanel", {"accept"}),  # refus d'un assemblage en erreur
        ("furniture.py", "ObjectTaskPanel", {"accept"}),  # refus d'une cote cassante
        ("carcass.py", "TransactionTaskPanel", {"accept"}),  # issue #40
    ],
)
def test_socle_commun_des_panneaux(panel: str, base: str, overridden: set[str]) -> None:
    """Transactions, fermeture forcée et surveillance du document : ``base.py`` ; l'ensemble,
    le caisson et la pièce de bois ne gardent que leur refus de « OK »."""
    tree = ast.parse((PANELS / panel).read_text(encoding="utf-8"))
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name.endswith("Panel")]
    assert [getattr(b, "id", "") for c in classes for b in c.bases] == [base]
    defined = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    lifecycle = {"close_transaction", "watch_document", "accept", "reject", "_finish"}
    assert defined & lifecycle == overridden


def test_champ_d_angle_borne_comme_core() -> None:
    """D6 de J4 : le champ d'angle (degrés) prend sa borne haute dans ``core`` (0 par « Auto »)."""
    path = PANELS / "joint_fields.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported = {
        (node.module, alias.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert {("freecad.menuiserie.core.joints", n) for n in ("MAX_ANGLE_DEG",)} <= imported
    assert "angle_range(self.spec)" in path.read_text(encoding="utf-8")


def test_resume_des_angles_de_l_onglet() -> None:
    """A5 de J4 : aucun champ ; le panneau affiche les angles par le gabarit ``SUMMARY``, rempli
    avec les valeurs effectives de ``resolve``."""
    assert property_specs(FEATURES / "miter.py") == []
    tree = ast.parse((FEATURES / "miter.py").read_text(encoding="utf-8"))
    summary = next(
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "SUMMARY"
    )
    assert isinstance(summary, ast.Call)
    context, text = (ast.literal_eval(arg) for arg in summary.args)
    assert context == "Menuiserie"
    placeholders = {name for _, name, _, _ in string.Formatter().parse(text) if name}
    assert placeholders == {"host_angle", "guest_angle"} <= {f.name for f in fields(MiterValues)}
