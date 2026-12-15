# SPDX-License-Identifier: LGPL-2.1-or-later
"""Charnières : corrections de la revue #250 (porte petite, référence périmée ou trop longue)."""

from __future__ import annotations

import types
from typing import Any

import pytest

from freecad.menuiserie.core.geometry import JointError
from freecad.menuiserie.core.hardware import (
    MAX_TEXT_LENGTH,
    load_catalog,
    params_match,
    printable_reference,
)
from freecad.menuiserie.core.joints import JointKind, strategy_for
from freecad.menuiserie.core.joints.hinges import HingeParams
from tests.unit.aides_freecad import simulated_freecad
from tests.unit.test_charnieres import door, side

HINGE = strategy_for(JointKind.HINGE)
REFERENCE = "charniere-cuvette-35-recouvrement-total"


def builtin_item() -> Any:
    from freecad.menuiserie import DATA_DIR

    catalog, _issues = load_catalog(DATA_DIR / "quincaillerie.json", [])
    return catalog.get(REFERENCE)


def test_porte_trop_petite_pour_le_nombre_automatique() -> None:
    with pytest.raises(JointError, match="Porte trop petite") as refused:
        HINGE.resolve(side(150.0), door(150.0), HingeParams())
    assert "150" in str(refused.value) and "200" in str(refused.value)


def test_nombre_donne_sur_une_petite_porte_garde_le_message_des_angles() -> None:
    with pytest.raises(JointError, match="des angles"):
        HINGE.resolve(side(150.0), door(150.0), HingeParams(count=2))


def test_cotes_de_la_reference_respectees_ou_non() -> None:
    item = builtin_item()
    assert params_match(item, JointKind.HINGE, {"cup_diameter": 35.0, "cup_depth": 13.0})
    assert not params_match(item, JointKind.HINGE, {"cup_diameter": 35.0, "cup_depth": 12.0})
    assert not params_match(item, JointKind.HINGE, {"edge_distance": 6.0})
    assert params_match(item, JointKind.HINGE, {})


def test_reference_inconnue_nettoyee_et_bornee() -> None:
    text = "  ab\x00c\x1b‮d" + "x" * 500 + "  "
    clean = printable_reference(text)
    assert clean.startswith("abc") and len(clean) == MAX_TEXT_LENGTH
    assert printable_reference("ref\n1") == "ref1"
    assert printable_reference("charniere-cuvette-35") == "charniere-cuvette-35"


def fake_joint(**values: Any) -> Any:
    document = types.SimpleNamespace(Transacting=False)
    return types.SimpleNamespace(
        State=[],
        Document=document,
        HardwareReference=REFERENCE,
        CupDiameter=35.0,
        CupDepth=13.0,
        EdgeDistance=5.0,
        ScrewPitch=32.0,
        EndDistance=100.0,
        **values,
    )


def drop(monkeypatch: pytest.MonkeyPatch, joint: Any, prop: str) -> None:
    with simulated_freecad(monkeypatch):
        from freecad.menuiserie.features.joints import hardware_reference as module

        monkeypatch.setattr(
            module, "get_catalog", lambda: types.SimpleNamespace(find=lambda _id: builtin_item())
        )
        module.drop_outdated_reference(
            joint, prop, JointKind.HINGE, lambda name: "".join(w.title() for w in name.split("_"))
        )


@pytest.mark.parametrize(
    ("prop", "value"), [("CupDiameter", 30.0), ("CupDepth", 11.5), ("EdgeDistance", 4.0)]
)
def test_une_cote_de_la_reference_changee_efface_la_reference(
    monkeypatch: pytest.MonkeyPatch, prop: str, value: float
) -> None:
    joint = fake_joint()
    setattr(joint, prop, value)
    drop(monkeypatch, joint, prop)
    assert joint.HardwareReference == ""


@pytest.mark.parametrize(
    ("prop", "value"), [("EndDistance", 80.0), ("CupDepth", 13.0), ("HardwareReference", "")]
)
def test_autre_cote_ou_valeur_inchangee_garde_la_reference(
    monkeypatch: pytest.MonkeyPatch, prop: str, value: object
) -> None:
    joint = fake_joint()
    setattr(joint, prop, value)
    drop(monkeypatch, joint, prop)
    assert joint.HardwareReference == (REFERENCE if prop != "HardwareReference" else "")
