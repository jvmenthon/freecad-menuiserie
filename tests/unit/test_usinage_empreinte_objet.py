# SPDX-License-Identifier: LGPL-2.1-or-later
"""Empreinte de pièces traversantes sur l'objet « Usinage » (lot U-i, spécification § 5 bis point
3) : solides qui suivent la pièce traversante, pièce qui ne touche plus ou perdue avertie sans
erreur, refus de soi-même, des boucles, des ensembles et des autres documents, texte du plan.
FreeCAD simulé (tests/integration pour le vrai document)."""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from freecad.menuiserie.core.machining import Face, Footprint
from tests.unit.test_usinage_objet import FakeObject, quantity, workbench  # noqa: F401
from tests.unit.test_usinage_references_objet import (
    DOCUMENT,
    PLATE,
    FakeFurniture,
    FakePart,
    install_refs,
)


@pytest.fixture
def refs(
    workbench: SimpleNamespace,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    """Module des références et doublures de pièces (comme ``test_usinage_references_objet``)."""
    yield from install_refs(workbench, monkeypatch)


def footprint_module() -> Any:
    return importlib.import_module("freecad.menuiserie.features.part_machining_footprint")


def make(refs: SimpleNamespace, *at: tuple[float, ...]) -> tuple[FakePart, list[FakePart], Any]:
    """Plateau de 600 x 400 x 18 et un montant de 45 x 45 x 700 par position de ``at``, traversant
    (leur coin minimal est à z = -300) ; l'empreinte les lie tous."""
    host = FakePart("Étagère", PLATE, (0.0, 0.0, 0.0))
    posts = [
        FakePart(f"Montant {n}", (45.0, 45.0, 700.0), p)
        for n, p in enumerate(at or [(100.0, 200.0, -300.0)], 1)
    ]
    obj = FakeObject(
        host,
        Family="footprint",
        Name="Empreinte",
        Label="Empreinte",
        Document=DOCUMENT,
        FootprintGap=0.5,
        ThroughParts=list(posts),
        ThroughCount=len(posts),
        ExpressionEngine=[],
    )
    obj.__dict__["Proxy"] = object.__new__(refs.workbench.part_machining.PartMachining)
    return host, posts, obj


def solids_of(refs: SimpleNamespace, obj: Any) -> tuple[Any, ...]:
    solids: tuple[Any, ...] = refs.workbench.part_machining.machining_solids(obj)
    return solids


def execute(refs: SimpleNamespace, obj: Any) -> None:
    refs.workbench.part_machining.PartMachining.execute(object(), obj)


def x_range(solid: Any) -> tuple[float, float]:
    bounds = solid.bounds()
    return bounds.lo(0), bounds.hi(0)


# --- calcul -----------------------------------------------------------------------------------


def test_l_empreinte_est_le_montant_plus_le_jeu(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs)
    (solid,) = solids_of(refs, obj)
    assert x_range(solid) == pytest.approx((99.5, 145.5))
    assert solid.volume() == pytest.approx(46.0 * 46.0 * 18.02)
    assert refs.workbench.part_machining.is_footprint(obj)
    assert not refs.workbench.part_machining.is_drilling(obj)


def test_l_empreinte_suit_la_piece_traversante_qui_bouge_et_change_de_cotes(
    refs: SimpleNamespace,
) -> None:
    _host, (post,), obj = make(refs)
    post.at = (300.0, 200.0, -300.0)
    assert x_range(solids_of(refs, obj)[0]) == pytest.approx((299.5, 345.5))
    post.Length = quantity(60.0)
    assert x_range(solids_of(refs, obj)[0]) == pytest.approx((299.5, 360.5))


def test_le_jeu_de_l_objet_est_utilise(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs)
    obj.__dict__["FootprintGap"] = quantity(2.0)
    assert x_range(solids_of(refs, obj)[0]) == pytest.approx((98.0, 147.0))


def test_plusieurs_pieces_traversantes(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs, (100.0, 200.0, -300.0), (400.0, 100.0, -300.0))
    assert len(solids_of(refs, obj)) == 2
    description = refs.workbench.part_machining.description_of_machining(obj)
    assert description.through == ("Montant 1", "Montant 2")


def test_la_description_porte_les_libelles_pour_le_plan_et_le_debit(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs)
    description = refs.workbench.part_machining.description_of_machining(obj)
    assert description == Footprint(Face.Z_POS, 0.0, 0.5, ("Montant 1",))


def test_l_empreinte_ne_lit_que_la_boite_de_la_brute_jamais_la_piece_usinee(
    refs: SimpleNamespace,
) -> None:
    """Pas de lien vers une pièce usinée : si deux pièces s'empreintent, ce serait une boucle."""
    _host, (post,), obj = make(refs)
    assert footprint_module().through_parts_of(obj) == [post]
    assert post.OutListRecursive == []


# --- pièce qui ne touche plus, pièce perdue ---------------------------------------------------


def test_pieces_qui_ne_se_touchent_plus_avertissement_sans_erreur(refs: SimpleNamespace) -> None:
    _host, (post,), obj = make(refs)
    execute(refs, obj)
    assert refs.workbench.report == []
    post.at = (2000.0, 200.0, -300.0)
    assert solids_of(refs, obj) == ()  # pas d'erreur : la pièce est calculée sans cette découpe
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "ne se touchent plus" in message and "Montant 1" in message and "Étagère" in message


def test_une_piece_qui_touche_encore_et_une_qui_s_eloigne(refs: SimpleNamespace) -> None:
    _host, (_near, far), obj = make(refs, (100.0, 200.0, -300.0), (400.0, 100.0, -300.0))
    far.at = (3000.0, 0.0, 0.0)
    assert len(solids_of(refs, obj)) == 1
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "Montant 2" in message


def test_piece_traversante_supprimee_avertit_et_ne_bloque_rien(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs, (100.0, 200.0, -300.0), (400.0, 100.0, -300.0))
    obj.ThroughParts = obj.ThroughParts[:1]  # FreeCAD retire de la liste la pièce supprimée
    assert len(solids_of(refs, obj)) == 1
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "a perdu une pièce traversante" in message


def test_toutes_les_pieces_supprimees(refs: SimpleNamespace) -> None:
    _host, _posts, obj = make(refs, (100.0, 200.0, -300.0), (400.0, 100.0, -300.0))
    obj.ThroughParts = []
    assert solids_of(refs, obj) == ()
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "a perdu 2 pièces traversantes" in message


def test_cotes_invalides_d_une_piece_traversante_sont_une_piece_perdue(
    refs: SimpleNamespace,
) -> None:
    _host, (post,), obj = make(refs)
    post.Length = quantity(-1.0)
    assert solids_of(refs, obj) == ()
    execute(refs, obj)
    assert "a perdu une pièce traversante" in refs.workbench.report[0]


def test_boucle_apparue_apres_coup_la_piece_est_ignoree_et_avertie(refs: SimpleNamespace) -> None:
    _host, (post,), obj = make(refs)
    post.OutListRecursive = [refs.machined]
    assert solids_of(refs, obj) == ()
    execute(refs, obj)
    [message] = refs.workbench.report
    assert "boucle" in message and "Montant 1" in message


def test_un_ancien_usinage_sans_propriete_se_calcule_comme_avant(refs: SimpleNamespace) -> None:
    host, _posts, _obj = make(refs)
    old = FakeObject(host, Family="hole")
    assert footprint_module().through_parts_of(old) == []
    execute(refs, old)
    assert refs.workbench.report == []


# --- contrôles à la pose ----------------------------------------------------------------------


def test_pieces_traversantes_acceptees_sans_doublon(refs: SimpleNamespace) -> None:
    host, (post,), _obj = make(refs)
    other = FakePart("Tube", (30.0, 30.0, 500.0), (0.0, 0.0, 0.0))
    assert footprint_module().check_through_parts(host, [post, other, post]) == [post, other]


def test_refus_de_la_piece_a_decouper_elle_meme(refs: SimpleNamespace) -> None:
    host, _posts, _obj = make(refs)
    with pytest.raises(ValueError, match="propre pièce traversante"):
        footprint_module().check_through_parts(host, [host])


def test_refus_d_une_piece_qui_depend_de_la_piece_usinee(refs: SimpleNamespace) -> None:
    host, (post,), obj = make(refs)
    post.OutListRecursive = [refs.machined]
    with pytest.raises(ValueError, match="boucle"):
        footprint_module().check_through_parts(host, [post])
    post.OutListRecursive = [obj]
    with pytest.raises(ValueError, match="boucle"):
        footprint_module().check_through_parts(host, [post], obj)


def test_refus_d_un_ensemble_ou_d_un_autre_objet(refs: SimpleNamespace) -> None:
    host, _posts, _obj = make(refs)
    with pytest.raises(TypeError, match="pièces seulement"):
        footprint_module().check_through_parts(
            host, [FakeFurniture((800.0, 500.0, 1800.0), (0.0, 0.0, 0.0))]
        )


def test_refus_d_une_piece_d_un_autre_document(refs: SimpleNamespace) -> None:
    host, _posts, _obj = make(refs)
    elsewhere = FakePart("Loin", PLATE, (0.0, 0.0, 0.0))
    elsewhere.Document = SimpleNamespace(Name="Autre")
    with pytest.raises(ValueError, match="autre document"):
        footprint_module().check_through_parts(host, [elsewhere])


def test_refus_d_aucune_piece_ou_de_trop(refs: SimpleNamespace) -> None:
    host, (post,), _obj = make(refs)
    with pytest.raises(ValueError, match="de 1 à 20"):
        footprint_module().check_through_parts(host, [])
    many = [FakePart(f"P{n}", (10.0, 10.0, 10.0), (0.0, 0.0, 0.0)) for n in range(21)]
    with pytest.raises(ValueError, match="de 1 à 20"):
        footprint_module().check_through_parts(host, many)
    assert post is not None


def test_les_pieces_posees_et_leur_nombre_sont_ecrits(refs: SimpleNamespace) -> None:
    _host, (post,), obj = make(refs)
    footprint_module().set_through_parts(obj, [post, post])
    assert obj.ThroughParts == [post, post] and obj.ThroughCount == 2


def test_face_proposee_du_cote_de_la_piece_traversante(refs: SimpleNamespace) -> None:
    host, (post,), _obj = make(refs)
    assert footprint_module().suggested_face(host, post) is Face.Z_POS  # centre à z = 50 : dessus
    post.at = (100.0, 200.0, -900.0)  # centre à z = -550 : sous la pièce
    assert footprint_module().suggested_face(host, post) is Face.Z_NEG
    post.at = (100.0, 200.0, -341.0)  # centre à z = 9 : dans la pièce, le parement
    assert footprint_module().suggested_face(host, post) is Face.Z_POS
