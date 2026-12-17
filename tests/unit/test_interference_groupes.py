# SPDX-License-Identifier: LGPL-2.1-or-later
"""Regroupement des copies pour les groupes (« Non tenue », « Dans le vide »), assemblage défait
rattaché à sa collision, action « Réparer les assemblages » (ADR 0085, V6 et revue du jalon)."""

from __future__ import annotations

from dataclasses import replace

from freecad.menuiserie.core.interference import (
    CheckedPart,
    DeclaredLink,
    GroupFinding,
    InterferenceReport,
    Nature,
    PairFinding,
    PairMeasures,
    RowAction,
    actions_for,
    build_rows,
    describe_line,
    detail_text,
    group_copies,
)
from tests.unit.aides_interference import contact_finding, nearest
from tests.unit.aides_verification import plank, report_of

JOUE = (1000.0, 20.0, 400.0)
ETAGERE = (100.0, 20.0, 10.0)


def etageres(count: int, *, origin: str = "e", pas: float = 100.0) -> list[CheckedPart]:
    """Une joue et ``count`` étagères posées dessus (copies d'une même pièce)."""
    pieces = [plank("joue", 0, size=JOUE)]
    pieces += [plank(f"e{k}", 0, 20, pas * k, size=ETAGERE, origin=origin) for k in range(count)]
    return pieces


def groupe(parts: tuple[str, ...], *contacts: PairFinding, **options: object) -> GroupFinding:
    return GroupFinding(Nature.NOT_HELD, parts, contacts=contacts, **options)  # type: ignore[arg-type]


# --- group_copies sur les groupes ------------------------------------------------------------


def test_groupes_de_memes_origines_et_de_memes_contacts_sont_regroupes() -> None:
    lignes = [groupe((f"e{k}",), contact_finding(f"e{k}", "joue")) for k in range(4)]
    (seule,) = group_copies(lignes, {f"e{k}": "e" for k in range(4)})
    assert seule.parts == ("e0",)
    assert seule.copies == 3
    assert seule.copy_keys == (("e1",), ("e2",), ("e3",))
    assert len(seule.contacts) == 1


def test_signature_du_groupe_origines_en_multi_ensemble() -> None:
    """Deux pièces d'une même origine ne valent pas une seule : le multi-ensemble compte."""
    origines = {"a1": "a", "a2": "a", "b1": "b"}
    deux = groupe(("a1", "a2"))
    une = groupe(("a1", "b1"))
    assert [g.copies for g in group_copies([deux, une], origines)] == [0, 0]
    autre = groupe(("a2", "a1"))  # même multi-ensemble, autre ordre
    (fusion,) = group_copies([deux, autre], origines)
    assert fusion.copies == 1


def test_groupes_aux_contacts_differents_ne_sont_pas_regroupes() -> None:
    petit = contact_finding("e0", "joue")
    grand = replace(contact_finding("e1", "joue"), measures=PairMeasures(contact_area_mm2=900.0))
    lignes = [groupe(("e0",), petit), groupe(("e1",), grand), groupe(("e2",))]
    resultat = group_copies(lignes, {"e0": "e", "e1": "e", "e2": "e"})
    assert [g.copies for g in resultat] == [0, 0, 0]


def test_groupes_de_natures_differentes_ne_sont_pas_regroupes() -> None:
    lignes = [groupe(("e0",)), GroupFinding(Nature.FLOATING, ("e1",))]
    assert [g.copies for g in group_copies(lignes, {"e0": "e", "e1": "e"})] == [0, 0]


def test_groupes_dans_le_vide_regroupes_et_comptes() -> None:
    lignes = [
        GroupFinding(Nature.FLOATING, (f"e{k}",), nearest=nearest("joue", 5.0 * (k + 1)))
        for k in range(3)
    ]
    (seule,) = group_copies(lignes, {f"e{k}": "e" for k in range(3)})
    assert (seule.nature, seule.copies, seule.parts) == (Nature.FLOATING, 2, ("e0",))
    rapport = InterferenceReport((seule,))
    assert rapport.count(Nature.FLOATING) == 3
    assert dict(rapport.summary) == {Nature.FLOATING: 3}


def test_regroupement_des_groupes_independant_de_l_ordre() -> None:
    lignes = [groupe((f"e{k}",), contact_finding(f"e{k}", "joue")) for k in range(5)]
    origines = {f"e{k}": "e" for k in range(5)}
    assert group_copies(lignes[::-1], origines) == group_copies(lignes, origines)


def test_sans_origines_aucun_groupe_n_est_regroupe() -> None:
    lignes = [groupe(("a",)), groupe(("b",))]
    assert [g.copies for g in group_copies(lignes)] == [0, 0]


# --- Rapport complet --------------------------------------------------------------------------


def test_v6_nombre_de_lignes_et_compte_des_occurrences() -> None:
    rapport = report_of(etageres(4))
    (ligne,) = rapport.lines
    assert isinstance(ligne, GroupFinding)
    assert (ligne.copies, len(ligne.contacts)) == (3, 1)
    assert rapport.count(Nature.NOT_HELD) == 4
    assert dict(rapport.summary) == {Nature.NOT_HELD: 4}


def test_v6_sans_origine_commune_quatre_lignes() -> None:
    pieces = [plank("joue", 0, size=JOUE)]
    pieces += [plank(f"e{k}", 0, 20, 100 * k, size=ETAGERE, origin=f"origine{k}") for k in range(4)]
    rapport = report_of(pieces)
    assert len(rapport.lines) == 4
    assert rapport.count(Nature.NOT_HELD) == 4


def test_v6_texte_et_detail_portent_et_n_copies() -> None:
    (ligne,) = report_of(etageres(4)).lines
    assert describe_line(ligne).endswith("; et 3 copies")
    assert detail_text(ligne).endswith("; et 3 copies")
    (rangee, contact) = build_rows(InterferenceReport((ligne,)))
    assert not rangee.nested and contact.nested


def test_v6_portee_sur_une_copie_ne_compte_que_les_copies_de_la_portee() -> None:
    rapport = report_of(etageres(4), scope=frozenset({"e2", "e3"}))
    (ligne,) = rapport.lines
    assert ligne.copies == 1
    assert rapport.count(Nature.NOT_HELD) == 2


def test_les_paires_precedent_les_groupes_dans_l_ordre_des_natures() -> None:
    """Le rapport n'a qu'un tri (par ``group_copies``) : les natures de paires viennent avant
    celles des groupes, dans l'ordre de l'énumération."""
    pieces = [
        plank("a", 0),
        plank("b", 50, 10, 5),  # collision
        plank("c", 0, 0, 20),  # contact avec a
        plank("loin", 9000),
    ]
    natures = [ligne.nature for ligne in report_of(pieces).lines]
    assert natures == sorted(natures, key=list(Nature).index)
    assert Nature.COLLISION in natures and Nature.FLOATING in natures


def test_cinq_cents_pieces_en_bandes_de_copies() -> None:
    """V8 sans FreeCAD : grille de 25 x 20 planches jointives (cinq bandes de copies)."""
    colonnes, bandes, rangs = 25, 5, 4
    pieces = [
        plank(
            f"p{b}_{c:02d}_{r}",
            c * 100.0,
            (b * rangs + r) * 50.0,
            size=(100.0, 50.0, 20.0),
            origin=f"P{b}",
        )
        for b in range(bandes)
        for c in range(colonnes)
        for r in range(rangs)
    ]
    rapport = report_of(pieces)
    lignes = rapport.lines_of(Nature.NOT_HELD)
    assert rapport.count(Nature.NOT_HELD) == colonnes * bandes * rangs - 1
    assert sum(1 + ligne.copies for ligne in lignes) == colonnes * bandes * rangs - 1
    assert len(lignes) < colonnes * bandes * rangs - 1
    assert len(lignes) == 22  # règle de la spec : origines et contacts rattachés identiques


# --- Assemblage défait ------------------------------------------------------------------------


CROISEES = [plank("a", 0), plank("b", 50, 10, 5)]
EMPILEES = [plank("a", 0), plank("b", 0, 0, 20)]


def defaite() -> tuple[DeclaredLink, ...]:
    return (DeclaredLink("a", "b", holds=False),)


def test_collision_avec_assemblage_defait_une_seule_ligne() -> None:
    """Le même problème n'est pas compté deux fois : la pièce n'est pas « Non tenue » en plus."""
    rapport = report_of(CROISEES, links=defaite())
    (ligne,) = rapport.lines
    assert isinstance(ligne, PairFinding)
    assert ligne.nature is Nature.COLLISION_DESPITE_JOINT and ligne.repair
    assert rapport.count(Nature.NOT_HELD) == 0
    assert dict(rapport.summary) == {Nature.COLLISION_DESPITE_JOINT: 1}


def test_collision_avec_assemblage_qui_tient_est_inchangee() -> None:
    rapport = report_of(CROISEES, links=(DeclaredLink("a", "b"),))
    assert [ligne.nature for ligne in rapport.lines] == [Nature.COLLISION_DESPITE_JOINT]
    assert not rapport.lines[0].repair


def test_collision_defaite_dans_la_portee_reste_une_seule_ligne() -> None:
    for portee in ("a", "b"):
        rapport = report_of(CROISEES, links=defaite(), scope=frozenset({portee}))
        assert [ligne.nature for ligne in rapport.lines] == [Nature.COLLISION_DESPITE_JOINT]


def test_collision_defaite_et_contact_sans_assemblage_gardent_la_ligne_non_tenue() -> None:
    """Un autre problème (contact sans assemblage rattaché) garde la ligne « Non tenue »."""
    pieces = [*CROISEES, plank("c", 50, 10, 25)]  # c touche b par sa face haute
    rapport = report_of(pieces, links=defaite())
    natures = [ligne.nature for ligne in rapport.lines]
    assert Nature.COLLISION_DESPITE_JOINT in natures
    assert Nature.NOT_HELD in natures


def test_contact_avec_assemblage_defait_est_non_tenue_a_reparer() -> None:
    rapport = report_of(EMPILEES, links=defaite())
    (ligne,) = rapport.lines
    assert isinstance(ligne, GroupFinding)
    assert ligne.nature is Nature.NOT_HELD
    assert ligne.broken == (("a", "b"),)
    assert ligne.repair
    assert ligne.contacts == ()


def test_non_tenue_sans_assemblage_defait_n_a_pas_a_reparer() -> None:
    (ligne,) = report_of(EMPILEES).lines
    assert not ligne.repair
    assert ligne.broken == ()  # type: ignore[union-attr]


# --- Actions ----------------------------------------------------------------------------------


def test_non_tenue_a_reparer_propose_reparer_et_vise_la_paire_defaite() -> None:
    (ligne,) = report_of(EMPILEES, links=defaite()).lines
    assert actions_for(ligne) == (RowAction.REPAIR,)
    (rangee,) = build_rows(InterferenceReport((ligne,)))
    assert rangee.pair == ("a", "b")
    assert rangee.actions == (RowAction.REPAIR,)
    assert "assemblage défait, à réparer" in rangee.detail


def test_non_tenue_a_reparer_avec_contact_propose_assembler_et_reparer() -> None:
    ligne = groupe(("t",), contact_finding("t", "m"), broken=(("t", "x"),))
    assert actions_for(ligne) == (RowAction.ASSEMBLE, RowAction.REPAIR)


def test_collision_malgre_un_assemblage_defait_propose_reparer() -> None:
    (ligne,) = report_of(CROISEES, links=defaite()).lines
    assert actions_for(ligne) == (RowAction.REPAIR,)
    tenu = report_of(CROISEES, links=(DeclaredLink("a", "b"),)).lines[0]
    assert actions_for(tenu) == ()


def test_aucune_action_sans_paire_meme_a_reparer() -> None:
    (ligne,) = report_of(CROISEES, links=defaite()).lines
    assert actions_for(ligne, has_pair=False) == ()
