# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte de pièces traversantes, calcul pur (lot U-i, spécification § 5 bis point 3) :
intersection de la boîte de chaque pièce traversante, grossie du jeu, avec la pièce à découper ;
profondeur, face, pièces qui ne se touchent pas, rotation, validation, valeurs persistées, texte du
plan de pièce et résumé du débit."""

from __future__ import annotations

import math

import pytest

from freecad.menuiserie.core._polyhedron import Polyhedron
from freecad.menuiserie.core.geometry import Box, RigidTransform, Vec3
from freecad.menuiserie.core.machining import (
    DEFAULT_GAP_MM,
    FOOTPRINT_FAMILY,
    MAX_GAP_MM,
    MAX_THROUGH_PARTS,
    PROPERTY_DEFAULTS,
    Cutout,
    Drilling,
    Face,
    Footprint,
    MachiningError,
    PartSize,
    PlacedBox,
    ToolingKind,
    check_through_count,
    description_from_values,
    description_solids,
    element_count,
    facing_face,
    footprint_plan,
    is_drilling_family,
    is_footprint_family,
    machining_text,
    through_centre,
    tooling_kind,
    values_from_description,
)

IDENTITY = RigidTransform.identity()
PLATE = PartSize(600.0, 400.0, 18.0)
OVERRUN = 0.01


def moved(x: float, y: float, z: float) -> RigidTransform:
    return RigidTransform(IDENTITY.rotation, Vec3(x, y, z))


def post(x: float, y: float, z: float, size: float = 45.0, height: float = 700.0) -> PlacedBox:
    """Montant dressé de ``size`` x ``size`` x ``height`` dont le coin minimal est en (x, y, z)."""
    return PlacedBox(Box(Vec3(0.0, 0.0, 0.0), Vec3(size, size, height)), moved(x, y, z))


def volume(solid: object) -> float:
    assert isinstance(solid, Polyhedron)
    return solid.volume()


# --- calcul -----------------------------------------------------------------------------------


def test_montant_qui_traverse_donne_un_trou_du_montant_plus_le_jeu() -> None:
    plan = footprint_plan(PLATE, Footprint(), [post(100.0, 200.0, -300.0)], IDENTITY)
    assert plan.apart == ()
    (solid,) = plan.solids
    assert volume(solid) == pytest.approx(46.0 * 46.0 * (18.0 + 2 * OVERRUN))
    bounds = solid.bounds()  # type: ignore[union-attr]
    assert (bounds.lo(0), bounds.hi(0)) == pytest.approx((99.5, 145.5))
    assert (bounds.lo(1), bounds.hi(1)) == pytest.approx((199.5, 245.5))
    assert (bounds.lo(2), bounds.hi(2)) == pytest.approx((-OVERRUN, 18.0 + OVERRUN))


def test_le_jeu_est_tout_autour() -> None:
    wide = footprint_plan(PLATE, Footprint(gap=2.0), [post(100.0, 200.0, -300.0)], IDENTITY)
    assert volume(wide.solids[0]) == pytest.approx(49.0 * 49.0 * 18.02)
    none = footprint_plan(PLATE, Footprint(gap=0.0), [post(100.0, 200.0, -300.0)], IDENTITY)
    assert volume(none.solids[0]) == pytest.approx(45.0 * 45.0 * 18.02)


def test_montant_qui_s_arrete_dans_la_piece_donne_une_poche() -> None:
    """Pièce traversante qui ne ressort pas : la découpe s'arrête à son bout (grossi du jeu)."""
    plan = footprint_plan(PLATE, Footprint(), [post(100.0, 200.0, 4.0, height=6.0)], IDENTITY)
    bounds = plan.solids[0].bounds()  # type: ignore[union-attr]
    assert (bounds.lo(2), bounds.hi(2)) == pytest.approx((3.5, 10.5))


def test_profondeur_depuis_la_face_choisie() -> None:
    column = [post(100.0, 200.0, -300.0)]
    top = footprint_plan(PLATE, Footprint(Face.Z_POS, depth=5.0), column, IDENTITY).solids[0]
    bottom = footprint_plan(PLATE, Footprint(Face.Z_NEG, depth=5.0), column, IDENTITY).solids[0]
    assert (top.bounds().lo(2), top.bounds().hi(2)) == pytest.approx((13.0, 18.0 + OVERRUN))  # type: ignore[union-attr]
    assert (bottom.bounds().lo(2), bottom.bounds().hi(2)) == pytest.approx((-OVERRUN, 5.0))  # type: ignore[union-attr]
    assert volume(top) == pytest.approx(46.0 * 46.0 * (5.0 + OVERRUN))


def test_profondeur_au_moins_egale_a_l_epaisseur_est_debouchante() -> None:
    column = [post(100.0, 200.0, -300.0)]
    through = footprint_plan(PLATE, Footprint(), column, IDENTITY).solids[0]
    deep = footprint_plan(PLATE, Footprint(depth=50.0), column, IDENTITY).solids[0]
    assert volume(deep) == pytest.approx(volume(through))


def test_plusieurs_pieces_traversantes_un_solide_chacune() -> None:
    plan = footprint_plan(
        PLATE, Footprint(), [post(100.0, 200.0, -300.0), post(400.0, 100.0, -300.0)], IDENTITY
    )
    assert len(plan.solids) == 2
    assert plan.apart == ()


def test_piece_qui_ne_touche_plus_est_signalee_sans_erreur() -> None:
    near, far = post(100.0, 200.0, -300.0), post(1000.0, 200.0, -300.0)
    plan = footprint_plan(PLATE, Footprint(), [near, far], IDENTITY)
    assert plan.apart == (1,)
    assert len(plan.solids) == 1
    nothing = footprint_plan(PLATE, Footprint(), [far], IDENTITY)
    assert nothing.solids == () and nothing.apart == (0,)


def test_simple_contact_ne_decoupe_rien() -> None:
    """Un montant qui s'arrête pile sur la face (ou à 0,3 mm, que le jeu seul rendrait voisin) ne
    touche pas la pièce."""
    assert footprint_plan(
        PLATE, Footprint(), [post(10.0, 10.0, -300.0, height=300.0)], IDENTITY
    ).apart == (0,)
    near = post(10.0, 10.0, -300.0, height=299.7)
    assert footprint_plan(PLATE, Footprint(gap=1.0), [near], IDENTITY).apart == (0,)


def test_la_piece_a_decouper_posee_et_tournee_est_lue_dans_son_repere() -> None:
    """Plateau posé à (1000, 0, 0) tourné de 90° autour de Z : le montant, lui, est au même endroit
    du monde ; son empreinte suit le repère local du plateau."""
    quarter = RigidTransform(
        ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), Vec3(1000.0, 0.0, 0.0)
    )
    world_post = post(940.0, 150.0, -300.0)  # x monde 940..985, y monde 150..195
    plan = footprint_plan(PLATE, Footprint(), [world_post], quarter)
    bounds = plan.solids[0].bounds()  # type: ignore[union-attr]
    # monde (x, y) → local (y, 1000 - x) : x local 150..195, y local 15..60
    assert (bounds.lo(0), bounds.hi(0)) == pytest.approx((149.5, 195.5))
    assert (bounds.lo(1), bounds.hi(1)) == pytest.approx((14.5, 60.5))


def test_piece_traversante_tournee_en_biais() -> None:
    angle = math.radians(30.0)
    slanted = RigidTransform(
        (
            (1.0, 0.0, 0.0),
            (0.0, math.cos(angle), -math.sin(angle)),
            (0.0, math.sin(angle), math.cos(angle)),
        ),
        Vec3(200.0, 100.0, -100.0),
    )
    item = PlacedBox(Box(Vec3(0.0, 0.0, 0.0), Vec3(45.0, 45.0, 700.0)), slanted)
    plan = footprint_plan(PLATE, Footprint(), [item], IDENTITY)
    assert len(plan.solids) == 1
    # la section d'un montant penché est plus longue que large : plus que son aire droite
    assert volume(plan.solids[0]) > 46.0 * 46.0 * 18.0


def test_face_vue_du_cote_de_la_piece_traversante() -> None:
    assert facing_face(PLATE, Vec3(120.0, 220.0, 400.0)) is Face.Z_POS
    assert facing_face(PLATE, Vec3(120.0, 220.0, -300.0)) is Face.Z_NEG
    assert facing_face(PLATE, Vec3(120.0, -500.0, 9.0)) is Face.Y_NEG
    assert facing_face(PLATE, Vec3(900.0, 200.0, 9.0)) is Face.X_POS
    assert facing_face(PLATE, Vec3(120.0, 220.0, 9.0)) is Face.Z_POS  # dedans : le parement


def test_centre_de_la_piece_traversante_dans_le_repere_de_la_piece() -> None:
    centre = through_centre(post(100.0, 200.0, -300.0), moved(10.0, 20.0, 0.0))
    assert (centre.x, centre.y, centre.z) == pytest.approx((112.5, 202.5, 50.0))


# --- validation -------------------------------------------------------------------------------


def test_valeurs_par_defaut_de_l_empreinte() -> None:
    footprint = Footprint()
    assert (footprint.gap, footprint.depth, footprint.face) == (DEFAULT_GAP_MM, 0.0, Face.Z_POS)
    assert DEFAULT_GAP_MM == 0.5


@pytest.mark.parametrize(("gap", "depth"), [(-0.1, 0.0), (MAX_GAP_MM + 1, 0.0), (0.5, -1.0)])
def test_jeu_et_profondeur_refuses(gap: float, depth: float) -> None:
    with pytest.raises(MachiningError):
        Footprint(gap=gap, depth=depth)


@pytest.mark.parametrize(("gap", "depth"), [(math.nan, 0.0), (0.5, math.inf)])
def test_valeurs_non_finies_refusees(gap: float, depth: float) -> None:
    with pytest.raises(MachiningError):
        Footprint(gap=gap, depth=depth)


def test_nombre_de_pieces_traversantes() -> None:
    check_through_count(1)
    check_through_count(MAX_THROUGH_PARTS)
    for count in (0, MAX_THROUGH_PARTS + 1):
        with pytest.raises(MachiningError):
            check_through_count(count)


# --- valeurs persistées -----------------------------------------------------------------------


def test_famille_persistee_et_valeurs_a_plat() -> None:
    assert FOOTPRINT_FAMILY == "footprint"
    assert is_footprint_family("footprint") and not is_footprint_family("hole")
    assert not is_drilling_family("footprint")
    assert PROPERTY_DEFAULTS["FootprintGap"] == 0.5
    description = Footprint(Face.Y_POS, 12.0, 1.5)
    values = values_from_description(description)
    assert values == {"Family": "footprint", "Face": "Y+", "Depth": 12.0, "FootprintGap": 1.5}
    assert description_from_values({**PROPERTY_DEFAULTS, **values}) == description


def test_une_empreinte_n_a_pas_de_solide_sans_ses_pieces_traversantes() -> None:
    assert description_solids(PLATE, Footprint()) == ()


def test_les_autres_familles_sont_inchangees() -> None:
    assert description_from_values(PROPERTY_DEFAULTS) == Drilling()
    assert isinstance(description_from_values({**PROPERTY_DEFAULTS, "Family": "opening"}), Cutout)


# --- plan de pièce et débit -------------------------------------------------------------------


def test_texte_du_plan_de_piece() -> None:
    assert machining_text(Footprint(through=("Montant gauche",))) == (
        "empreinte de Montant gauche, jeu 0,5"
    )
    assert machining_text(Footprint(through=("A", "B", "C"), gap=1.0)) == (
        "empreinte de A, B et C, jeu 1"
    )
    assert machining_text(Footprint()) == "empreinte, jeu 0,5"


def test_texte_d_une_empreinte_borgne_nomme_la_face() -> None:
    text = machining_text(Footprint(Face.Z_NEG, 10.0, through=("Tube",)))
    assert text == "empreinte de Tube, jeu 0,5, prof. 10 (Contre-parement)"


def test_texte_traduit_mot_a_mot() -> None:
    words = {
        "empreinte de {names}, jeu {gap}": "footprint of {names}, gap {gap}",
        "{head} et {last}": "{head} and {last}",
    }
    text = machining_text(
        Footprint(through=("A", "B")), lambda template: words.get(template, template)
    )
    assert text == "footprint of A and B, gap 0,5"


def test_resume_du_debit() -> None:
    assert tooling_kind(Footprint()) is ToolingKind.FOOTPRINT
    assert element_count(Footprint()) == 1  # sans pièce lue : une empreinte
    assert element_count(Footprint(through=("A", "B"))) == 2


def test_le_formulaire_de_percer_et_decouper_refuse_une_empreinte() -> None:
    from freecad.menuiserie.core.machining import description_of

    values = {**PROPERTY_DEFAULTS, **values_from_description(Footprint())}
    with pytest.raises(MachiningError, match="Empreinte"):
        description_of(values)
