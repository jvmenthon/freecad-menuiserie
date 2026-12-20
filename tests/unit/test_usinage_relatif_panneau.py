# SPDX-License-Identifier: LGPL-2.1-or-later
"""Saisie d'une part (« 1/3 », « 50 % ») dans le panneau « Percer » et « Découper » (lot C-a de
l'issue #317) : le filtre du champ ne prend que ce qui s'écrit comme une part, le panneau écrit
les valeurs puis pose l'expression, un refus rétablit le champ ; chaque pièce garde sa cote
relative quand la saisie ne la change pas."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import Mode, PartSize, default_values
from freecad.menuiserie.core.machining.relative import RelativePlan, RelativeRead, read_relative
from tests.unit.aides_freecad import SHAPE_STUBS, Qt, imported_with_stubs


class FakeQObject:
    """``QObject`` de remplacement : s'instancie sans Qt."""

    def __init__(self, parent: Any = None) -> None:
        self.parent = parent


class Keys(Qt):
    """Constantes Qt, plus les touches Entrée."""

    Key_Return, Key_Enter, FocusOut = "return", "enter", "focusout"


@pytest.fixture
def module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text  # traduction neutre
    stubs["PySide"].QtCore.QObject = FakeQObject
    stubs["PySide"].QtCore.Qt = Keys
    stubs["PySide"].QtCore.QEvent = Keys
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_relative", stubs) as m:
        yield m


class Line:
    """Ligne de saisie du champ : texte tapé et filtre posé."""

    def __init__(self, text: str) -> None:
        self.text_typed = text
        self.filters: list[Any] = []

    def text(self) -> str:
        return self.text_typed

    def installEventFilter(self, event_filter: Any) -> None:  # pylint: disable=invalid-name
        self.filters.append(event_filter)


def key_press(key: str) -> Any:
    return SimpleNamespace(type=lambda: Keys.KeyPress, key=lambda: key)


def test_entree_sur_une_part_est_envoyee_et_consommee(module: Any) -> None:
    sent: list[tuple[str, str]] = []
    line = Line("1/3")
    field = SimpleNamespace(findChild=lambda _kind: line)
    module.QtCore.QTimer.singleShot = lambda _ms, call: call()
    entry = module.RelativeInput(field, "UOffset", lambda prop, text: sent.append((prop, text)))
    assert line.filters == [entry]
    assert entry.eventFilter(line, key_press("return")) is True
    assert sent == [("UOffset", "1/3")]


@pytest.mark.parametrize("text", ["120", "12 cm", "abc", "=Part.Length/3", ""])
def test_une_longueur_ou_une_expression_suit_son_chemin(module: Any, text: str) -> None:
    sent: list[Any] = []
    line = Line(text)
    field = SimpleNamespace(findChild=lambda _kind: line)
    module.QtCore.QTimer.singleShot = lambda _ms, call: call()
    entry = module.RelativeInput(field, "UOffset", lambda *args: sent.append(args))
    assert entry.eventFilter(line, key_press("return")) is False
    assert sent == []


class Host:
    """Panneau simulé : usinages, formulaire, valeurs écrites et rechargements."""

    def __init__(self, machining: Any, values: dict[str, Any]) -> None:
        self.machining = machining
        self.view = SimpleNamespace(
            values=lambda: dict(values),
            show_message=lambda text: self.messages.append(text),
            show_positions=lambda: self.messages.append("positions"),
        )
        self.messages: list[str] = []
        self.applied: list[dict[str, Any]] = []
        self.reloads = 0
        self.refuse = ""

    def machinings(self) -> list[Any]:
        return [self.machining]

    def apply_values(self, values: dict[str, Any]) -> None:
        if self.refuse:
            raise ValueError(self.refuse)
        self.applied.append(values)

    def reload_values(self) -> None:
        self.reloads += 1


@pytest.fixture
def support(module: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Support relié à un usinage simulé ; l'API enregistre les expressions posées."""
    machining = SimpleNamespace(Part=SimpleNamespace(Name="Part003"))
    host = Host(machining, default_values(Mode.CUT))
    posed: list[Any] = []
    monkeypatch.setattr(module, "part_size", lambda _part: PartSize(600.0, 400.0, 18.0))
    monkeypatch.setattr(module, "refuse_referenced", lambda _obj, _prop: None)
    monkeypatch.setattr(
        module.api, "apply_machining_relative", lambda obj, plan, **_kw: posed.append((obj, plan))
    )
    monkeypatch.setattr(
        module.api, "clear_machining_relative", lambda obj, prop, **_kw: posed.append((obj, prop))
    )
    monkeypatch.setattr(module.api, "machining_relative", lambda _obj, _prop: None)
    return SimpleNamespace(support=module.RelativeSupport(host), host=host, posed=posed)


def test_une_part_tapee_ecrit_les_valeurs_puis_pose_l_expression(support: Any) -> None:
    support.support.typed("UOffset", "1/3")
    (values,) = support.host.applied
    assert values["UOffset"] == 200.0 and values["UReference"] == "start"
    ((_obj, plan),) = support.posed
    assert isinstance(plan, RelativePlan) and plan.prop == "UOffset" and plan.dimension == "Length"
    assert support.host.reloads == 1 and support.host.messages == []


@pytest.mark.parametrize("text", ["1/0", "1/101", "150 %", "-5 %"])
def test_une_part_refusee_retablit_le_champ_et_dit_pourquoi(support: Any, text: str) -> None:
    support.support.typed("UOffset", text)
    assert support.posed == [] and support.host.applied == []
    assert support.host.reloads == 1 and support.host.messages and support.host.messages[0]


@pytest.mark.parametrize("prop", ["Diameter", "Depth", "ShapeRotation", "CountersinkAngle"])
def test_refus_du_diametre_de_la_profondeur_et_de_l_angle(support: Any, prop: str) -> None:
    support.support.typed(prop, "1/3")
    assert support.posed == [] and "pourcentage" in support.host.messages[0]


def test_un_refus_du_document_ne_pose_rien(support: Any) -> None:
    support.host.refuse = "Valeur refusée par le document."
    support.support.typed("UOffset", "1/3")
    assert support.posed == [] and support.host.messages == ["Valeur refusée par le document."]
    assert support.host.reloads == 1


def test_une_part_tapee_dans_une_position_passe_par_la_vue_3d(support: Any) -> None:
    """Une position suit le chemin de l'étiquette (``PanelPosition``) ; le champ est rétabli."""
    taken: list[tuple[int, str]] = []

    def take(axis: int, text: str) -> bool:
        taken.append((axis, text))
        return True

    support.support.position = SimpleNamespace(text=take)
    support.support.typed("VOffset", "1/3")
    assert taken == [(1, "1/3")] and support.posed == [] and support.host.applied == []
    assert support.host.messages == ["positions"]
    support.support.typed("ShapeLength", "1/3")  # une taille garde le chemin du panneau
    assert taken == [(1, "1/3")] and support.posed


def test_la_vue_3d_ne_prend_pas_la_saisie_d_une_position_sans_forme(support: Any) -> None:
    support.support.position = SimpleNamespace(text=lambda _axis, _text: None)
    support.support.typed("UOffset", "1/3")
    assert support.posed and support.host.applied  # chemin d'avant : valeurs puis expression


def test_un_texte_qui_n_est_pas_une_part_est_ignore(support: Any) -> None:
    support.support.typed("UOffset", "120")
    assert support.posed == [] and support.host.applied == [] and support.host.messages == []


def test_les_liens_de_la_vue_3d(support: Any, monkeypatch: pytest.MonkeyPatch, module: Any) -> None:
    read = RelativeRead(read_relative("1/3") or pytest.fail("lecture"), "Length")
    monkeypatch.setattr(module.api, "machining_relative", lambda _obj, prop: read)
    assert support.support.hooks.read("UOffset") is read
    captions = support.support.captions()
    assert set(captions) == {"UOffset", "VOffset", "ShapeLength", "ShapeWidth"}
    assert captions["UOffset"].startswith("= 1/3 ")
    support.support.hooks.write("UOffset", None)  # un nombre tapé : l'expression est retirée
    assert support.posed == [(support.host.machining, "UOffset")]


@pytest.fixture
def writing() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_write", stubs) as m:
        yield m


def test_chaque_piece_garde_sa_cote_relative_si_la_saisie_ne_la_change_pas(
    writing: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le formulaire montre la valeur de la première pièce (200) ; sur la seconde, plus longue,
    la part vaut 300 : écrire 200 retirerait son expression."""
    other = SimpleNamespace(name="deuxième pièce")
    monkeypatch.setattr(writing, "expressions_of", lambda _obj: {"UOffset": "P2.Length * 1 / 3"})
    monkeypatch.setattr(writing, "read_values", lambda _obj: {"UOffset": 300.0})
    values = {"UOffset": 200.0, "Depth": 5.0}
    own = writing._own_values(other, values, {"UOffset": 200.0, "Depth": 0.0})  # pylint: disable=W0212
    assert own == {"UOffset": 300.0, "Depth": 5.0}


def test_une_cote_changee_par_la_saisie_est_ecrite_sur_toutes_les_pieces(
    writing: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = SimpleNamespace(name="deuxième pièce")
    monkeypatch.setattr(writing, "expressions_of", lambda _obj: {"UOffset": "P2.Length * 1 / 3"})
    monkeypatch.setattr(writing, "read_values", lambda _obj: {"UOffset": 300.0})
    own = writing._own_values(other, {"UOffset": 120.0}, {"UOffset": 200.0})  # pylint: disable=W0212
    assert own == {"UOffset": 120.0}


def test_sans_expression_les_valeurs_sont_celles_du_formulaire(
    writing: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(writing, "expressions_of", lambda _obj: {})
    values = {"UOffset": 200.0}
    assert writing._own_values(SimpleNamespace(), values, {}) is values  # pylint: disable=W0212
