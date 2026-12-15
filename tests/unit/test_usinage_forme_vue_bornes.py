# SPDX-License-Identifier: LGPL-2.1-or-later
"""Revue testeur de la PR #300 (fv1 à fv12) : vue en pixels des poignées de forme
(``ShapeHandles._view_bounds``), cote d'angle tapée invalide, annonce unique d'une proposition
refusée, étiquettes bornées à la vue dans le dessin de la forme."""

from __future__ import annotations

import math
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import (
    DimKey,
    Mode,
    PartSize,
    ShapeEditor,
    default_values,
)
from freecad.menuiserie.core.machining._label_spread import LabelSlot, spread_labels
from tests.unit.aides_freecad import shape_handles, shape_handles_module
from tests.unit.aides_vue_forme import Dessus

SIZE = PartSize(800.0, 200.0, 18.0)
LABEL = (50.0, 20.0)


def lumiere() -> dict[str, Any]:
    return {**default_values(Mode.DRILL), "Face": "Z+", "ShapeLength": 100.0, "ShapeWidth": 50.0}


def editeur(
    *, values: dict[str, Any] | None = None, refuse: bool = False
) -> tuple[ShapeEditor, list[dict[str, Any]]]:
    written: list[dict[str, Any]] = []

    def apply(new: dict[str, Any]) -> None:
        if refuse:
            raise ValueError("refusé par le panneau")
        written.append(new)

    return ShapeEditor(values or lumiere(), SIZE, apply), written


# --- ShapeHandles._view_bounds (vue 3D en pixels) --------------------------------------------


@pytest.fixture(name="handles")
def _handles() -> Iterator[Any]:
    with shape_handles_module() as module:
        yield shape_handles(module, SIZE, lambda _port, _at: False)


def with_view(handles: Any, get_size: Any) -> Any:
    handles._view = lambda: SimpleNamespace(getSize=get_size)  # pylint: disable=protected-access
    return handles._view_bounds()  # pylint: disable=protected-access


def test_vue_connue_donne_son_rectangle_en_pixels(handles: Any) -> None:
    assert with_view(handles, lambda: (800, 600)) == (0.0, 0.0, 800.0, 600.0)


@pytest.mark.parametrize("size", [(0, 600), (800, 0), (-1, 600), (800, -5), (0, 0)])
def test_vue_sans_surface_inconnue(handles: Any, size: tuple[int, int]) -> None:
    assert with_view(handles, lambda: size) is None


def test_vue_a_taille_illisible_inconnue(handles: Any) -> None:
    assert with_view(handles, lambda: ("x", "y")) is None  # ValueError
    assert with_view(handles, lambda: None) is None  # TypeError
    assert with_view(handles, lambda: (800,)) is None  # ValueError (déballage)


@pytest.mark.parametrize("error", [AttributeError, RuntimeError])
def test_vue_fermee_inconnue(handles: Any, error: type[Exception]) -> None:
    def refuse() -> Any:
        raise error("vue fermée")

    assert with_view(handles, refuse) is None


def test_vue_sans_methode_get_size_inconnue(handles: Any) -> None:
    handles._view = lambda: object()  # pylint: disable=protected-access
    assert handles._view_bounds() is None  # pylint: disable=protected-access


def test_vue_a_taille_non_finie(handles: Any) -> None:
    """Défaut potentiel : une taille NaN passe ``min(...) > 0`` faux, donc inconnue."""
    assert with_view(handles, lambda: (math.nan, 600.0)) is None


def test_controleur_relie_a_la_vue_des_poignees(handles: Any) -> None:
    assert handles.editor.view_bounds == handles._view_bounds  # pylint: disable=protected-access


# --- Cote d'angle tapée et valeurs refusées --------------------------------------------------


def tournee() -> dict[str, Any]:
    return {**lumiere(), "ShapeRotation": 0.0}


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_angle_tape_non_fini_refuse_avec_message(value: float) -> None:
    edit, written = editeur(values=tournee())
    annonces: list[str] = []
    edit.changed = lambda: annonces.append(edit.message)
    assert not edit.type_value(DimKey.ANGLE, value)
    assert edit.message and annonces == [edit.message] and written == []


@pytest.mark.parametrize("key", [DimKey.SIZE_U, DimKey.SIZE_V, DimKey.LEFT, DimKey.TOP])
def test_cote_tapee_non_finie_ou_negative_ne_touche_pas_aux_valeurs(key: DimKey) -> None:
    for value in (math.nan, math.inf, -0.001):
        edit, written = editeur()
        assert not edit.type_value(key, value)
        assert edit.message and written == [] and edit.values == lumiere()


def test_cote_nulle_tapee_acceptee_pour_une_position() -> None:
    edit, written = editeur()
    assert edit.type_value(DimKey.LEFT, 0.0) and edit.message == ""
    assert written


def test_proposition_refusee_par_le_panneau_annoncee_une_fois_puis_reprise() -> None:
    edit, _written = editeur(refuse=True)
    appels: list[str] = []
    edit.changed = lambda: appels.append(edit.message)
    assert not edit.type_value(DimKey.SIZE_U, 60.0)
    assert appels == ["refusé par le panneau"] and edit.values == lumiere()
    edit.reset(lumiere())  # le drapeau d'écriture est retombé : un changement hors proposition
    assert len(appels) == 2


def test_from_center_modifie_par_set_from_center_seulement() -> None:
    edit, _written = editeur()
    annonces: list[int] = []
    edit.changed = lambda: annonces.append(1)
    edit.set_from_center(True)  # déjà vrai : rien
    assert annonces == []
    edit.set_from_center(False)
    assert annonces == [1] and not edit.from_center


# --- Étiquettes bornées à la vue dans le dessin de la forme -----------------------------------


def test_dessin_borne_les_etiquettes_a_la_vue_donnee() -> None:
    edit, _written = editeur()
    edit.label_size = lambda _key, _text: LABEL
    vues: list[int] = []
    vue = (0.0, 0.0, 500.0, 300.0)

    def bounds() -> tuple[float, float, float, float]:
        vues.append(1)
        return vue

    edit.view_bounds = bounds
    layout = edit.layout(Dessus())
    assert layout is not None and vues == [1]
    for _key, dim in layout.dims:
        x, y = dim.label
        assert vue[0] <= x - LABEL[0] / 2 and x + LABEL[0] / 2 <= vue[2] + 1e-9
        assert vue[1] <= y - LABEL[1] / 2 and y + LABEL[1] / 2 <= vue[3] + 1e-9


def test_dessin_sans_ecran_ne_demande_pas_la_vue() -> None:
    edit, _written = editeur()
    edit.view_bounds = lambda: pytest.fail("vue demandée sans écran")
    assert edit.layout() is not None


# --- _label_spread : bornes limites ----------------------------------------------------------


def test_vue_plus_petite_que_l_etiquette_garde_le_milieu() -> None:
    ligne = LabelSlot("a", (0.0, 0.0), (100.0, 0.0), LABEL)
    gene = [((0.0, 0.0), 12.0)]
    assert spread_labels([ligne], gene, (-10.0, -5.0, 10.0, 5.0))["a"] == (0.0, 0.0)


def test_etiquette_verticale_bornee_en_hauteur() -> None:
    ligne = LabelSlot("a", (0.0, 0.0), (0.0, 100.0), LABEL)
    gene = [((0.0, 0.0), 12.0)]
    vue = (-100.0, -100.0, 100.0, 15.0)
    x, y = spread_labels([ligne], gene, vue)["a"]
    assert x == 0.0 and y + LABEL[1] / 2 <= vue[3]


def test_bornes_non_finies_ou_inversees_sans_erreur() -> None:
    ligne = LabelSlot("a", (0.0, 0.0), (100.0, 0.0), LABEL)
    for vue in (
        (math.nan,) * 4,
        (10.0, 10.0, -10.0, -10.0),
        (-math.inf, -math.inf, math.inf, math.inf),
    ):
        assert "a" in spread_labels([ligne], [((0.0, 0.0), 12.0)], vue)
