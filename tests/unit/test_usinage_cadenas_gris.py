# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cadenas gris d'une cote calculée (demande de jv du 2026-12-22, issue #317) : un clic ne change
rien, son infobulle dit la valeur, la formule et comment rendre la cote libre."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.machining import DimKey
from freecad.menuiserie.core.machining.axis_rule import Status
from freecad.menuiserie.core.machining.computed_tip import computed_padlock_at, computed_tip
from freecad.menuiserie.core.machining.constraint import FIXED_PROPERTY
from tests.unit.test_usinage_jamais_surcontraint import Recorder, start, two_sided


class Dessus:
    """Vue de dessus simulée : 1 pixel par mm."""

    def to_screen(self, at: tuple[float, float]) -> tuple[float, float]:
        return at

    def to_plane(self, pixel: tuple[float, float]) -> tuple[float, float]:
        return pixel

    def mm(self, pixels: float) -> float:
        return pixels


def translate(template: str, params: Any) -> str:
    return template.format_map(params or {})


def texts(found: Recorder, key: DimKey) -> tuple[str, str, str]:
    tip = computed_tip(found.editor, key)
    assert tip is not None
    return tip.texts(translate)


def padlock_pixel(found: Recorder, key: DimKey) -> tuple[float, float]:
    found.editor.lock_span = lambda _key, _text: (-20.0, -4.0)
    layout = found.editor.layout(Dessus())
    assert layout is not None
    u, v = dict(layout.dims)[key].label
    return u - 12.0, v


def test_taille_calculee_valeur_formule_et_piste() -> None:
    assert texts(two_sided(), DimKey.SIZE_U) == (
        "Cote calculée : 450 mm",
        "= longueur de la pièce \u2212 début \u2212 fin",
        "Libérez une autre cote en longueur pour la fixer.",
    )


def test_fin_calculee_depuis_le_bord() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset", "ShapeLength"]})
    title, formula, _hint = texts(found, DimKey.RIGHT)
    assert formula == "= longueur de la pièce \u2212 début \u2212 taille"
    assert title == f"Cote calculée : {found.editor.value(DimKey.RIGHT):g} mm"


def test_debut_calcule_depuis_le_bord() -> None:
    found = start(
        UReference="end", ShapeAnchor="u+", **{FIXED_PROPERTY: ["UOffset", "ShapeLength"]}
    )
    assert texts(found, DimKey.LEFT)[1] == "= longueur de la pièce \u2212 fin \u2212 taille"


@pytest.mark.parametrize(
    ("reference", "key", "formula"),
    [
        ("start", DimKey.RIGHT, "= longueur de la pièce \u2212 début"),
        ("end", DimKey.LEFT, "= longueur de la pièce \u2212 fin"),
    ],
)
def test_depuis_le_centre_la_taille_ne_compte_pas(
    reference: str, key: DimKey, formula: str
) -> None:
    found = start(UReference=reference, **{FIXED_PROPERTY: ["UOffset"]})
    found.editor.set_from_center(True)
    assert texts(found, key)[1] == formula


def test_forme_tournee_sans_formule() -> None:
    found = start(ShapeRotation=30.0, **{FIXED_PROPERTY: ["UOffset"]})
    assert texts(found, DimKey.RIGHT)[1] == ""


def test_pas_d_infobulle_pour_une_cote_libre_ou_fixee() -> None:
    found = start(**{FIXED_PROPERTY: ["UOffset"]})
    assert computed_tip(found.editor, DimKey.LEFT) is None
    assert computed_tip(found.editor, DimKey.RIGHT) is None


def test_le_cadenas_gris_est_reconnu_sous_le_curseur() -> None:
    found = two_sided()
    pixel = padlock_pixel(found, DimKey.SIZE_U)
    assert computed_padlock_at(found.editor, Dessus(), pixel) is DimKey.SIZE_U
    assert computed_padlock_at(found.editor, Dessus(), (pixel[0] + 24.0, pixel[1])) is None
    assert computed_padlock_at(found.editor, Dessus(), (-500.0, -500.0)) is None


def test_clic_sur_le_cadenas_gris_sans_effet_puis_liberation() -> None:
    found = two_sided()
    asked: list[DimKey] = []
    found.editor.edit = lambda key, _value: asked.append(key)
    pixel = padlock_pixel(found, DimKey.SIZE_U)
    written, values = len(found.written), dict(found.editor.values)
    assert found.editor.press(Dessus(), pixel)
    assert len(found.written) == written and found.editor.values == values and asked == []
    assert found.status(DimKey.SIZE_U) is Status.COMPUTED
    assert found.editor.release_dimension(DimKey.RIGHT)  # une autre cote libérée
    assert found.status(DimKey.SIZE_U) is Status.FREE
    assert computed_tip(found.editor, DimKey.SIZE_U) is None
