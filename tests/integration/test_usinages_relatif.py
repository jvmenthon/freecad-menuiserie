# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cotes en pourcentage ou en fraction d'un usinage dans un vrai document (lot C-a de l'issue
#317, spécification « Cotes relatives et contraintes » § 2) : expression native posée sur la
propriété, pièce qui suit la brute quand elle s'allonge, un nombre qui retire l'expression,
refus, annulation, réouverture et pièce usinée jamais cassée."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def is_hole(blank: Any, x: float, y: float = 100.0) -> bool:
    """Vrai s'il y a un trou à (x, y) dans la pièce usinée de ``blank``."""
    return not machined_of(blank).Shape.isInside(App.Vector(x, y, THICKNESS / 2), 1e-6, True)


def expression(obj: Any, prop: str) -> str | None:
    """Texte de l'expression de ``prop`` (sans le point que FreeCAD ajoute), ``None`` sans."""
    found = {path.lstrip("."): text for path, text in obj.ExpressionEngine}
    return found.get(prop)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


def hole(blank: Any) -> Any:
    return api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))


# --- pose et suivi --------------------------------------------------------------------------------


def test_un_tiers_pose_une_expression_native_qui_suit_la_piece(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    assert expression(drilling, "UOffset") == f"{blank.Name}.Length * 1 / 3"
    assert drilling.UReference == "start"  # le milieu est devenu « du début »
    assert drilling.UOffset.Value == pytest.approx(LENGTH / 3)
    assert is_hole(blank, LENGTH / 3) and not is_hole(blank, LENGTH / 2)
    blank.Length = 1200.0
    document.recompute()
    assert drilling.UOffset.Value == pytest.approx(400.0)
    assert is_hole(blank, 400.0) and not is_hole(blank, LENGTH / 3)
    assert not_broken(document)


def test_le_nom_interne_de_la_brute_est_dans_l_expression_pas_son_libelle(
    document: Any, board: Any
) -> None:
    blank = board(document)
    blank.Label = "Étagère du haut"
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "50 %")
    assert expression(drilling, "UOffset") == f"{blank.Name}.Length * 0.5"
    blank.Label = "Autre nom"  # un renommage ne casse rien
    document.recompute()
    assert drilling.UOffset.Value == pytest.approx(LENGTH / 2) and not_broken(document)


def test_relecture_pour_l_affichage(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    assert api.machining_relative(drilling, "UOffset") is None
    api.set_machining_relative(drilling, "UOffset", "2 / 3")
    read = api.machining_relative(drilling, "UOffset")
    assert read is not None and read.relative.text == "2/3" and read.dimension == "Length"
    api.set_machining_relative(drilling, "VOffset", "25%")
    read = api.machining_relative(drilling, "VOffset")
    assert read is not None and read.relative.text == "25 %" and read.dimension == "Width"
    drilling.setExpression("UOffset", f"{blank.Name}.Length / 4")  # formule de l'utilisateur
    assert api.machining_relative(drilling, "UOffset") is None


def test_de_la_fin_la_part_se_mesure_depuis_le_bout(document: Any, board: Any) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.END, 10.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    api.set_machining_relative(drilling, "UOffset", "1/4")
    assert drilling.UReference == "end" and drilling.UOffset.Value == pytest.approx(200.0)
    assert is_hole(blank, LENGTH - 200.0)
    blank.Length = 1000.0
    document.recompute()
    assert is_hole(blank, 1000.0 - 250.0)


def test_la_largeur_de_la_forme_suit_la_longueur_de_la_brute(document: Any, board: Any) -> None:
    blank = board(document)
    cutout = api.make_cutout(blank, api.Cutout())
    api.set_machining_relative(cutout, "ShapeLength", "50 %")
    assert cutout.ShapeLength.Value == pytest.approx(400.0)
    removed = BOARD_VOLUME - float(machined_of(blank).Shape.Volume)
    assert removed == pytest.approx(400.0 * 50.0 * THICKNESS, rel=1e-6)
    blank.Length = 1000.0
    document.recompute()
    removed = 1000.0 * WIDTH * THICKNESS - float(machined_of(blank).Shape.Volume)
    assert removed == pytest.approx(500.0 * 50.0 * THICKNESS, rel=1e-6)


def test_sur_un_chant_la_part_est_celle_de_l_epaisseur(document: Any, board: Any) -> None:
    blank = board(document)
    where = api.Drilling(face=api.Face.Y_POS, params=api.HoleParams(diameter=6.0))
    drilling = api.make_drilling(blank, where)
    api.set_machining_relative(drilling, "VOffset", "50 %")
    assert expression(drilling, "VOffset") == f"{blank.Name}.Thickness * 0.5"
    assert drilling.VOffset.Value == pytest.approx(THICKNESS / 2) and not_broken(document)


@pytest.mark.parametrize("text", ["0 %", "100 %", "0/3", "3/3"])
def test_les_extremes_sont_permis(document: Any, board: Any, text: str) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", text)
    expected = 0.0 if text.startswith("0") else LENGTH
    assert drilling.UOffset.Value == pytest.approx(expected) and not_broken(document)


# --- un nombre retire l'expression -----------------------------------------------------------


def test_un_nombre_ecrit_par_l_api_retire_l_expression(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 100.0), params=api.HoleParams(8.0))
    api.set_machining(drilling, where)
    assert expression(drilling, "UOffset") is None
    blank.Length = 1200.0
    document.recompute()
    assert drilling.UOffset.Value == pytest.approx(100.0) and is_hole(blank, 100.0)


def test_une_autre_cote_ecrite_garde_l_expression(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    api.set_machining(
        drilling,
        api.Drilling(
            u=api.Anchored(api.Anchor.START, LENGTH / 3), params=api.HoleParams(diameter=10.0)
        ),
    )
    assert expression(drilling, "UOffset") is not None  # la valeur n'a pas changé
    assert drilling.Diameter.Value == pytest.approx(10.0)


def test_retirer_l_expression_garde_la_valeur(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    api.clear_machining_relative(drilling, "UOffset")
    assert expression(drilling, "UOffset") is None
    assert drilling.UOffset.Value == pytest.approx(LENGTH / 3)
    drilling.setExpression("VOffset", f"{blank.Name}.Width / 4")
    api.clear_machining_relative(drilling, "VOffset")  # une formule de l'utilisateur reste
    assert expression(drilling, "VOffset") == f"{blank.Name}.Width / 4"


# --- refus ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("prop", "text"),
    [
        ("Diameter", "1/3"),
        ("Depth", "50 %"),
        ("CountersinkAngle", "1/3"),
        ("ShapeRotation", "1/3"),
        ("UOffset", "1/0"),
        ("UOffset", "1/101"),
        ("UOffset", "150 %"),
        ("UOffset", "-10 %"),
        ("UOffset", "abc"),
        ("UOffset", "50"),
    ],
)
def test_refus_sans_rien_ecrire(document: Any, board: Any, prop: str, text: str) -> None:
    blank = board(document)
    drilling = hole(blank)
    before = (drilling.UOffset.Value, drilling.UReference, drilling.Diameter.Value)
    with pytest.raises(ValueError, match=r"\S"):
        api.set_machining_relative(drilling, prop, text)
    assert expression(drilling, prop) is None
    assert (drilling.UOffset.Value, drilling.UReference, drilling.Diameter.Value) == before


def test_la_taille_d_un_rond_ne_se_donne_pas_en_part(document: Any, board: Any) -> None:
    blank = board(document)
    cutout = api.make_cutout(blank, api.Cutout(shape=api.ShapeKind.ROUND))
    with pytest.raises(ValueError, match=r"pourcentage"):
        api.set_machining_relative(cutout, "ShapeLength", "1/3")


def test_une_cote_qui_suit_une_autre_piece_refuse_la_part(document: Any, board: Any) -> None:
    blank = board(document)
    post = board(document)
    post.Length, post.Width = 45.0, 45.0
    post.Placement.Base = App.Vector(100.0, 300.0, 0.0)
    document.recompute()
    drilling = hole(blank)
    api.set_machining_reference(drilling, api.Slot.U, post)
    with pytest.raises(ValueError, match=r"autre pièce"):
        api.set_machining_relative(drilling, "UOffset", "1/3")
    assert expression(drilling, "UOffset") is None


def test_poser_une_reference_retire_la_part_de_la_position(document: Any, board: Any) -> None:
    blank = board(document)
    post = board(document)
    post.Length, post.Width = 45.0, 45.0
    post.Placement.Base = App.Vector(100.0, 300.0, 0.0)
    document.recompute()
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    api.set_machining_reference(drilling, api.Slot.U, post)
    assert expression(drilling, "UOffset") is None


def test_l_expression_vise_la_brute_et_pas_la_piece_usinee(document: Any, board: Any) -> None:
    """Le graphe reste sans cycle : l'usinage lit sa brute, comme son lien ``Part``."""
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    text = expression(drilling, "UOffset")
    assert drilling.Part == blank and text is not None and text.startswith(blank.Name + ".")
    assert machined_of(blank).Name not in text and not_broken(document)


# --- annulation, réouverture ----------------------------------------------------------------------


def test_annuler_la_part(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    document.undo()
    document.recompute()
    assert expression(drilling, "UOffset") is None
    assert drilling.UOffset.Value == pytest.approx(0.0) and is_hole(blank, LENGTH / 2)
    document.redo()
    document.recompute()
    assert expression(drilling, "UOffset") is not None and is_hole(blank, LENGTH / 3)


def test_la_part_survit_a_la_reouverture(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    drilling = hole(blank)
    api.set_machining_relative(drilling, "UOffset", "1/3")
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored, reopened = doc.getObject(names[1]), doc.getObject(names[0])
    read = api.machining_relative(restored, "UOffset")
    assert read is not None and read.relative.text == "1/3"
    reopened.Length = 1200.0
    doc.recompute()
    assert restored.UOffset.Value == pytest.approx(400.0) and not_broken(doc)


def test_une_part_tapee_sur_un_bord_garde_ce_bord(document: Any, board: Any) -> None:
    """Retour de jv du 2026-12-18 : le bord tapé devient le point posé, sans constante, et un
    changement de taille ne le déplace pas."""
    from freecad.menuiserie.core.machining import description_of
    from freecad.menuiserie.core.machining.relative import read_relative, relative_plan
    from freecad.menuiserie.features.part_machining import read_values
    from freecad.menuiserie.features.part_machining_frames import part_size

    blank = board(document)
    cutout = api.make_cutout(blank, api.Cutout())
    part = read_relative("1/3")
    assert part is not None
    plan = relative_plan(
        read_values(cutout), part_size(blank), "UOffset", part, at_end=True, from_center=False
    )
    api.set_machining(cutout, description_of(plan.values))
    api.apply_machining_relative(cutout, plan)
    assert expression(cutout, "UOffset") == f"{blank.Name}.Length * 1 / 3"
    assert cutout.ShapeAnchor == "u+" and cutout.UReference == "end"
    edge = LENGTH - LENGTH / 3  # bord droit de la forme, mesuré depuis le début
    assert not machined_of(blank).Shape.isInside(App.Vector(edge - 1.0, 100.0, 11.0), 1e-6, True)
    cutout.ShapeLength = 200.0  # la forme grandit vers le début : son bord droit reste en place
    document.recompute()
    assert not machined_of(blank).Shape.isInside(App.Vector(edge - 1.0, 100.0, 11.0), 1e-6, True)
    assert machined_of(blank).Shape.isInside(App.Vector(edge + 1.0, 100.0, 11.0), 1e-6, True)
    assert not machined_of(blank).Shape.isInside(App.Vector(edge - 199.0, 100.0, 11.0), 1e-6, True)
    assert not_broken(document)
