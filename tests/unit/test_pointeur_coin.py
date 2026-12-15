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
    bouger(pointeur, (500.0, 400.0), (450.0, 508.0))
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
    bouger(pointeur, (500.0, 400.0), (450.0, 508.0))
    zone = SimpleNamespace(
        mapFromGlobal=lambda p: SimpleNamespace(x=lambda: p.x() - 200, y=lambda: p.y() - 100)
    )
    assert pointeur.qt_point(zone, (556.5, 358.0)) == (371.0, 400.0)


def test_deux_vues_ont_chacune_leur_apprentissage(module: Any) -> None:
    premier, second = module.CoinPointer(vue()), module.CoinPointer(vue())
    bouger(premier, (300.0, 200.0), (150.0, 808.0))
    bouger(premier, (420.0, 330.0), (330.0, 613.0))
    bouger(premier, (500.0, 400.0), (450.0, 508.0))
    clic = souris(Qt.MouseButtonPress, (571.0, 500.0), (371.0, 400.0))
    assert second.pixel(object(), clic) == (371.0, 400.0)  # rien appris : repli
    assert premier.pixel(object(), clic) == pytest.approx((556.5, 358.0))


def test_mouvement_hors_vue_ne_fausse_pas_le_suivant(module: Any) -> None:
    """Un point en attente (mouvement hors de la vue) est remplacé par le mouvement suivant."""
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseMove, (5.0, 5.0), (0.0, 0.0)))  # barre d'outils
    bouger(pointeur, (300.0, 200.0), (150.0, 808.0))
    bouger(pointeur, (420.0, 330.0), (330.0, 613.0))
    bouger(pointeur, (500.0, 400.0), (450.0, 508.0))
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (100.0, 100.0))
    assert pointeur.pixel(object(), clic) == (150.0, 808.0)


def test_point_en_attente_servi_une_seule_fois(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseMove, (300.0, 200.0), (0.0, 0.0)))
    pointeur._on_move(coin(150.0, 808.0))  # pylint: disable=protected-access
    pointeur._on_move(coin(1.0, 1.0))  # pylint: disable=protected-access  # sans mouvement Qt
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (150.0, 808.0)


def test_un_clic_n_est_pas_un_mouvement_attendu(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseButtonPress, (300.0, 200.0), (0.0, 0.0)))
    pointeur._on_move(coin(150.0, 808.0))  # pylint: disable=protected-access
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (7.0, 8.0)


def test_mouvement_hors_de_la_vue_puis_evenement_coin_sans_qt_est_mal_apparie(
    module: Any,
) -> None:
    """Un mouvement Qt ailleurs puis un évènement Coin d'une autre origine ne doivent pas
    donner un couple retenu : ici le couple est faux, la conversion doit rester juste."""
    pointeur = module.CoinPointer(vue())
    for globale, pixel in (
        ((300.0, 200.0), (150.0, 808.0)),
        ((420.0, 330.0), (330.0, 613.0)),
        ((500.0, 400.0), (450.0, 508.0)),
    ):
        bouger(pointeur, globale, pixel)
    pointeur.expect(souris(Qt.MouseMove, (900.0, 900.0), (0.0, 0.0)))  # hors de la vue
    pointeur._on_move(coin(0.0, 0.0))  # pylint: disable=protected-access
    clic = souris(Qt.MouseButtonPress, (571.0, 500.0), (371.0, 400.0))
    resultat = pointeur.pixel(object(), clic)
    assert resultat == pytest.approx((556.5, 358.0), abs=1.0)


def test_evenement_coin_illisible_sans_erreur(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseMove, (300.0, 200.0), (0.0, 0.0)))
    pointeur._on_move(SimpleNamespace(getEvent=lambda: None))  # pylint: disable=protected-access


def test_pose_sans_vue_ni_pivy_sans_erreur(module: Any) -> None:
    module.CoinPointer(None).start()
    vue_cassee = vue()
    vue_cassee.addEventCallbackPivy.side_effect = ReferenceError("vue fermée")
    pointeur = module.CoinPointer(vue_cassee)
    pointeur.start()
    pointeur.stop()
    vue_cassee.removeEventCallbackPivy.assert_not_called()


def test_repose_apres_arret(module: Any) -> None:
    view = vue()
    pointeur = module.CoinPointer(view)
    pointeur.start()
    pointeur.stop()
    pointeur.start()
    assert view.addEventCallbackPivy.call_count == 2


def test_evenement_qt5_sans_position_globale_moderne(module: Any) -> None:
    ancien = SimpleNamespace(
        type=lambda: Qt.MouseMove,
        globalPos=lambda: SimpleNamespace(x=lambda: 300, y=lambda: 200),
        pos=lambda: SimpleNamespace(x=lambda: 7, y=lambda: 8),
    )
    assert module.global_point(ancien) == (300.0, 200.0)
    assert module.global_point(SimpleNamespace()) is None


def test_clic_sans_point_global_utilise_le_repli(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    sans = SimpleNamespace(
        type=lambda: Qt.MouseButtonPress, pos=lambda: SimpleNamespace(x=lambda: 7, y=lambda: 8)
    )
    assert pointeur.pixel(object(), sans) == (7.0, 8.0)


def test_champ_sans_droite_apprise_utilise_le_repli(module: Any) -> None:
    module.qt_point = lambda _viewport, pixel, _view=None: (pixel[0] + 1, pixel[1] + 1)
    pointeur = module.CoinPointer(vue())
    assert pointeur.qt_point(object(), (10.0, 20.0)) == (11.0, 21.0)


def test_mouvement_hors_de_la_vue_n_est_pas_attendu(module: Any) -> None:
    pointeur = module.CoinPointer(vue())
    pointeur.expect(souris(Qt.MouseMove, (300.0, 200.0), (0.0, 0.0)), in_view=False)
    pointeur._on_move(coin(1.0, 1.0))  # pylint: disable=protected-access
    clic = souris(Qt.MouseButtonPress, (300.0, 200.0), (7.0, 8.0))
    assert pointeur.pixel(object(), clic) == (7.0, 8.0)


def test_rappel_retire_meme_si_la_vue_ne_le_rend_pas(module: Any) -> None:
    view = vue()
    view.addEventCallbackPivy.return_value = None
    pointeur = module.CoinPointer(view)
    pointeur.start()
    pointeur.start()
    assert view.addEventCallbackPivy.call_count == 1
    pointeur.stop()
    view.removeEventCallbackPivy.assert_called_once()
