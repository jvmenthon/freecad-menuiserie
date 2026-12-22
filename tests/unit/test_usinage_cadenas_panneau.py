# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cadenas du panneau « Percer » et « Découper » et expression de la taille calculée (maquette C de
jv, règle « jamais surcontraint », issue #317) : cadenas fermé (libérer) ou ouvert (fixer à sa
valeur), taille calculée non modifiable, expression posée ou retirée sur chaque pièce."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import DimKey
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY, Constraint
from freecad.menuiserie.core.machining.relative import SizeExpression
from tests.unit.aides_freecad import SHAPE_STUBS, imported_with_stubs


def stubs() -> dict[str, Any]:
    found: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    found["FreeCAD"].Qt.translate = lambda _context, text: text
    return found


@pytest.fixture
def widgets() -> Iterator[Any]:
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_widgets", stubs()) as m:
        yield m


@pytest.fixture
def relative() -> Iterator[Any]:
    with imported_with_stubs("freecad.menuiserie.gui.task_panels.machining_relative", stubs()) as m:
        yield m


@pytest.fixture
def constraint() -> Iterator[Any]:
    with imported_with_stubs(
        "freecad.menuiserie.gui.task_panels.machining_constraint", stubs()
    ) as m:
        yield m


class Callbacks:
    """Rappels du panneau : cotes libérées et fixées."""

    def __init__(self) -> None:
        self.released: list[str] = []
        self.fixed: list[str] = []

    def release(self, prop: str) -> None:
        self.released.append(prop)

    def fix(self, prop: str) -> None:
        self.fixed.append(prop)


# --- le bouton cadenas ------------------------------------------------------------------------


def test_cadenas_ferme_libere_la_cote(widgets: Any) -> None:
    calls = Callbacks()
    lock = widgets.LockButton("UOffset", calls.release, calls.fix)
    lock.show(True, False)
    lock.widget.setVisible.assert_called_with(True)
    lock.widget.setToolTip.assert_called_with("Cote fixée : cliquer pour la libérer")
    lock._clicked()  # pylint: disable=protected-access
    assert calls.released == ["UOffset"] and calls.fixed == []


def test_cadenas_ouvert_fixe_la_cote_a_sa_valeur(widgets: Any) -> None:
    calls = Callbacks()
    lock = widgets.LockButton("ShapeWidth", calls.release, calls.fix)
    lock.show(False, True)
    lock.widget.setVisible.assert_called_with(True)
    lock.widget.setToolTip.assert_called_with("Cote libre : cliquer pour la fixer à sa valeur")
    lock._clicked()  # pylint: disable=protected-access
    assert calls.fixed == ["ShapeWidth"] and calls.released == []


def test_cote_calculee_cadenas_ferme_inactif_avec_infobulle(widgets: Any) -> None:
    calls = Callbacks()
    lock = widgets.LockButton("ShapeLength", calls.release, calls.fix)
    lock.show(False, False, tip="Cote calculée : 450 mm")
    lock.widget.setVisible.assert_called_with(True)
    lock.widget.setEnabled.assert_called_with(False)
    lock.widget.setToolTip.assert_called_with("Cote calculée : 450 mm")
    lock._clicked()  # pylint: disable=protected-access
    assert calls.released == [] and calls.fixed == []
    lock.show(False, True)  # une autre cote libérée : de nouveau libre
    lock.widget.setEnabled.assert_called_with(True)
    lock._clicked()  # pylint: disable=protected-access
    assert calls.fixed == ["ShapeLength"]


def test_cote_sans_etat_ou_masquee_sans_cadenas(widgets: Any) -> None:
    lock = widgets.LockButton("ShapeLength", Callbacks().release, Callbacks().fix)
    lock.show(False, False)  # ne compte pas : pas de cadenas
    lock.widget.setVisible.assert_called_with(False)
    lock.show(True, False, False)  # champ masqué
    lock.widget.setVisible.assert_called_with(False)


def test_cadenas_sans_rappel_ne_fait_rien(widgets: Any) -> None:
    lock = widgets.LockButton("UOffset")
    lock.show(False, True)
    lock._clicked()  # pylint: disable=protected-access


# --- expression de la taille calculée sur chaque pièce ----------------------------------------


class Host:
    def __init__(self, count: int = 2) -> None:
        self.pieces = [SimpleNamespace(Name=f"Machining{i}") for i in range(count)]
        self.view = SimpleNamespace(show_message=lambda text: self.messages.append(text))
        self.messages: list[str] = []
        self.reloads = 0

    def machinings(self) -> list[Any]:
        return self.pieces

    def reload_values(self) -> None:
        self.reloads += 1


def test_expression_posee_sur_chaque_piece(relative: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    host, posed = Host(), []
    monkeypatch.setattr(
        relative.api,
        "set_machining_size_expression",
        lambda obj, e, **kw: posed.append((obj, e, kw)),
    )
    expression = SizeExpression("ShapeLength", "Length", "UOffset", 50.0)
    support = relative.RelativeSupport(host)
    support.hooks.write_size(expression, "ShapeLength")
    assert [(obj.Name, e) for obj, e, _kw in posed] == [
        ("Machining0", expression),
        ("Machining1", expression),
    ]
    assert all(kw == {"transaction": False} for _obj, _e, kw in posed)  # transaction du panneau
    assert host.reloads == 1 and host.messages == []


def test_expression_retiree_de_chaque_piece(relative: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    host, cleared = Host(), []
    monkeypatch.setattr(
        relative.api,
        "clear_machining_size_expression",
        lambda obj, prop, **_kw: cleared.append((obj.Name, prop)),
    )
    relative.RelativeSupport(host).hooks.write_size(None, "ShapeWidth")
    assert cleared == [("Machining0", "ShapeWidth"), ("Machining1", "ShapeWidth")]
    assert host.reloads == 1


def test_refus_du_document_affiche(relative: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    host = Host(1)

    def refuse(*_args: Any, **_kw: Any) -> None:
        raise ValueError("Usinage sans pièce")

    monkeypatch.setattr(relative.api, "set_machining_size_expression", refuse)
    expression = SizeExpression("ShapeLength", "Length", "UOffset", 50.0)
    relative.RelativeSupport(host).hooks.write_size(expression, "ShapeLength")
    assert host.messages == ["Usinage sans pièce"] and host.reloads == 1


# --- état et cadenas du panneau ---------------------------------------------------------------


class Editor:
    """Contrôleur de la forme simulé : état du document et libération par la vue 3D."""

    def __init__(self, fixed: tuple[str, ...]) -> None:
        self.state = Constraint((), fixed)
        self.values: dict[str, Any] = {}
        self.message = "Refusé par la vue"
        self.released: list[DimKey] = []
        self.ok = True

    def constraint(self) -> Constraint:
        return self.state

    def release_dimension(self, key: DimKey) -> bool:
        self.released.append(key)
        return self.ok


class PanelHost:
    def __init__(self, values: dict[str, Any]) -> None:
        self.applied: list[dict[str, Any]] = []
        self.refuse = ""
        self.reloads = 0
        self.form = MagicMock()
        self.view = SimpleNamespace(values=lambda: dict(values))

    def machinings(self) -> list[Any]:
        return [SimpleNamespace(Name="M")]

    def apply_values(self, values: dict[str, Any]) -> None:
        if self.refuse:
            raise ValueError(self.refuse)
        self.applied.append(values)

    def reload_values(self) -> None:
        self.reloads += 1


def support_of(constraint: Any, host: PanelHost, editor: Editor | None) -> Any:
    found = constraint.ConstraintSupport(host)
    if editor is not None:
        found._shape = SimpleNamespace(editor=editor)  # pylint: disable=protected-access
    return found


def test_cadenas_ouvert_du_panneau_ajoute_la_cote_aux_fixees(constraint: Any) -> None:
    host = PanelHost({"UOffset": 200.0, FIXED_PROPERTY: ["ShapeLength"]})
    found = support_of(constraint, host, None)
    assert found.fix("UOffset") == ""
    (values,) = host.applied
    assert values[FIXED_PROPERTY] == ["ShapeLength", "UOffset"] and values["UOffset"] == 200.0


def test_cadenas_ouvert_refuse_par_le_document(constraint: Any) -> None:
    host = PanelHost({FIXED_PROPERTY: []})
    host.refuse = "Valeur refusée"
    found = support_of(constraint, host, None)
    assert found.fix("UOffset") == "Valeur refusée"


def test_liberer_le_debut_de_deux_cotes_fixees_passe_par_la_vue(constraint: Any) -> None:
    host, editor = PanelHost({}), Editor(("UOffset", "UOpposite"))
    found = support_of(constraint, host, editor)
    assert found.release("UOffset") == "" and editor.released == [DimKey.LEFT]
    editor.ok = False
    editor.state = Constraint((), ("VOffset", "VOpposite"))
    assert found.release("VOffset") == "Refusé par la vue"
    assert editor.released[-1] is DimKey.BOTTOM


def test_liberer_la_fin_designee_par_la_reference_passe_par_l_etiquette_de_fin(
    constraint: Any,
) -> None:
    host, editor = PanelHost({}), Editor(("UOffset", "UOpposite"))
    editor.values = {"UReference": "end"}
    assert support_of(constraint, host, editor).release("UOffset") == ""
    assert editor.released == [DimKey.RIGHT]


def test_liberer_une_cote_simple_passe_par_le_document(
    constraint: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    released: list[Any] = []
    monkeypatch.setattr(
        constraint.api,
        "release_machining_dimension",
        lambda obj, names, **_kw: released.append(names),
    )
    host = PanelHost({})
    editor = Editor(("UOffset",))  # pas de fin fixée : libération ordinaire
    found = support_of(constraint, host, editor)
    assert found.release("UOffset") == ""
    assert released == [("UOffset",)] and editor.released == [] and host.reloads == 1


# --- dessin C : le cadenas dans la partie colorée ---------------------------------------------


def test_etats_des_etiquettes() -> None:
    from freecad.menuiserie.gui.drag.drawing import BadgeState

    padlocks = {state for state in BadgeState if state.padlock}
    closed = {BadgeState.FIXED, BadgeState.COMPUTED}
    assert padlocks == closed | {BadgeState.OPEN, BadgeState.OPEN_HOVER}
    assert not any(state.opened for state in closed)
    assert {state for state in BadgeState if state.grey} == {
        BadgeState.LOCKED,
        BadgeState.LOCKED_HOVER,
        BadgeState.COMPUTED,  # cote calculée : partie grise, cadenas fermé
    }
    assert BadgeState.OPEN_HOVER.hot and not BadgeState.OPEN.hot and not BadgeState.FIXED.hot


def test_la_partie_coloree_s_elargit_juste_assez_pour_le_cadenas() -> None:
    from freecad.menuiserie.gui.drag.badge_place import LOCK_PX, badge_width_px, padlock_span_px

    name_w, total = badge_width_px("", "50", False)
    lock_name_w, lock_total = badge_width_px("", "50", False, True)
    assert lock_name_w == name_w + LOCK_PX and lock_total == total + LOCK_PX  # la valeur reste
    angle_w, _total = badge_width_px("∠", "15°", False, True)
    assert angle_w > lock_name_w  # cadenas puis ∠ dans la partie colorée
    start, end = padlock_span_px("", "50")
    assert end - start == LOCK_PX
    assert -lock_total / 2 < start and end < -lock_total / 2 + lock_name_w  # dans la partie colorée


def test_etat_de_l_etiquette_selon_la_cote() -> None:
    from freecad.menuiserie.gui.drag.drawing import BadgeState

    with imported_with_stubs("freecad.menuiserie.gui.shape_state", stubs()) as module:
        check_badge_states(module, BadgeState)


def check_badge_states(module: Any, badge: Any) -> None:
    Shown, badge_state, BadgeState = module.Shown, module.badge_state, badge  # noqa: N806
    shown = Shown(
        free=frozenset({DimKey.TOP}),
        fixed=frozenset({DimKey.LEFT}),
        computed=frozenset({DimKey.RIGHT}),
    )
    assert badge_state(DimKey.LEFT, shown) is BadgeState.FIXED
    assert badge_state(DimKey.RIGHT, shown) is BadgeState.COMPUTED
    assert badge_state(DimKey.TOP, shown) is BadgeState.OPEN
    assert badge_state(DimKey.ANGLE, shown) is BadgeState.NORMAL
    assert shown.padlocks == {DimKey.TOP, DimKey.LEFT, DimKey.RIGHT}
    lit = Shown(free=frozenset({DimKey.TOP}), lit=True)
    assert badge_state(DimKey.TOP, lit) is BadgeState.OPEN_HOVER
