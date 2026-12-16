# SPDX-License-Identifier: LGPL-2.1-or-later
"""Copies, graphe des liaisons et rapport (V3, V6, V10 à V12) du cœur de la vérification."""

from __future__ import annotations

from typing import Any

import pytest

from freecad.menuiserie.core.interference import (
    GroupFinding,
    InterferenceReport,
    Nature,
    build_report,
    group_copies,
    part_depths,
)
from freecad.menuiserie.core.structure.tree import NodeKind, StructureNode
from tests.unit.aides_interference import (
    SETTINGS,
    collision_measures,
    contact_finding,
    cube,
    data,
    finding,
    nearest,
)


def rapport(**options: Any) -> InterferenceReport:
    boites = options.pop("boxes")
    return build_report(data(boites, **options), SETTINGS)


def tiroir_dans_caisson() -> dict[str, Any]:
    """Caisson (3 pièces liées) et tiroir (4 pièces liées) posé dedans, sans coulisse."""
    caisson = ["c1", "c2", "c3"]
    tiroir = ["t1", "t2", "t3", "t4"]
    boites = {name: cube(i * 10) for i, name in enumerate(caisson)}
    boites.update({name: cube(i * 10, 0, 10, 5) for i, name in enumerate(tiroir)})
    liens = [("c1", "c2"), ("c2", "c3"), ("t1", "t2"), ("t2", "t3"), ("t3", "t4")]
    contacts = [*liens, ("c1", "t1"), ("c2", "t2")]
    return {
        "boxes": boites,
        "links": liens,
        "touching": contacts,
        "findings": [contact_finding("c1", "t1"), contact_finding("c2", "t2")],
    }


# --- Regroupement des copies (V6) -------------------------------------------------------------


def test_quatre_etageres_identiques_donnent_une_ligne_et_trois_copies() -> None:
    lignes = [contact_finding(f"etagere{i}", "joue") for i in range(4)]
    origines = {f"etagere{i}": "etagere" for i in range(4)}
    groupes = group_copies(lignes, origines)
    assert len(groupes) == 1
    assert groupes[0].copies == 3
    assert groupes[0].part_a == "etagere0"
    assert groupes[0].copy_pairs == (
        ("etagere1", "joue"),
        ("etagere2", "joue"),
        ("etagere3", "joue"),
    )


def test_mesures_differentes_ou_natures_differentes_ne_se_regroupent_pas() -> None:
    lignes = [
        finding("a1", "joue", collision_measures(volume=1000.0)),
        finding("a2", "joue", collision_measures(volume=2000.0)),
        contact_finding("a3", "joue"),
    ]
    groupes = group_copies(lignes, {"a1": "a", "a2": "a", "a3": "a"})
    assert [g.copies for g in groupes] == [0, 0, 0]
    assert [g.nature for g in groupes] == [
        Nature.COLLISION,
        Nature.COLLISION,
        Nature.UNJOINED_CONTACT,
    ]


def test_sans_origines_rien_n_est_regroupe() -> None:
    lignes = [contact_finding("a", "x"), contact_finding("b", "x")]
    assert [g.copies for g in group_copies(lignes)] == [0, 0]


def test_regroupement_independant_de_l_ordre() -> None:
    lignes = [contact_finding(f"e{i}", "joue") for i in range(5)]
    origines = {f"e{i}": "e" for i in range(5)}
    attendu = group_copies(lignes, origines)
    assert group_copies(lignes[::-1], origines) == attendu


# --- Graphe des liaisons ---------------------------------------------------------------------


def test_tiroir_non_tenu_une_ligne_avec_ses_contacts_rattaches() -> None:
    """V11 : une ligne pour le groupe de 4 pièces, ses contacts rangés dessous."""
    resultat = rapport(**tiroir_dans_caisson())
    assert [line.nature for line in resultat.lines] == [Nature.NOT_HELD]
    ligne = resultat.lines[0]
    assert isinstance(ligne, GroupFinding)
    assert ligne.parts == ("t1", "t2", "t3", "t4")
    assert ligne.main_parts == ("c1", "c2", "c3")
    assert [c.key for c in ligne.contacts] == [("c1", "t1"), ("c2", "t2")]
    assert resultat.summary == ((Nature.NOT_HELD, 1),)


def test_tiroir_avec_coulisses_rien_a_signaler() -> None:
    options = tiroir_dans_caisson()
    options["links"] = [*options["links"], ("c1", "t1")]
    options["findings"] = []
    resultat = rapport(**options)
    assert resultat.is_clean
    assert resultat.lines == ()


def test_deux_meubles_separes_chacun_son_groupe_principal() -> None:
    """V12 : aucun n'est dans le vide ni non tenu."""
    boites = {"a1": cube(0), "a2": cube(10), "b1": cube(500), "b2": cube(510)}
    liens = [("a1", "a2"), ("b1", "b2")]
    assert rapport(boxes=boites, links=liens, touching=liens).is_clean


def test_piece_dans_le_vide_a_3_mm_est_rapprochable() -> None:
    """V10 : étagère à 3 mm de la joue, sans autre contact."""
    boites = {"joue": cube(0), "etagere": cube(13), "fond": cube(0, 0, 10)}
    liens = [("joue", "fond")]
    resultat = rapport(
        boxes=boites, links=liens, touching=liens, nearest={"etagere": nearest("joue", 3.0)}
    )
    (ligne,) = resultat.lines
    assert isinstance(ligne, GroupFinding)
    assert ligne.nature is Nature.FLOATING
    assert ligne.parts == ("etagere",)
    assert ligne.nearest is not None
    assert (ligne.nearest.part, ligne.nearest.distance_mm) == ("joue", 3.0)
    assert ligne.nearable


@pytest.mark.parametrize(("distance", "rapprochable"), [(20.0, True), (20.1, False), (0.5, True)])
def test_seuil_de_rapprochement(distance: float, rapprochable: bool) -> None:
    boites = {"a": cube(0), "b": cube(100)}
    resultat = rapport(boxes=boites, nearest={"b": nearest("a", distance)})
    flottantes = [x for x in resultat.lines if isinstance(x, GroupFinding)]
    assert [x.parts for x in flottantes] == [("a",), ("b",)]
    assert flottantes[1].nearable is rapprochable
    assert flottantes[0].nearest is None
    assert not flottantes[0].nearable


def test_piece_avec_liaison_n_est_jamais_dans_le_vide_malgre_l_ecart() -> None:
    boites = {"a": cube(0), "b": cube(500)}
    assert rapport(boxes=boites, links=[("a", "b")]).is_clean


def test_une_seule_piece_n_est_pas_dans_le_vide() -> None:
    assert rapport(boxes={"a": cube(0)}).is_clean
    assert rapport(boxes={}).is_clean


def test_hierarchie_avant_boite_englobante() -> None:
    """Le groupe le plus haut dans Structure est principal même s'il est plus petit."""
    boites = {"haut": cube(0, size=10), "bas": cube(10, size=200)}
    resultat = rapport(boxes=boites, touching=[("haut", "bas")], depths={"haut": 1, "bas": 2})
    (ligne,) = resultat.lines
    assert isinstance(ligne, GroupFinding)
    assert (ligne.parts, ligne.main_parts) == (("bas",), ("haut",))


def test_a_niveau_egal_la_plus_grande_boite_englobante() -> None:
    boites = {"petit": cube(0, size=10), "grand": cube(10, size=200)}
    resultat = rapport(boxes=boites, touching=[("petit", "grand")])
    (ligne,) = resultat.lines
    assert isinstance(ligne, GroupFinding)
    assert (ligne.parts, ligne.main_parts) == (("petit",), ("grand",))


def test_a_egalite_complete_l_identifiant_departage() -> None:
    boites = {"b": cube(0), "a": cube(10)}
    resultat = rapport(boxes=boites, touching=[("a", "b")])
    (ligne,) = resultat.lines
    assert isinstance(ligne, GroupFinding)
    assert (ligne.parts, ligne.main_parts) == (("b",), ("a",))


def test_niveau_d_un_groupe_est_celui_de_sa_piece_la_moins_profonde() -> None:
    boites = {"g1": cube(0, size=5), "g2": cube(5, size=5), "autre": cube(10, size=300)}
    resultat = rapport(
        boxes=boites,
        links=[("g1", "g2")],
        touching=[("g2", "autre")],
        depths={"g1": 3, "g2": 0, "autre": 1},
    )
    (ligne,) = resultat.lines
    assert isinstance(ligne, GroupFinding)
    assert ligne.parts == ("autre",)


def test_deterministe_quel_que_soit_l_ordre_des_entrees() -> None:
    options = tiroir_dans_caisson()
    attendu = rapport(**options)
    boites = list(options["boxes"].items())
    for decalage in range(1, 4):
        melange = {
            **options,
            "boxes": dict(boites[decalage:] + boites[:decalage]),
            "links": options["links"][::-1],
            "findings": options["findings"][::-1],
        }
        assert rapport(**melange) == attendu


# --- Rapport -----------------------------------------------------------------------------------


def test_rapport_ordonne_collisions_contacts_non_tenues_vide() -> None:
    boites = {"a": cube(0), "b": cube(5), "c": cube(30), "d": cube(40), "e": cube(900)}
    liens = [("a", "b"), ("c", "d")]
    resultat = rapport(
        boxes=boites,
        links=[*liens, ("a", "c")],
        touching=[*liens, ("a", "c")],
        findings=[contact_finding("c", "d"), finding("a", "b", collision_measures())],
    )
    assert [x.nature for x in resultat.lines] == [
        Nature.COLLISION,
        Nature.UNJOINED_CONTACT,
        Nature.FLOATING,
    ]
    assert [n for n, _ in resultat.summary] == [
        Nature.COLLISION,
        Nature.UNJOINED_CONTACT,
        Nature.FLOATING,
    ]


def test_resume_compte_les_copies() -> None:
    lignes = [contact_finding(f"e{i}", "joue") for i in range(4)]
    boites = {f"e{i}": cube(i * 20) for i in range(4)} | {"joue": cube(0)}
    liens = [(f"e{i}", "joue") for i in range(4)]
    resultat = rapport(
        boxes=boites,
        links=liens,
        touching=liens,
        findings=lignes,
        origins={f"e{i}": "e" for i in range(4)},
    )
    assert len(resultat.lines) == 1
    assert resultat.count(Nature.UNJOINED_CONTACT) == 4
    assert resultat.count(Nature.COLLISION) == 0


def test_etagere_entre_deux_joues_donne_deux_contacts_sans_assemblage() -> None:
    """V3 : joues liées par un fond, étagère reliée à la joue gauche seulement."""
    boites = {"jg": cube(0), "jd": cube(30), "fond": cube(10), "etagere": cube(10, 0, 10)}
    liens = [("jg", "fond"), ("fond", "jd")]
    touching = [*liens, ("jg", "etagere"), ("jd", "etagere")]
    resultat = rapport(
        boxes=boites,
        links=[*liens, ("jg", "etagere")],
        touching=touching,
        findings=[contact_finding("jd", "etagere")],
    )
    assert [x.nature for x in resultat.lines] == [Nature.UNJOINED_CONTACT]


def test_rapport_immuable() -> None:
    resultat = rapport(boxes={"a": cube(0)})
    with pytest.raises(AttributeError):
        resultat.lines = ()  # type: ignore[misc]


# --- Profondeurs depuis Structure --------------------------------------------------------------


def test_profondeurs_depuis_l_arbre_structure() -> None:
    sous = StructureNode(
        NodeKind.FURNITURE,
        "Tiroir",
        "tiroir",
        children=(StructureNode(NodeKind.PIECE, "F", "fond"),),
    )
    racine = StructureNode(
        NodeKind.FURNITURE,
        "Caisson",
        "caisson",
        children=(sous, StructureNode(NodeKind.PIECE, "J", "joue")),
    )
    libre = StructureNode(NodeKind.PIECE, "Porte", "porte")
    joints = StructureNode(NodeKind.JOINT, "Tenon", "tenon")
    assert part_depths([racine, libre, joints]) == {"porte": 0, "joue": 1, "fond": 2}
