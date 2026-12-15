# SPDX-License-Identifier: LGPL-2.1-or-later
"""Pointeur appris des évènements Coin de FreeCAD (``gui.coin_pointer``) : un mouvement Qt est
apparié à l'évènement Coin qui le suit, un clic est converti d'après eux."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.unit.aides_freecad import Qt, imported_with_stubs

_STUBS = ("FreeCAD", "FreeCAD.Base", "FreeCADGui", "PySide", "Part", "pivy", "pivy.coin")


@pytest.fixture
def module() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in _STUBS}
    stubs["PySide"].QtCore.QEvent = Qt
    stubs["PySide"].QtCore.QPoint = lambda x, y: SimpleNamespace(x=lambda: x, y=lambda: y)
    with imported_with_stubs("freecad.menuiserie.gui.coin_pointer", stubs) as loaded:
        loaded.view_point = lambda _viewport, x, y, _view=None: (round(x), round(y))
        yield loaded


def souris(kind: Any, globale: tuple[float, float], locale: tuple[float, float]) -> Any:
    return SimpleNamespace(
        type=lambda: kind,
        globalPosition=lambda: SimpleNamespace(x=lambda: globale[0], y=lambda: globale[1]),
        position=lambda: SimpleNamespace(x=lambda: locale[0], y=lambda: locale[1]),
    )


def coin(x: float, y: float) -> Any:
    position = SimpleNamespace(getValue=lambda: (x, y))
    return SimpleNamespace(getEvent=lambda: SimpleNamespace(getPosition=lambda: position))


def vue() -> Any:
    view = MagicMock()
    view.addEventCallbackPivy.return_value = "rappel"
    return view


def bouger(pointeur: Any, globale: tuple[float, float], pixel: tuple[float, float]) -> None:
    pointeur.expect(souris(Qt.MouseMove, globale, (0.0, 0.0)))
    pointeur._on_move(coin(*pixel))  # pylint: disable=protected-access


def test_pose_et_retrait_du_rappel(module: Any) -> None:
    view = vue()
    pointeur = module.CoinPointer(view)
    pointeur.start()
    pointeur.start()  # une seule fois
    assert view.addEventCallbackPivy.call_count == 1
    pointeur.stop()
    view.removeEventCallbackPivy.assert_called_once()
    assert view.removeEventCallbackPivy.call_args.args[1] == "rappel"


def test_vue_fermee_au_retrait_sans_erreur(module: Any) -> None:
    view = vue()
    view.removeEventCallbackPivy.side_effect = RuntimeError("vue fermée")
    pointeur = module.CoinPointer(view)
    pointeur.start()
    pointeur.stop()


def test_clic_converti_d_apres_les_mouvements_de_freecad(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    bouger(pointeur, (300.0, 200.0), (150.0, 808.0))
    bouger(pointeur, (420.0, 330.0), (330.0, 613.0))
    clic = souris(Qt.MouseButtonPress, (571.0, 500.0), (371.0, 400.0))
    assert pointeur.pixel(object(), clic) == pytest.approx((556.5, 358.0))


def test_sans_mouvement_le_calcul_sert_de_repli(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    clic = souris(Qt.MouseButtonPress, (571.0, 500.0), (371.0, 400.0))
    assert pointeur.pixel(object(), clic) == (371.0, 400.0)


def test_mouvement_consomme_n_est_pas_apparie(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseMove, (300.0, 200.0), (0.0, 0.0)))
    pointeur.expect(None)  # glissement : FreeCAD ne le verra pas
    pointeur._on_move(coin(1.0, 1.0))  # pylint: disable=protected-access
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (7.0, 8.0)


def test_evenement_coin_sans_mouvement_qt_ignore(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur._on_move(coin(1.0, 1.0))  # pylint: disable=protected-access
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (7.0, 8.0)


def test_arret_oublie_ce_qui_a_ete_appris(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    bouger(pointeur, (300.0, 200.0), (150.0, 808.0))
    pointeur.stop()
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (7.0, 8.0)


def test_champ_pose_sous_le_pixel_appris(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    bouger(pointeur, (300.0, 200.0), (150.0, 808.0))
    bouger(pointeur, (420.0, 330.0), (330.0, 613.0))
    zone = SimpleNamespace(
        mapFromGlobal=lambda p: SimpleNamespace(x=lambda: p.x() - 200, y=lambda: p.y() - 100)
    )
    assert pointeur.qt_point(zone, (556.5, 358.0)) == (371.0, 400.0)
