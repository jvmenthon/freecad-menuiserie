# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte de pièces traversantes dans un vrai document (lot U-i, spécification § 5 bis point 3,
ADR 0083) : volume enlevé (le montant plus le jeu), pièce traversante déplacée, redimensionnée ou
penchée, pièces qui ne se touchent plus, pièce supprimée, refus de soi-même et des boucles,
annulation, réouverture et migration de l'usinage de la version 2 à la version 3."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import pytest

from tests.etat_objets import objet_casse, raison_casse
from tests.integration.test_piece_en_bois import imported

pytestmark = pytest.mark.integration

App = pytest.importorskip("FreeCAD")
Part = pytest.importorskip("Part")
api = pytest.importorskip("freecad.menuiserie.api")

Reopen = Callable[[Any], Any]
LENGTH, WIDTH, THICKNESS = 800.0, 200.0, 22.0
BOARD_VOLUME = LENGTH * WIDTH * THICKNESS
POST = 45.0
FOOTPRINT_PROPERTIES = ("ThroughParts", "FootprintGap", "ThroughCount")


def machined_of(blank: Any) -> Any:
    return api.machined_part_of(blank)


def removed(blank: Any) -> float:
    machined = machined_of(blank)
    return BOARD_VOLUME - float(machined.Shape.Volume) if machined is not None else 0.0


def post_at(document: Any, x: float, y: float = 80.0, z: float = -300.0, mark: str = "M") -> Any:
    """Montant de 45 x 45 x 700 dont le coin minimal est en (x, y, z) : il traverse la planche
    (z de 0 à 22) de part en part."""
    post = api.make_wood_part(POST, POST, 700.0, "chene", mark=mark, doc=document)
    post.Placement.Base = App.Vector(x, y, z)
    document.recompute()
    return post


def is_hole(blank: Any, x: float, y: float = 100.0, z: float = THICKNESS / 2) -> bool:
    """Vrai s'il y a un trou à (x, y, z) dans la pièce usinée de ``blank``."""
    return not machined_of(blank).Shape.isInside(App.Vector(x, y, z), 1e-6, True)


def not_broken(document: Any) -> bool:
    return not [obj.Name for obj in document.Objects if objet_casse(obj)]


# --- calcul -----------------------------------------------------------------------------------


def test_le_trou_est_le_montant_plus_le_jeu_et_le_montant_n_est_pas_touche(
    document: Any, board: Any
) -> None:
    blank, post = board(document), post_at(document, 100.0)
    volume = float(post.Shape.Volume)
    footprint = api.make_footprint(blank, [post])
    assert footprint.Family == "footprint" and footprint.Label == "Empreinte"
    assert footprint.FootprintGap.Value == pytest.approx(0.5) and footprint.Depth.Value == 0.0
    assert removed(blank) == pytest.approx(46.0 * 46.0 * THICKNESS, rel=1e-6)
    assert is_hole(blank, 122.5) and not is_hole(blank, 400.0)
    assert not is_hole(blank, 99.0)  # le jeu s'arrête à 0,5 mm du montant
    assert post.Shape.Volume == pytest.approx(volume)  # la pièce traversante n'est pas touchée
    assert api.machined_part_of(post) is None
    assert api.through_parts(footprint) == [post]
    assert not_broken(document)


def test_le_jeu_se_regle(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    footprint = api.make_footprint(blank, [post], gap=2.0)
    assert removed(blank) == pytest.approx(49.0 * 49.0 * THICKNESS, rel=1e-6)
    api.set_footprint(footprint, gap=0.0)
    assert removed(blank) == pytest.approx(45.0 * 45.0 * THICKNESS, rel=1e-6)


def test_le_trou_suit_le_montant_qui_bouge_grossit_ou_penche(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    api.make_footprint(blank, [post])
    post.Placement.Base = App.Vector(300.0, 80.0, -300.0)
    document.recompute()
    assert is_hole(blank, 322.5) and not is_hole(blank, 122.5)
    post.Length = 145.0
    document.recompute()
    assert is_hole(blank, 372.5) and removed(blank) == pytest.approx(
        146.0 * 46.0 * THICKNESS, rel=1e-6
    )
    post.Length = POST
    # penché de 30° autour de X, posé pour traverser la planche : son axe y passe de 260 à 80
    post.Placement = App.Placement(
        App.Vector(300.0, 260.0, -300.0), App.Rotation(App.Vector(1.0, 0.0, 0.0), 30.0)
    )
    document.recompute()
    assert removed(blank) > 46.0 * 46.0 * THICKNESS  # section en biais : plus longue
    assert not_broken(document)


def test_piece_traversante_qui_s_arrete_dans_la_planche_fait_une_poche(
    document: Any, board: Any
) -> None:
    blank, post = board(document), post_at(document, 100.0, z=-690.0)  # monte jusqu'à z = 10
    api.make_footprint(blank, [post])
    assert removed(blank) == pytest.approx(46.0 * 46.0 * 10.5, rel=1e-6)  # bout + jeu de 0,5


def test_profondeur_mesuree_depuis_la_face_du_cote_de_la_piece_traversante(
    document: Any, board: Any
) -> None:
    blank, post = board(document), post_at(document, 100.0, z=10.0)  # au-dessus : Z+
    footprint = api.make_footprint(blank, [post], depth=5.0)
    assert footprint.Face == "Z+" and footprint.Depth.Value == 5.0
    assert removed(blank) == pytest.approx(46.0 * 46.0 * 5.0, rel=1e-6)
    assert machined_of(blank).Shape.isInside(App.Vector(122.5, 100.0, 4.0), 1e-6, True)
    api.set_footprint(footprint, depth=0.0)  # débouchant : la planche est traversée
    assert removed(blank) == pytest.approx(
        46.0 * 46.0 * 12.5, rel=1e-6
    )  # le montant en couvre 12,5


def test_plusieurs_pieces_traversantes(document: Any, board: Any) -> None:
    blank = board(document)
    first, second = post_at(document, 100.0, mark="A"), post_at(document, 400.0, mark="B")
    footprint = api.make_footprint(blank, [first, second])
    assert removed(blank) == pytest.approx(2 * 46.0 * 46.0 * THICKNESS, rel=1e-6)
    api.set_footprint(footprint, through_parts=[second])
    assert api.through_parts(footprint) == [second]
    assert removed(blank) == pytest.approx(46.0 * 46.0 * THICKNESS, rel=1e-6)
    assert is_hole(blank, 422.5) and not is_hole(blank, 122.5)


def test_une_piece_usinee_est_lue_par_sa_brute(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    api.make_drilling(post)  # le montant devient une pièce usinée
    api.make_footprint(blank, [machined_of(post)])
    footprint = machined_of(blank).Machinings[0]
    assert api.through_parts(footprint) == [post]  # la brute, jamais la pièce usinée


# --- forme réelle de la pièce traversante ------------------------------------------------------


def turned_post(document: Any, centre: tuple[float, float], degrees: float) -> Any:
    """Montant de 45 x 45 x 700 tourné de ``degrees`` autour de Z, dont l'axe passe par ``centre``
    et qui traverse la planche (z de -300 à 400)."""
    post = api.make_wood_part(POST, POST, 700.0, "chene", mark="T", doc=document)
    rotation = App.Rotation(App.Vector(0.0, 0.0, 1.0), degrees)
    shift = rotation.multVec(App.Vector(POST / 2, POST / 2, 0.0))
    post.Placement = App.Placement(
        App.Vector(centre[0] - shift.x, centre[1] - shift.y, -300.0), rotation
    )
    document.recompute()
    return post


def test_piece_traversante_tournee_de_30_degres_laisse_une_empreinte_en_biais(
    document: Any, board: Any
) -> None:
    """Le volume enlevé est celui de la pièce traversante agrandie du jeu (``common`` avec la
    planche), jamais celui de sa boîte d'encombrement, plus grande."""
    blank, post = board(document), turned_post(document, (300.0, 100.0), 30.0)
    api.make_footprint(blank, [post])
    assert removed(blank) == pytest.approx(46.0 * 46.0 * THICKNESS, rel=1e-4)
    # 20 mm du centre le long de l'axe tourné (demi-côté du trou : 23 mm) : dans le trou en biais
    along = (20.0 * math.cos(math.radians(30.0)), 20.0 * math.sin(math.radians(30.0)))
    assert is_hole(blank, 300.0) and is_hole(blank, 300.0 + along[0], 100.0 + along[1])
    # coin de la boîte d'encombrement (31 mm du centre sur x et y) : hors du montant tourné
    assert not is_hole(blank, 330.0, 130.0) and not is_hole(blank, 270.0, 70.0)
    assert not_broken(document)


def test_volume_enleve_egal_au_common_de_la_forme_agrandie_et_de_la_planche(
    document: Any, board: Any
) -> None:
    blank, post = board(document), turned_post(document, (300.0, 100.0), 30.0)
    api.make_footprint(blank, [post], gap=2.0)
    grown = post.Shape.makeOffsetShape(2.0, 1e-6, False, False, 0, 2)
    slab = machined_of(blank).Base.Shape  # la brute : sa boîte
    assert removed(blank) == pytest.approx(slab.common(grown).Volume, rel=1e-4)


def test_cylindre_dessine_traversant_laisse_un_trou_rond(document: Any, board: Any) -> None:
    blank = board(document)
    cylinder = document.addObject("Part::Cylinder", "Tige")
    cylinder.Radius, cylinder.Height = 20.0, 700.0
    cylinder.Placement.Base = App.Vector(300.0, 100.0, -300.0)
    document.recompute()
    rod = api.make_shaped_part(cylinder, mark="R")
    api.make_footprint(blank, [rod])
    assert removed(blank) == pytest.approx(math.pi * 20.5**2 * THICKNESS, rel=1e-3)
    assert is_hole(blank, 300.0) and is_hole(blank, 300.0 + 20.0)  # dans le rond de 20,5 mm
    assert not is_hole(blank, 300.0 + 21.0)
    assert not is_hole(blank, 300.0 + 18.0, 100.0 + 18.0)  # le carré d'encombrement : plein
    assert not_broken(document)


def test_empreinte_borgne_d_une_piece_tournee_limitee_a_la_couche(
    document: Any, board: Any
) -> None:
    blank, post = board(document), turned_post(document, (300.0, 100.0), 30.0)
    api.make_footprint(blank, [post], depth=5.0)
    assert removed(blank) == pytest.approx(46.0 * 46.0 * 5.0, rel=1e-4)


def test_piece_dont_seule_la_boite_touche_ne_decoupe_rien_et_avertit(
    document: Any, board: Any
) -> None:
    """Pièce en L (jambage à x = -100, bras à z = 300) dont la boîte d'encombrement recouvre la
    planche sans que sa forme la touche : « se touchent encore » se juge sur la forme."""
    blank = board(document)
    leg = Part.makeBox(40.0, 40.0, 700.0, App.Vector(-100.0, 60.0, -300.0))
    arm = Part.makeBox(300.0, 40.0, 40.0, App.Vector(-100.0, 60.0, 300.0))
    shaped = api.make_shaped_part(imported(document, leg.fuse(arm), name="Elle"), mark="L")
    footprint = api.make_footprint(blank, [shaped])
    assert removed(blank) == 0.0
    assert footprint.Family == "footprint"
    assert not_broken(document)


# --- pièce qui ne touche plus, pièce supprimée ------------------------------------------------


def test_pieces_qui_ne_se_touchent_plus_pas_d_erreur(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    footprint = api.make_footprint(blank, [post])
    post.Placement.Base = App.Vector(2000.0, 80.0, -300.0)
    document.recompute()
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)  # découpe vide, pièce calculée
    assert "Invalid" not in footprint.State and "Invalid" not in machined_of(blank).State
    post.Placement.Base = App.Vector(100.0, 80.0, -300.0)
    document.recompute()
    assert removed(blank) == pytest.approx(46.0 * 46.0 * THICKNESS, rel=1e-6)  # elle revient
    assert not_broken(document)


def test_piece_traversante_supprimee_n_est_pas_une_erreur(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    footprint = api.make_footprint(blank, [post])
    document.removeObject(post.Name)
    document.recompute()
    assert api.through_parts(footprint) == []
    assert footprint.ThroughCount == 1  # de quoi avertir qu'elle manque
    assert removed(blank) == pytest.approx(0.0, abs=1e-6)
    assert not_broken(document)


# --- refus ------------------------------------------------------------------------------------


def test_refus_de_la_piece_elle_meme_des_ensembles_et_de_tout_ce_qui_n_est_pas_une_piece(
    document: Any, board: Any
) -> None:
    blank = board(document)
    for target in (blank, machined_of(blank) or blank):
        with pytest.raises(ValueError, match="propre pièce traversante"):
            api.make_footprint(blank, [target])
    with pytest.raises(TypeError, match="pièces seulement"):
        api.make_footprint(blank, [document.addObject("App::Part", "Groupe")])
    with pytest.raises(ValueError, match="de 1 à 20"):
        api.make_footprint(blank, [])
    assert machined_of(blank) is None  # rien n'a été créé


def test_refus_d_une_piece_qui_depend_de_la_piece_usinee(document: Any, board: Any) -> None:
    blank, post = board(document), post_at(document, 100.0)
    api.make_drilling(blank)  # la planche a une pièce usinée
    post.setExpression("Placement.Base.x", f"{machined_of(blank).Name}.Placement.Base.x + 100 mm")
    document.recompute()
    with pytest.raises(ValueError, match="boucle"):
        api.make_footprint(blank, [post])
    assert len(machined_of(blank).Machinings) == 1  # le perçage seul
    assert not_broken(document)


def test_deux_pieces_qui_s_empreintent_mutuellement_sans_boucle(document: Any, board: Any) -> None:
    """A est découpée pour B et B pour A : seules les brutes sont liées, pas de cycle."""
    first = board(document)
    second = api.make_wood_part(100.0, 100.0, THICKNESS, "chene", mark="B", doc=document)
    second.Placement.Base = App.Vector(50.0, 50.0, 11.0)  # chevauche la planche sur 11 mm
    document.recompute()
    api.make_footprint(first, [second])
    api.make_footprint(second, [first])
    document.recompute()
    assert not_broken(document)
    assert removed(first) == pytest.approx(101.0 * 101.0 * 11.5, rel=1e-6)
    assert float(machined_of(second).Shape.Volume) == pytest.approx(
        100.0 * 100.0 * THICKNESS - 100.0 * 100.0 * 11.5, rel=1e-6
    )


# --- annulation, persistance, migration -------------------------------------------------------


def test_annuler_l_empreinte(document: Any, board: Any) -> None:
    document.UndoMode = 1  # sans cela, `undo()` ne fait rien
    blank, post = board(document), post_at(document, 100.0)
    api.make_footprint(blank, [post])
    document.undo()
    document.recompute()
    assert machined_of(blank) is None
    document.redo()
    document.recompute()
    assert removed(blank) == pytest.approx(46.0 * 46.0 * THICKNESS, rel=1e-6)


def test_le_resume_du_debit_compte_les_empreintes(document: Any, board: Any) -> None:
    from freecad.menuiserie.core.machining import ToolingKind
    from freecad.menuiserie.features.cutlist_parts import machining_counts_of

    blank = board(document)
    api.make_footprint(
        blank, [post_at(document, 100.0, mark="A"), post_at(document, 400.0, mark="B")]
    )
    [count] = machining_counts_of(blank)
    assert (count.kind, count.count) == (ToolingKind.FOOTPRINT, 2)


def test_reouverture_a_l_identique(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank, post = board(document), post_at(document, 100.0)
    footprint = api.make_footprint(blank, [post], gap=1.0, depth=8.0)
    volume = machined_of(blank).Shape.Volume
    names = (blank.Name, post.Name, footprint.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[2])
    assert restored.Version == 5 and restored.Family == "footprint"
    assert api.through_parts(restored) == [doc.getObject(names[1])]
    assert (restored.FootprintGap.Value, restored.Depth.Value) == (1.0, 8.0)
    assert restored.ThroughCount == 1
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    doc.getObject(names[1]).Placement.Base = App.Vector(300.0, 80.0, -300.0)
    doc.recompute()
    assert is_hole(doc.getObject(names[0]), 322.5, z=20.0)  # elle suit encore la pièce
    assert not_broken(doc)


def test_usinage_de_version_2_migre_sans_perte(document: Any, board: Any, rouvrir: Reopen) -> None:
    blank = board(document)
    where = api.Drilling(u=api.Anchored(api.Anchor.START, 40.0), params=api.HoleParams(8.0))
    drilling = api.make_drilling(blank, where)
    volume = machined_of(blank).Shape.Volume
    for name in FOOTPRINT_PROPERTIES:
        drilling.removeProperty(name)
    drilling.Version = 2
    names = (blank.Name, drilling.Name)
    doc = rouvrir(document)
    restored = doc.getObject(names[1])
    assert restored.Version == 5
    assert all(name in restored.PropertiesList for name in FOOTPRINT_PROPERTIES)
    assert restored.ThroughParts == [] and restored.ThroughCount == 0
    assert restored.FootprintGap.Value == pytest.approx(0.5)
    assert "footprint" in restored.getEnumerationsOfProperty("Family")
    doc.recompute()
    assert machined_of(doc.getObject(names[0])).Shape.Volume == pytest.approx(volume, rel=1e-9)
    assert not_broken(doc)
    post = post_at(doc, 100.0)
    api.make_footprint(doc.getObject(names[0]), [post])  # une empreinte se pose après migration
    assert machined_of(doc.getObject(names[0])).Shape.Volume < volume  # perçage et empreinte


# --- empreinte et assemblage --------------------------------------------------------------------


@pytest.mark.parametrize("post_is_host", [False, True])
def test_faux_tenon_entre_la_planche_et_la_piece_traversante_garde_la_planche(
    document: Any, board: Any, post_is_host: bool
) -> None:
    """Retour de jv du 2026-12-10 : planche découpée par l'empreinte d'une barre qui la traverse,
    puis faux tenon entre les deux pièces : une partie de la planche disparaissait. La planche ne
    perd que l'empreinte et les mortaises des faux tenons."""
    blank, post = board(document), post_at(document, 100.0)
    api.make_footprint(blank, [post])
    footprint_only = removed(blank)
    host, guest = (post, blank) if post_is_host else (blank, post)
    api.make_loose_tenons(host, guest)
    document.recompute()
    extra = removed(blank) - footprint_only
    # Le faux tenon est défait (les brutes se chevauchent) : il n'enlève rien à la planche.
    assert extra == pytest.approx(0.0, abs=1e-6), f"matière en plus enlevée : {extra:.0f} mm³"
    for x in (300.0, 500.0, 780.0):
        assert not is_hole(blank, x), f"trou inattendu à x = {x}"
    # Les brutes se chevauchent (la barre traverse la planche) : le faux tenon le dit, sans rien
    # casser d'autre ni enlever de matière à la planche.
    broken = {o.Label: raison_casse(o) for o in document.Objects if objet_casse(o)}
    assert broken, "le faux tenon devrait être signalé défait"
    assert all(label.startswith("Faux tenons") for label in broken), broken
    assert all("se chevauchent" in reason for reason in broken.values()), broken
