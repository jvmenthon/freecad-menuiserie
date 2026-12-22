# SPDX-License-Identifier: LGPL-2.1-or-later
"""Champs de position du panneau « Percer » et « Découper » (retour de jv du 2026-12-20, 21 h 13,
issue #317) : ils montrent les cotes des étiquettes mais le formulaire garde le décalage
enregistré ; une saisie ou un choix de référence est confié à la vue 3D, ou lu tel quel s'il n'y a
pas de forme."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import Anchor
from tests.unit.aides_freecad import SHAPE_STUBS, imported_with_stubs


class Doublure:
    """Widget simulé : toute méthode inconnue est un ``MagicMock``."""

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        found = MagicMock(name=name)
        setattr(self, name, found)
        return found


class Champ(Doublure):
    """Champ de cote simulé : ``rawValue`` se lit comme il s'écrit."""

    def __init__(self) -> None:
        self.stored: dict[str, Any] = {"rawValue": 0.0}

    def property(self, name: str) -> Any:
        return self.stored[name]

    def setProperty(self, name: str, value: Any) -> None:  # pylint: disable=invalid-name
        self.stored[name] = value


class Liste(Doublure):
    """Liste de références simulée : valeur choisie."""

    SizeAdjustPolicy = MagicMock()

    def __init__(self, *_parents: Any) -> None:
        self.data = "center"

    def currentData(self) -> str:  # pylint: disable=invalid-name
        return self.data

    def findData(self, value: str) -> int:  # pylint: disable=invalid-name
        return 0 if value == self.data else 1

    def setCurrentIndex(self, _index: int) -> None:  # pylint: disable=invalid-name
        return None


class Source:
    """Vue 3D simulée : montre une cote d'étiquette et note les saisies."""

    def __init__(self, handled: bool = True) -> None:
        self.handled = handled
        self.calls: list[tuple[Any, ...]] = []

    def shown(self, values: dict[str, Any]) -> dict[str, float]:
        return {"UOffset": values["UOffset"] - 50.0} if self.handled else {}

    def value(self, axis: int, value: float) -> bool | None:
        self.calls.append(("value", axis, value))
        return True

    def reference(self, axis: int, reference: Anchor) -> bool | None:
        self.calls.append(("reference", axis, reference))
        return True


@pytest.fixture
def module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text
    stubs["FreeCADGui"].UiLoader.return_value.createWidget.side_effect = lambda *_a: Champ()
    stubs["PySide"].QtGui.QComboBox = Liste
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_position", stubs) as m:
        yield m


def valeurs() -> dict[str, Any]:
    return {
        "Face": "Z+",
        "UReference": "center",
        "UOffset": 220.0,
        "VReference": "center",
        "VOffset": 10.0,
    }


def boite(module: Any, source: Source | None) -> tuple[Any, list[str]]:
    changes: list[str] = []
    box = module.PositionBox(lambda: changes.append("changed"))
    box.source = source
    box.refresh = lambda: changes.append("refresh")
    box.write(valeurs())
    return box, changes


def test_le_champ_montre_la_cote_de_l_etiquette_et_le_formulaire_garde_le_decalage(
    module: Any,
) -> None:
    box, _ = boite(module, Source())
    assert box.rows["U"][2].property("rawValue") == 170.0  # ce que montre l'étiquette
    assert box.read()["UOffset"] == 220.0  # ce que l'usinage enregistre
    assert box.read()["VOffset"] == 10.0  # axe sans cote d'étiquette : le champ lui-même


def test_sans_forme_le_champ_reste_le_decalage(module: Any) -> None:
    box, changes = boite(module, None)
    assert box.rows["U"][2].property("rawValue") == 220.0
    box.rows["U"][2].setProperty("rawValue", 300.0)
    box._typed("U")  # pylint: disable=protected-access
    assert changes == ["changed"] and box.read()["UOffset"] == 300.0


def test_une_saisie_est_confiee_a_la_vue_puis_le_champ_est_remis(module: Any) -> None:
    source = Source()
    box, changes = boite(module, source)
    box.rows["U"][2].setProperty("rawValue", 30.0)
    box._typed("U")  # pylint: disable=protected-access
    assert source.calls == [("value", 0, 30.0)] and changes == ["refresh"]
    assert box.read()["UOffset"] == 220.0  # la vue écrit les valeurs ; rien n'est lu du champ


def test_ecrire_les_champs_ne_declenche_aucune_saisie(module: Any) -> None:
    source = Source()
    box, changes = boite(module, source)
    box.write(valeurs())
    assert source.calls == [] and changes == []


def test_un_choix_de_reference_est_confie_a_la_vue(module: Any) -> None:
    source = Source()
    box, changes = boite(module, source)
    box.rows["U"][1].data = "end"
    box._chosen("U")  # pylint: disable=protected-access
    assert source.calls == [("reference", 0, Anchor.END)] and changes == ["refresh"]


def test_une_position_qui_suit_une_autre_piece_garde_son_decalage(module: Any) -> None:
    box, _ = boite(module, Source())
    box.write(valeurs(), [module.Slot("U")])
    assert box.rows["U"][2].property("rawValue") == 220.0 and box.read()["UOffset"] == 220.0
