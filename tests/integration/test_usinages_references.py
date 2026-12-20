# SPDX-License-Identifier: LGPL-2.1-or-later
"""Références d'un usinage à une autre pièce ou à un ensemble dans un vrai document (lot U-b2,
spécification § 5 bis, ADR 0083) : position et taille suivies quand l'autre pièce bouge ou change de
taille, ensemble lu par ses cotes et son placement, référence perdue qui garde sa dernière valeur,
refus de la boucle, annulation, réouverture et document de la version 1 de l'usinage."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from freecad.menuiserie.features.part_machining_schema import MODEL_VERSION
from tests.etat_objets import objet_casse

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
REFERENCE_PROPERTIES = (
    "PositionLinkU",
    "PositionLinkV",
    "LengthLink",
    "WidthLink",
    "LengthGap",
    "WidthGap",
    "ReferenceCache",
)


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    return BOARD_VOLUME - float(machined_of(blank).Shape.Volume)


def post_at(document: Any, board: Any, x: float, y: float = 300.0) -> Any:
    """Montant de 45 x 45 x 22 posé en (x, y) : une autre pièce, hors de la planche."""
    post = board(document)
    post.Length, post.Width = 45.0, 45.0
    post.Placement.Base = App.Vector(x, y, 0.0)
    document.recompute()
    return post


def is_hole(blank: Any, x: float, y: float = 100.0) -> bool:
    """Vrai s'il y a un trou à (x, y) dans la pièce usinée de ``blank``."""
    return not machined_of(blank).Shape.isInside(App.Vector(x, y, THICKNESS / 2), 1e-6, True)


def link(obj: Any, name: str = "PositionLinkU") -> Any:
    """Lien d'une propriété de l'usinage (lu à chaque appel : le typage ne le fige pas)."""
    return obj.getPropertyByName(name)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


# --- position ---------------------------------------------------------------------------------


def test_le_trou_suit_la_piece_referencee_qui_bouge(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, post)
    assert is_hole(blank, 122.5) and not is_hole(blank, 400.0)  # milieu du montant, plus du centre
    post.Placement.Base = App.Vector(300.0, 300.0, 0.0)
    document.recompute()
    assert is_hole(blank, 322.5) and not is_hole(blank, 122.5)
    assert not_broken(document)


def test_le_trou_suit_la_piece_referencee_qui_change_de_taille(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, post)
    post.Length = 145.0
    document.recompute()
    assert is_hole(blank, 172.5) and not is_hole(blank, 122.5)


def test_position_sur_une_face_de_l_autre_piece_et_decalage(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 20.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    api.set_machining_reference(drilling, api.Slot.U, post, api.Face.X_POS)  # fin du montant : 145
    assert drilling.PositionLinkU[0] == post and drilling.PositionLinkU[1] == ["X+"]
    assert is_hole(blank, 165.0)
    reference = api.machining_reference(drilling, api.Slot.U)
    assert (reference.target, reference.face) == (post, api.Face.X_POS)


def test_suivre_la_planche_usinee_deplacee(document: Any, board: Any) -> None:
    """La position se mesure dans le repère de la pièce usinée : les deux pièces déplacées
    ensemble gardent le même trou."""
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, post)
    for part in (blank, post):
        part.Placement.Base = part.Placement.Base + App.Vector(1000.0, 0.0, 0.0)
    document.recompute()
    machined = machined_of(blank)
    centre = machined.Placement.multVec(App.Vector(122.5, 100.0, THICKNESS / 2))
    assert not machined.Shape.isInside(centre, 1e-6, True)


# --- taille -----------------------------------------------------------------------------------


def test_la_taille_est_celle_de_la_piece_plus_le_jeu(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    cutout = api.make_cutout(
        blank,
        api.Cutout(
            u=api.Anchored(api.Anchor.START, 300.0),
            params=api.ShapeParams(length=20.0, width=10.0),
        ),
    )
    api.set_machining_reference(cutout, api.Slot.LENGTH, post, gap=1.0)
    assert removed(blank) == pytest.approx(46.0 * 10.0 * THICKNESS, rel=1e-6)
    post.Length = 60.0
    document.recompute()
    assert removed(blank) == pytest.approx(61.0 * 10.0 * THICKNESS, rel=1e-6)
    api.set_machining_reference(cutout, api.Slot.LENGTH, post, gap=2.0)
    assert removed(blank) == pytest.approx(62.0 * 10.0 * THICKNESS, rel=1e-6)
    assert api.machining_reference(cutout, api.Slot.LENGTH).gap == pytest.approx(2.0)


def test_detacher_rend_la_valeur_saisie(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    cutout = api.make_cutout(blank, api.Cutout(params=api.ShapeParams(length=20.0, width=10.0)))
    api.set_machining_reference(cutout, api.Slot.LENGTH, post)
    api.clear_machining_reference(cutout, api.Slot.LENGTH)
    assert api.machining_reference(cutout, api.Slot.LENGTH) is None
    assert cutout.LengthLink is None and cutout.ReferenceCache in ("", "{}")
    assert removed(blank) == pytest.approx(20.0 * 10.0 * THICKNESS, rel=1e-6)


# --- ensemble ---------------------------------------------------------------------------------


def test_un_ensemble_est_lu_par_ses_cotes_et_son_placement(document: Any, board: Any) -> None:
    blank = board(document)
    first, second = post_at(document, board, 200.0), post_at(document, board, 300.0)
    furniture, _notices = api.make_furniture([first, second], label="Caisson")
    document.recompute()
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, furniture)
    std_part = furniture.getParentGeoFeatureGroup()
    left = std_part.Placement.Base.x + furniture.Origin.x
    assert is_hole(blank, left + furniture.Width.Value / 2)
    assert not_broken(document)


# --- référence perdue -------------------------------------------------------------------------


def test_reference_perdue_garde_sa_derniere_valeur(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, post)
    document.removeObject(post.Name)
    document.recompute()  # ni erreur ni pièce cassée
    assert api.machining_reference(drilling, api.Slot.U) is None
    assert is_hole(blank, 122.5)  # dernière valeur gardée
    assert drilling.PositionLinkU is None
    # le cache garde les bornes lues (début, fin) de la pièce disparue, dont le centre est 122,5
    assert json.loads(drilling.ReferenceCache)["U"][:2] == [100.0, 145.0]
    assert not_broken(document)


def test_la_valeur_gardee_survit_a_la_reouverture(
    document: Any, board: Any, rouvrir: Reopen
) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank, api.Drilling(params=api.HoleParams(diameter=8.0)))
    api.set_machining_reference(drilling, api.Slot.U, post)
    document.removeObject(post.Name)
    document.recompute()
    names, cache = (blank.Name, drilling.Name), drilling.ReferenceCache
    doc = rouvrir(document)  # ferme ``document`` : ses objets ne se lisent plus ensuite
    doc.recompute()
    assert is_hole(doc.getObject(names[0]), 122.5)
    assert doc.getObject(names[1]).ReferenceCache == cache
    assert not_broken(doc)


# --- refus ------------------------------------------------------------------------------------


def test_refus_de_la_piece_usinee_elle_meme(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    for target in (blank, machined_of(blank)):
        with pytest.raises(ValueError, match="pièce qu'il usine"):
            api.set_machining_reference(drilling, api.Slot.U, target)
    assert drilling.PositionLinkU is None


def test_refus_d_une_piece_qui_depend_de_la_piece_usinee(document: Any, board: Any) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank)
    post.setExpression("Placement.Base.x", f"{machined_of(blank).Name}.Placement.Base.x + 100 mm")
    document.recompute()
    with pytest.raises(ValueError, match="boucle"):
        api.set_machining_reference(drilling, api.Slot.U, post)
    assert drilling.PositionLinkU is None
    document.recompute()
    assert not_broken(document)


def test_une_piece_usinee_est_lue_par_sa_brute(document: Any, board: Any) -> None:
    blank = board(document)
    other = post_at(document, board, 100.0)
    api.make_drilling(other)  # le montant devient une pièce usinée
    drilling = api.make_drilling(blank)
    api.set_machining_reference(drilling, api.Slot.U, machined_of(other))
    assert drilling.PositionLinkU[0] == other


def test_ce_qui_n_est_pas_une_piece_est_refuse(document: Any, board: Any) -> None:
    blank = board(document)
    drilling = api.make_drilling(blank)
    with pytest.raises(TypeError):
        api.set_machining_reference(drilling, api.Slot.U, drilling)


def test_deux_usinages_peuvent_se_referencer_des_pieces_differentes_sans_boucle(
    document: Any, board: Any
) -> None:
    """Pièce A référence B et B référence A : pas de cycle (seules les brutes sont lues)."""
    first, second = board(document), post_at(document, board, 100.0)
    drill_first, drill_second = api.make_drilling(first), api.make_drilling(second)
    api.set_machining_reference(drill_first, api.Slot.U, second)
    api.set_machining_reference(drill_second, api.Slot.U, first)
    document.recompute()
    assert not_broken(document)


# --- annulation, persistance, ancien document -------------------------------------------------


def test_annuler_la_reference(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank = board(document)
    post = post_at(document, board, 100.0)
    drilling = api.make_drilling(blank)
    api.set_machining_reference(drilling, api.Slot.U, post)
    document.undo()
    document.recompute()
    assert drilling.PositionLinkU is None
    assert is_hole(blank, 400.0)  # de nouveau au centre
    document.redo()
    document.recompute()
    assert link(drilling)[0] == post and is_hole(blank, 122.5)


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    post = post_at(document, board, 100.0)
    cutout = api.make_cutout(blank, api.Cutout(params=api.ShapeParams(length=20.0, width=10.0)))
    api.set_machining_reference(cutout, api.Slot.U, post, api.Face.Z_POS)
    api.set_machining_reference(cutout, api.Slot.WIDTH, post, gap=0.5)
    volume = machined_of(blank).Shape.Volume
    names = (blank.Name, post.Name, cutout.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[2])
    assert restored.Version == MODEL_VERSION
    assert restored.PositionLinkU[0] == doc.getObject(names[1])
    assert restored.PositionLinkU[1] == ["Z+"]
    assert restored.WidthLink[0] == doc.getObject(names[1])
    assert restored.WidthGap.Value == pytest.approx(0.5)
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    doc.getObject(names[1]).Placement.Base = App.Vector(200.0, 300.0, 0.0)
    doc.recompute()
    assert is_hole(doc.getObject(names[0]), 222.5)
    assert not_broken(doc)


def test_usinage_de_version_1_migre_sans_perte(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 40.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    volume = machined_of(blank).Shape.Volume
    for name in REFERENCE_PROPERTIES:
        drilling.removeProperty(name)
    drilling.Version = 1
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == MODEL_VERSION
    assert all(name in restored.PropertiesList for name in REFERENCE_PROPERTIES)
    assert restored.PositionLinkU is None and restored.LengthGap.Value == 0.0
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not_broken(doc)
    post = post_at(doc, board, 100.0)
    api.set_machining_reference(restored, api.Slot.U, post)  # une référence se pose après migration
    assert api.machining_reference(restored, api.Slot.U).target == post
