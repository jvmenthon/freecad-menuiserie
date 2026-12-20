# SPDX-License-Identifier: LGPL-2.1-or-later
"""Découpe par esquisse « Sur cette pièce » (ADR 0089, lot 2) : la rubrique Position et la rotation
servent, les cotes comptent pour le cadenas et pour l'état « contraint » ; « Comme dessinée » ne
change pas."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from freecad.menuiserie.core.machining import (
    SKETCH_FAMILY,
    Mode,
    default_values,
    dimension_fields,
    normalized,
    series_fields,
    uses_position,
    with_family,
)
from freecad.menuiserie.core.machining.constraint import (
    constraint_of,
    counted_dimensions,
    fixed_by_typing,
)
from tests.unit.aides_freecad import SHAPE_STUBS, imported_with_stubs


def sketch_values(placement: str, **more: Any) -> dict[str, Any]:
    values = with_family(default_values(Mode.CUT), SKETCH_FAMILY)
    return {**values, "SketchPlacement": placement, **more}


@pytest.fixture
def share() -> Iterator[Any]:
    stubs: dict[str, Any] = {name: MagicMock() for name in SHAPE_STUBS}
    stubs["FreeCAD"].Qt.translate = lambda _context, text: text
    with imported_with_stubs(
        "freecad.menuiserie.gui.task_panels.machining_sketch_share", stubs
    ) as m:
        yield m


def test_comme_dessinee_n_a_pas_de_position_ni_de_rotation() -> None:
    values = sketch_values("drawn")
    assert uses_position(values) == (False, False)
    assert dimension_fields(values) == ()
    assert counted_dimensions(values) == ()


def test_sur_cette_piece_montre_la_position_et_la_rotation() -> None:
    values = sketch_values("part")
    assert uses_position(values) == (True, True)
    assert [field.prop for field in dimension_fields(values)] == ["ShapeRotation"]


def test_une_esquisse_ne_se_repete_pas() -> None:
    values = sketch_values("part", SeriesKind="grid")
    assert series_fields(values) == ()
    assert normalized(values)["SeriesKind"] == "single"


def test_la_position_compte_pour_le_cadenas() -> None:
    assert counted_dimensions(sketch_values("part")) == ("UOffset", "VOffset")


def test_la_rotation_compte_si_elle_est_tournee_ou_tapee() -> None:
    assert counted_dimensions(sketch_values("part", ShapeRotation=30.0))[-1] == "ShapeRotation"
    names = counted_dimensions(sketch_values("part"), ["ShapeRotation"])
    assert names == ("UOffset", "VOffset", "ShapeRotation")


def test_les_cotes_libres_et_fixees_de_l_esquisse_posee() -> None:
    values = sketch_values("part")
    state = constraint_of(values, ["UOffset"])
    assert state.fixed == ("UOffset",) and state.free == ("VOffset",)
    assert not state.fully
    assert constraint_of(values, ["UOffset", "VOffset"]).fully


def test_l_esquisse_comme_dessinee_garde_l_etat_du_sketcher() -> None:
    state = constraint_of(sketch_values("drawn"), [], sketch_fully=False)
    assert state.free == () and state.sketch_loose and not state.fully


def test_une_valeur_tapee_fixe_la_position_de_l_esquisse() -> None:
    before = sketch_values("part")
    typed = fixed_by_typing({**before, "UOffset": 25.0}, before)
    assert "UOffset" in typed["FixedDimensions"]


def test_le_nombre_d_utilisations_suit_le_libelle(share: Any) -> None:
    assert share.list_label("Poignée oblongue", 1) == "Poignée oblongue"
    assert share.list_label("Poignée oblongue", 3) == "Poignée oblongue (3 pièces)"


def test_bandeau_vide_sans_autre_piece(share: Any) -> None:
    assert share.share_text([]) == ""


def test_bandeau_d_une_et_de_deux_pieces(share: Any) -> None:
    one = share.share_text([("U1", "Étagère 1")])
    assert one == 'Esquisse partagée : la modifier change aussi <a href="U1">Étagère 1</a>.'
    two = share.share_text([("U1", "Étagère 1"), ("U3", "Étagère 3")])
    assert 'aussi <a href="U1">Étagère 1</a> et <a href="U3">Étagère 3</a>.' in two


def test_bandeau_de_trois_pieces_les_nomme_toutes(share: Any) -> None:
    others = [(f"U{n}", f"P{n}") for n in range(3)]
    text = share.share_text(others)
    assert text.count("<a ") == 3 and " et " in text and "autre" not in text


def test_au_dela_de_trois_pieces_les_autres_sont_comptees(share: Any) -> None:
    others = [(f"U{n}", f"P{n}") for n in range(7)]
    text = share.share_text(others)
    assert text.count("<a ") == 3 and text.endswith("et 4 autres pièces.")
    assert share.share_text(others[:4]).endswith("et 1 autre pièce.")


def test_les_noms_du_bandeau_sont_echappes(share: Any) -> None:
    text = share.share_text([("U1", "<b>Dos</b> & co")])
    assert "<b>" not in text and "&lt;b&gt;Dos&lt;/b&gt; &amp; co" in text
